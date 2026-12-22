"""A small Mumble client, with only what Sona's updates bot needs.

No maintained Python Mumble library works with the Python on the server
(pymumble's last release, from 2021, needs ssl.wrap_socket, which Python
3.12 took away, and a protobuf of 2020). Mumble's protocol is small, so it
is written out here: a TLS connection carrying numbered protobuf messages,
with voice sent through that same connection (Mumble calls it the UDP
tunnel), in the format Mumble 1.4 uses, which Mumble 1.5 servers still take.

Protobuf is encoded and read by hand, field by field, so nothing beyond
Python itself is needed. The numbers come from Mumble's Mumble.proto.
"""

import socket
import ssl
import struct
import threading
import time

# Message types (their order in Mumble.proto).
VERSION, UDPTUNNEL, AUTHENTICATE, PING, REJECT, SERVERSYNC = 0, 1, 2, 3, 4, 5
CHANNELREMOVE, CHANNELSTATE, USERREMOVE, USERSTATE = 6, 7, 8, 9
TEXTMESSAGE, PERMISSIONDENIED, VOICETARGET = 11, 12, 19

CLIENT_VERSION = (1 << 16) | (4 << 8) | 0       # 1.4.0: the older voice format
OPUS = 4                                        # voice packet type


# Protobuf, by hand.

def _varint(n):
    out = bytearray()
    while True:
        byte = n & 0x7F
        n >>= 7
        if n:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def pb_int(field, value):
    return _varint(field << 3) + _varint(int(value) & 0xFFFFFFFFFFFFFFFF)


def pb_bytes(field, value):
    if isinstance(value, str):
        value = value.encode()
    return _varint(field << 3 | 2) + _varint(len(value)) + value


def pb_parse(data):
    """{field number: [values]}; whole numbers for varints, bytes otherwise."""
    fields, i = {}, 0
    while i < len(data):
        key, shift = 0, 0
        while True:
            b = data[i]
            i += 1
            key |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                break
        field, kind = key >> 3, key & 7
        if kind == 0:
            value, shift = 0, 0
            while True:
                b = data[i]
                i += 1
                value |= (b & 0x7F) << shift
                shift += 7
                if not b & 0x80:
                    break
        elif kind == 2:
            size, shift = 0, 0
            while True:
                b = data[i]
                i += 1
                size |= (b & 0x7F) << shift
                shift += 7
                if not b & 0x80:
                    break
            value = bytes(data[i:i + size])
            i += size
        elif kind == 1:
            value = bytes(data[i:i + 8])
            i += 8
        elif kind == 5:
            value = bytes(data[i:i + 4])
            i += 4
        else:
            raise ValueError("unknown protobuf wire type")
        fields.setdefault(field, []).append(value)
    return fields


def _first(fields, number, default=None):
    values = fields.get(number)
    return values[0] if values else default


def _text(fields, number, default=""):
    value = _first(fields, number)
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else default


# Mumble's own variable-length numbers, used inside voice packets.

def mvarint(n):
    if n < 0x80:
        return bytes([n])
    if n < 0x4000:
        return bytes([0x80 | (n >> 8), n & 0xFF])
    if n < 0x200000:
        return bytes([0xC0 | (n >> 16), (n >> 8) & 0xFF, n & 0xFF])
    if n < 0x10000000:
        return bytes([0xE0 | (n >> 24), (n >> 16) & 0xFF, (n >> 8) & 0xFF, n & 0xFF])
    return b"\xF0" + struct.pack(">I", n)


def read_mvarint(buf, i):
    v = buf[i]
    if v & 0x80 == 0:
        return v, i + 1
    if v & 0xC0 == 0x80:
        return ((v & 0x3F) << 8) | buf[i + 1], i + 2
    if v & 0xE0 == 0xC0:
        return ((v & 0x1F) << 16) | (buf[i + 1] << 8) | buf[i + 2], i + 3
    if v & 0xF0 == 0xE0:
        return ((v & 0x0F) << 24) | (buf[i + 1] << 16) | (buf[i + 2] << 8) | buf[i + 3], i + 4
    if v & 0xFC == 0xF0:
        return struct.unpack(">I", bytes(buf[i + 1:i + 5]))[0], i + 5
    if v & 0xFC == 0xF4:
        return struct.unpack(">Q", bytes(buf[i + 1:i + 9]))[0], i + 9
    if v & 0xFC == 0xF8:
        n, j = read_mvarint(buf, i + 1)
        return ~n, j
    return ~(v & 0x03), i + 1


class Rejected(Exception):
    pass


class Client:
    """One connection to a Mumble server.

    connect() logs in and returns once the server has said who we are.
    A thread then reads what the server sends; on_text(actor, channel_ids,
    message) and on_voice(session, sequence, opus_bytes, last) are called
    from it. closed is set when the connection ends, for whatever reason.
    """

    def __init__(self, host, port, name, server_name=None, certfile=None,
                 tokens=(), on_text=None, on_voice=None, log=print):
        self.host, self.port, self.name = host, port, name
        self.server_name = server_name or host
        self.certfile = certfile
        self.tokens = list(tokens)
        self.on_text, self.on_voice, self.log = on_text, on_voice, log
        self.channels = {}          # id: {"name": ..., "parent": ...}
        self.users = {}             # session: {"name": ..., "channel": ..., "user_id": ...}
        self.session = None
        self.closed = threading.Event()
        self._sock = None
        self._send_lock = threading.Lock()
        self._sequence = 0
        self._last_heard = time.monotonic()

    # Sending.

    def send(self, kind, body=b""):
        frame = struct.pack(">HI", kind, len(body)) + body
        with self._send_lock:
            self._sock.sendall(frame)

    def send_text(self, message, channel_ids):
        body = b"".join(pb_int(3, c) for c in channel_ids) + pb_bytes(5, message)
        self.send(TEXTMESSAGE, body)

    def set_voice_target(self, target_id, channel_id, children=True):
        target = pb_int(2, channel_id) + (pb_int(5, 1) if children else b"")
        self.send(VOICETARGET, pb_int(1, target_id) + pb_bytes(2, target))

    def set_own_state(self, channel_id=None, comment=None, register=False):
        body = pb_int(1, self.session)
        if register:
            body += pb_int(4, 0)
        if channel_id is not None:
            body += pb_int(5, channel_id)
        if comment is not None:
            body += pb_bytes(14, comment)
        self.send(USERSTATE, body)

    def send_voice(self, opus_frame, target=0, last=False, frames=2):
        """One Opus packet; frames is its length in 10 ms steps."""
        header = len(opus_frame) | (0x2000 if last else 0)
        packet = bytes([(OPUS << 5) | target]) + mvarint(self._sequence) + mvarint(header) + opus_frame
        self._sequence += frames
        self.send(UDPTUNNEL, packet)

    # Receiving.

    def _read_exact(self, size):
        data = bytearray()
        while len(data) < size:
            chunk = self._sock.recv(size - len(data))
            if not chunk:
                raise ConnectionError("the server closed the connection")
            data += chunk
        return bytes(data)

    def _read_message(self):
        kind, size = struct.unpack(">HI", self._read_exact(6))
        if size > 8 * 1024 * 1024:
            raise ConnectionError("message too big")
        return kind, self._read_exact(size)

    def _handle(self, kind, body):
        if kind == UDPTUNNEL:
            if self.on_voice and body and body[0] >> 5 == OPUS:
                session, i = read_mvarint(body, 1)
                sequence, i = read_mvarint(body, i)
                header, i = read_mvarint(body, i)
                size = header & 0x1FFF
                self.on_voice(session, sequence, body[i:i + size], bool(header & 0x2000))
            return
        if kind == PING:
            return
        fields = pb_parse(body)
        if kind == CHANNELSTATE:
            cid = _first(fields, 1)
            if cid is not None:
                channel = self.channels.setdefault(cid, {"name": "", "parent": None})
                if 3 in fields:
                    channel["name"] = _text(fields, 3)
                if 2 in fields:
                    channel["parent"] = _first(fields, 2)
        elif kind == CHANNELREMOVE:
            self.channels.pop(_first(fields, 1), None)
        elif kind == USERSTATE:
            session = _first(fields, 1)
            if session is not None:
                user = self.users.setdefault(session, {"name": "", "channel": 0, "user_id": None})
                if 3 in fields:
                    user["name"] = _text(fields, 3)
                if 5 in fields:
                    user["channel"] = _first(fields, 5)
                if 4 in fields:
                    user["user_id"] = _first(fields, 4)
        elif kind == USERREMOVE:
            self.users.pop(_first(fields, 1), None)
        elif kind == TEXTMESSAGE:
            if self.on_text:
                self.on_text(_first(fields, 1), fields.get(3, []), _text(fields, 5))
        elif kind == PERMISSIONDENIED:
            self.log(f"Mumble said no: permission {_first(fields, 1)}, channel {_first(fields, 2)}, "
                     f"type {_first(fields, 5)}, {_text(fields, 4)}")
        elif kind == REJECT:
            raise Rejected(_text(fields, 2) or f"type {_first(fields, 1)}")
        elif kind == SERVERSYNC:
            self.session = _first(fields, 1)

    def connect(self, timeout=20):
        context = ssl.create_default_context()
        if self.certfile:
            context.load_cert_chain(self.certfile)
        raw = socket.create_connection((self.host, self.port), timeout=timeout)
        try:
            self._sock = context.wrap_socket(raw, server_hostname=self.server_name)
        except Exception:
            raw.close()
            raise
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.send(VERSION, pb_int(1, CLIENT_VERSION) + pb_bytes(2, "Sona updates bot")
                  + pb_bytes(3, "Linux"))
        auth = pb_bytes(1, self.name) + b"".join(pb_bytes(3, t) for t in self.tokens) + pb_int(5, 1)
        self.send(AUTHENTICATE, auth)
        deadline = time.monotonic() + timeout
        try:
            while self.session is None:
                if time.monotonic() > deadline:
                    raise TimeoutError("the server did not let us in")
                self._handle(*self._read_message())
        except Exception:
            self.close()
            raise
        self._sock.settimeout(None)
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._pinger, daemon=True).start()

    def _reader(self):
        try:
            while not self.closed.is_set():
                message = self._read_message()
                self._last_heard = time.monotonic()
                self._handle(*message)
        except Exception as err:  # noqa: BLE001
            if not self.closed.is_set():
                self.log(f"Mumble connection ended: {type(err).__name__}: {err}")
        finally:
            self.close()

    def _pinger(self):
        while not self.closed.wait(15):
            if time.monotonic() - self._last_heard > 60:
                self.log("Mumble did not answer for a minute")
                self.close()
                return
            try:
                self.send(PING, pb_int(1, int(time.time() * 1000)))
            except OSError:
                self.close()

    def close(self):
        self.closed.set()
        if self._sock is not None:
            try:
                self._sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self._sock.close()
            except OSError:
                pass

    @property
    def me(self):
        return self.users.get(self.session, {})
