#!/usr/bin/env python3
"""checks/fake-store.py: a stand-in for a store of ready-built parts, for
tests in a virtual machine that must never reach the real one
(checks/app-updates-vm-test.py).

    fake-store.py ADDRESS CERT KEY

It answers on ADDRESS:443, with HTTPS (CERT and KEY, for the store's name,
which the machine's /etc/hosts sends to ADDRESS), that it is a store
(nix-cache-info), and that it has nothing (404). While its service is
stopped, nobody answers there, as without the internet.
"""

import http.server
import ssl
import sys

ADDRESS, CERT, KEY = sys.argv[1:4]


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        there = self.path.endswith("/nix-cache-info")
        body = b"StoreDir: /nix/store\nWantMassQuery: 1\n" if there else b""
        self.send_response(200 if there else 404)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_HEAD = do_GET

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer((ADDRESS, 443), Handler)
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(CERT, KEY)
server.socket = context.wrap_socket(server.socket, server_side=True)
server.serve_forever()
