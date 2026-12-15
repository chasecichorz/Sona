# checks/mud-keys-server.py: a made-up MUD for checks/mud-keys-test.py.
# It sends a few lines when someone connects, then writes each line it is
# sent to a file, so the test can see what Sona MUD sent.
#     python3 mud-keys-server.py PORT FILE
import socket
import sys
import threading
import time

PORT = int(sys.argv[1])
LOG = sys.argv[2]
LINES = [
    "Welcome to the test game.",
    "You are in a quiet room.",
    "[Chat] Bob: hello there",
    "A bell rings.",
]


def handle(conn):
    for line in LINES:
        conn.sendall((line + "\r\n").encode())
        time.sleep(0.05)
    buf = b""
    while True:
        try:
            data = conn.recv(1024)
        except OSError:
            return
        if not data:
            return
        buf += data
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            with open(LOG, "a") as f:
                f.write(line.decode(errors="replace").strip() + "\n")


srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", PORT))
srv.listen(5)
while True:
    c, _ = srv.accept()
    threading.Thread(target=handle, args=(c,), daemon=True).start()
