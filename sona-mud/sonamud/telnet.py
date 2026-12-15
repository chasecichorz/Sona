"""Telnet/TLS client with MCCP2, GMCP, MSDP, ECHO password masking, and ANSI stripping."""

from __future__ import annotations

import json
import re
import socket
import ssl
import struct
import threading
import zlib
from typing import Any, Callable, Optional

# Telnet command bytes
IAC = 255
DONT = 254
DO = 253
WONT = 252
WILL = 251
SB = 250
GA = 249
NOP = 241
SE = 240
EOR_CMD = 239

# Telnet option bytes
OPT_ECHO = 1
OPT_SGA = 3
OPT_TTYPE = 24
OPT_EOR = 25
OPT_NAWS = 31
OPT_MSDP = 69
OPT_MCCP2 = 86
OPT_GMCP = 201

TTYPE_IS = 0
TTYPE_SEND = 1

ANSI_RE = re.compile(
    r"\x1b(?:\[[0-9;?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])"
)


def strip_ansi(text: str) -> str:
    """Remove ANSI CSI/OSC escape sequences cleanly for screen-reader output."""
    return ANSI_RE.sub("", text)


class TelnetParser:
    """Incremental Telnet + MCCP2 + GMCP + ANSI parser."""

    def __init__(
        self,
        send_raw: Optional[Callable[[bytes], None]] = None,
        on_line: Optional[Callable[[str, bool], None]] = None,
        on_gmcp: Optional[Callable[[str, Any], None]] = None,
        on_msdp: Optional[Callable[[bytes], None]] = None,
        on_echo_change: Optional[Callable[[bool], None]] = None,
        client_name: str = "Sona-MUD",
    ):
        self._send_raw = send_raw or (lambda _b: None)
        self._on_line = on_line or (lambda _line, _is_prompt: None)
        self._on_gmcp = on_gmcp or (lambda _pkg, _data: None)
        self._on_msdp = on_msdp or (lambda _raw: None)
        self._on_echo_change = on_echo_change or (lambda _mask: None)
        self._client_name = client_name

        self._state = "DATA"
        self._cmd = 0
        self._sb_opt = 0
        self._sb_buf = bytearray()
        self._line_buf = bytearray()

        self._mccp_decomp: Optional[zlib.Decompress] = None
        self._ttype_step = 0
        self.gmcp_enabled = False
        self.msdp_enabled = False
        self.mccp2_active = False
        self.server_echo = False

    def feed(self, data: bytes) -> None:
        """Feed raw bytes from the network socket."""
        if not data:
            return
        if self._mccp_decomp is not None:
            try:
                decompressed = self._mccp_decomp.decompress(data)
                if self._mccp_decomp.eof:
                    unused = self._mccp_decomp.unused_data
                    self._mccp_decomp = None
                    self.mccp2_active = False
                    self._process_stream(decompressed)
                    if unused:
                        self.feed(unused)
                    return
                data = decompressed
            except zlib.error:
                self._mccp_decomp = None
                self.mccp2_active = False
        self._process_stream(data)

    def flush_prompt(self) -> None:
        """Flush any partial line buffer as a prompt."""
        if not self._line_buf:
            return
        raw = bytes(self._line_buf)
        self._line_buf.clear()
        text = self._decode_clean(raw)
        if text:
            self._on_line(text, True)

    def _decode_clean(self, raw: bytes) -> str:
        try:
            s = raw.decode("utf-8")
        except UnicodeDecodeError:
            s = raw.decode("cp1252", errors="replace")
        s = strip_ansi(s)
        return s.replace("\x00", "").replace("\r", "")

    def _emit_line(self, is_prompt: bool = False) -> None:
        raw = bytes(self._line_buf)
        self._line_buf.clear()
        text = self._decode_clean(raw)
        self._on_line(text, is_prompt)

    def _process_stream(self, data: bytes) -> None:
        i = 0
        n = len(data)
        while i < n:
            b = data[i]
            i += 1

            if self._state == "DATA":
                if b == IAC:
                    self._state = "IAC"
                elif b == 10:  # LF
                    self._emit_line(is_prompt=False)
                elif b == 13:  # CR
                    continue
                else:
                    self._line_buf.append(b)
            elif self._state == "IAC":
                if b == IAC:
                    self._line_buf.append(IAC)
                    self._state = "DATA"
                elif b in (WILL, WONT, DO, DONT):
                    self._cmd = b
                    self._state = "OPT"
                elif b == SB:
                    self._state = "SB_OPT"
                elif b in (GA, EOR_CMD):
                    if self._line_buf:
                        self._emit_line(is_prompt=True)
                    self._state = "DATA"
                else:
                    self._state = "DATA"
            elif self._state == "OPT":
                self._handle_negotiation(self._cmd, b)
                self._state = "DATA"
            elif self._state == "SB_OPT":
                self._sb_opt = b
                self._sb_buf.clear()
                self._state = "SB_DATA"
            elif self._state == "SB_DATA":
                if b == IAC:
                    self._state = "SB_IAC"
                else:
                    self._sb_buf.append(b)
            elif self._state == "SB_IAC":
                if b == SE:
                    opt = self._sb_opt
                    payload = bytes(self._sb_buf)
                    self._sb_buf.clear()
                    self._state = "DATA"
                    if opt == OPT_MCCP2:
                        # Everything remaining in this buffer is zlib-compressed!
                        self._mccp_decomp = zlib.decompressobj()
                        self.mccp2_active = True
                        rest = data[i:]
                        if rest:
                            self.feed(rest)
                        return
                    self._handle_subneg(opt, payload)
                elif b == IAC:
                    self._sb_buf.append(IAC)
                    self._state = "SB_DATA"
                else:
                    self._state = "DATA"

    def _handle_negotiation(self, cmd: int, opt: int) -> None:
        if cmd == WILL:
            if opt == OPT_ECHO:
                self.server_echo = True
                self._send_raw(bytes([IAC, DO, OPT_ECHO]))
                self._on_echo_change(True)
            elif opt == OPT_SGA:
                self._send_raw(bytes([IAC, DO, OPT_SGA]))
            elif opt == OPT_EOR:
                self._send_raw(bytes([IAC, DO, OPT_EOR]))
            elif opt == OPT_MCCP2:
                self._send_raw(bytes([IAC, DO, OPT_MCCP2]))
            elif opt == OPT_GMCP:
                self.gmcp_enabled = True
                self._send_raw(bytes([IAC, DO, OPT_GMCP]))
                self.send_gmcp("Core.Hello", {"client": self._client_name, "version": "1.0"})
            elif opt == OPT_MSDP:
                self.msdp_enabled = True
                self._send_raw(bytes([IAC, DO, OPT_MSDP]))
            else:
                self._send_raw(bytes([IAC, DONT, opt]))
        elif cmd == WONT:
            if opt == OPT_ECHO:
                self.server_echo = False
                self._send_raw(bytes([IAC, DONT, OPT_ECHO]))
                self._on_echo_change(False)
            elif opt == OPT_GMCP:
                self.gmcp_enabled = False
                self._send_raw(bytes([IAC, DONT, OPT_GMCP]))
            elif opt == OPT_MSDP:
                self.msdp_enabled = False
                self._send_raw(bytes([IAC, DONT, OPT_MSDP]))
        elif cmd == DO:
            if opt == OPT_TTYPE:
                self._send_raw(bytes([IAC, WILL, OPT_TTYPE]))
            elif opt == OPT_NAWS:
                self._send_raw(bytes([IAC, WILL, OPT_NAWS]))
                self._send_naws(100, 40)
            elif opt == OPT_SGA:
                self._send_raw(bytes([IAC, WILL, OPT_SGA]))
            else:
                self._send_raw(bytes([IAC, WONT, opt]))
        elif cmd == DONT:
            self._send_raw(bytes([IAC, WONT, opt]))

    def _send_naws(self, cols: int, rows: int) -> None:
        payload = struct.pack("!HH", cols, rows)
        escaped = payload.replace(bytes([IAC]), bytes([IAC, IAC]))
        self._send_raw(bytes([IAC, SB, OPT_NAWS]) + escaped + bytes([IAC, SE]))

    def _handle_subneg(self, opt: int, payload: bytes) -> None:
        if opt == OPT_TTYPE and payload and payload[0] == TTYPE_SEND:
            # MTTS bitmask: 1 (ANSI) + 4 (UTF-8) + 8 (256 colors) + 128 (screen reader) = 141
            names = [self._client_name, "ANSI", "MTTS 141"]
            reply = names[min(self._ttype_step, len(names) - 1)].encode("ascii")
            self._ttype_step += 1
            self._send_raw(bytes([IAC, SB, OPT_TTYPE, TTYPE_IS]) + reply + bytes([IAC, SE]))
        elif opt == OPT_GMCP:
            text = payload.decode("utf-8", errors="replace").strip()
            if not text:
                return
            if " " in text:
                pkg, raw_json = text.split(" ", 1)
                raw_json = raw_json.strip()
                try:
                    parsed = json.loads(raw_json)
                except json.JSONDecodeError:
                    parsed = raw_json
            else:
                pkg, parsed = text, None
            self._on_gmcp(pkg, parsed)
        elif opt == OPT_MSDP:
            self._on_msdp(payload)

    def send_gmcp(self, package: str, data: Any = None) -> None:
        if data is None:
            msg = package
        elif isinstance(data, str):
            msg = f"{package} {data}"
        else:
            msg = f"{package} {json.dumps(data)}"
        raw = msg.encode("utf-8").replace(bytes([IAC]), bytes([IAC, IAC]))
        self._send_raw(bytes([IAC, SB, OPT_GMCP]) + raw + bytes([IAC, SE]))


class MudConnection:
    """Threaded TCP/TLS MUD connection."""

    def __init__(
        self,
        on_line: Callable[[str, bool], None],
        on_gmcp: Optional[Callable[[str, Any], None]] = None,
        on_echo_change: Optional[Callable[[bool], None]] = None,
        on_status: Optional[Callable[[str], None]] = None,
        on_disconnect: Optional[Callable[[str], None]] = None,
    ):
        self._on_line = on_line
        self._on_gmcp = on_gmcp or (lambda _p, _d: None)
        self._on_echo_change = on_echo_change or (lambda _m: None)
        self._on_status = on_status or (lambda _s: None)
        self._on_disconnect = on_disconnect or (lambda _reason: None)

        self._sock: Optional[socket.socket] = None
        self._parser: Optional[TelnetParser] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_evt = threading.Event()
        self._send_lock = threading.Lock()
        self.connected = False
        self.host = ""
        self.port = 0
        self.use_tls = False

    def connect(self, host: str, port: int, use_tls: bool = False, timeout: float = 15.0) -> None:
        self.disconnect(quiet=True)
        self.host = host.strip()
        self.port = int(port)
        self.use_tls = bool(use_tls)
        # Each connection has its own stop flag. A connection being replaced
        # (another world, Reconnect) must not close, or speak for, the new one.
        stop = threading.Event()
        self._stop_evt = stop
        self._thread = threading.Thread(
            target=self._run,
            args=(self.host, self.port, self.use_tls, timeout, stop),
            daemon=True,
        )
        self._thread.start()

    def _run(self, host: str, port: int, use_tls: bool, timeout: float, stop: threading.Event) -> None:
        def current() -> bool:
            return self._stop_evt is stop and not stop.is_set()

        def on_line(line: str, is_prompt: bool) -> None:
            if current():
                self._on_line(line, is_prompt)

        def on_gmcp(pkg: str, data: Any) -> None:
            if current():
                self._on_gmcp(pkg, data)

        def on_echo(mask: bool) -> None:
            if current():
                self._on_echo_change(mask)

        self._on_status(f"Connecting to {host} port {port}...")
        sock: Optional[socket.socket] = None
        try:
            raw_sock = socket.create_connection((host, port), timeout=timeout)
            if use_tls:
                ctx = ssl.create_default_context()
                sock = ctx.wrap_socket(raw_sock, server_hostname=host)
            else:
                sock = raw_sock
            sock.settimeout(0.25)
        except Exception as exc:
            if current():
                self.connected = False
                self._on_disconnect(f"Could not connect to {host} port {port}: {exc}")
            return
        if not current():
            # Disconnected, or another world chosen, while this one was connecting.
            self._close(sock)
            return
        parser = TelnetParser(
            send_raw=lambda data: self._send_on(sock, data),
            on_line=on_line,
            on_gmcp=on_gmcp,
            on_echo_change=on_echo,
        )
        with self._send_lock:
            self._sock = sock
            self._parser = parser
        self.connected = True
        self._on_status(f"Connected to {host} port {port}.")

        reason = "Disconnected."
        idle_ticks = 0
        try:
            while not stop.is_set():
                try:
                    chunk = sock.recv(4096)
                except socket.timeout:
                    idle_ticks += 1
                    if idle_ticks >= 1:
                        parser.flush_prompt()
                    continue
                except OSError as exc:
                    if not stop.is_set():
                        reason = f"Connection closed: {exc}"
                    break
                if not chunk:
                    reason = "The server closed the connection."
                    break
                idle_ticks = 0
                parser.feed(chunk)
        finally:
            self._close(sock)
            if current():
                with self._send_lock:
                    if self._sock is sock:
                        self._sock = None
                self.connected = False
                self._on_disconnect(reason)

    def _send_on(self, sock: socket.socket, data: bytes) -> None:
        with self._send_lock:
            try:
                sock.sendall(data)
            except OSError:
                pass

    @staticmethod
    def _close(s: Optional[socket.socket]) -> None:
        if s is None:
            return
        try:
            s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            s.close()
        except OSError:
            pass

    def _close_socket(self) -> None:
        with self._send_lock:
            s = self._sock
            self._sock = None
        self._close(s)

    def disconnect(self, quiet: bool = False) -> None:
        # Still connecting counts too: Control+D then must say it stopped.
        was_connected = self.connected or (
            self._thread is not None and self._thread.is_alive() and not self._stop_evt.is_set()
        )
        self._stop_evt.set()
        self.connected = False
        self._close_socket()
        if was_connected and not quiet:
            self._on_disconnect("Disconnected.")

    def send_raw(self, data: bytes) -> None:
        with self._send_lock:
            s = self._sock
            if s is None:
                return
            try:
                s.sendall(data)
            except OSError:
                pass

    def send_line(self, line: str) -> None:
        payload = (line + "\r\n").encode("utf-8", errors="replace")
        self.send_raw(payload)

    def send_gmcp(self, package: str, data: Any = None) -> None:
        if self._parser is not None and self.connected:
            self._parser.send_gmcp(package, data)
