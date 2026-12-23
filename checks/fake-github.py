#!/usr/bin/env python3
"""checks/fake-github.py: a stand-in for GitHub, for tests in a virtual
machine that must never reach the real one (checks/update-track-vm-test.py).

    fake-github.py REPO CERT KEY LOG

It answers on 127.0.0.1:443, with HTTPS (CERT and KEY, for github.com and
api.github.com, which the machine's /etc/hosts sends here), only what Nix
asks for a "github:" flake input, from the git repository REPO:
  - api.github.com/repos/OWNER/NAME/commits/REF: the commit a branch (or
    commit) is at, and its tree, as GitHub's API says them;
  - github.com/OWNER/NAME/archive/REV.tar.gz (and the API's tarball/REV):
    that commit as a tar file, with the commit's time on every file, as
    GitHub makes it (Nix takes "lastModified" from it).
Every request is written to LOG, one line each, so a test can see which
branch was asked for. Anything else gets 404.
"""

import http.server
import json
import re
import ssl
import subprocess
import sys

REPO, CERT, KEY, LOG = sys.argv[1:5]


def git(*args):
    return subprocess.run(["git", "-C", REPO, *args], capture_output=True, check=False)


class Handler(http.server.BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        with open(LOG, "a") as f:
            f.write(f"{host}{self.path}\n")
        path = self.path.split("?")[0]
        m = re.fullmatch(r"/repos/[^/]+/[^/]+/commits/([^/]+)", path)
        if m and host == "api.github.com":
            rev = git("rev-parse", "--verify", "--quiet", m.group(1) + "^{commit}")
            if rev.returncode != 0:
                return self.send(422, json.dumps({"message": "No commit found for SHA: "
                                                  + m.group(1)}).encode())
            rev = rev.stdout.decode().strip()
            tree = git("rev-parse", rev + "^{tree}").stdout.decode().strip()
            return self.send(200, json.dumps({"sha": rev, "commit": {"tree": {"sha": tree}}}).encode())
        m = (re.fullmatch(r"/[^/]+/([^/]+)/archive/([0-9a-f]{40})\.tar\.gz", path)
             if host == "github.com" else
             re.fullmatch(r"/repos/[^/]+/([^/]+)/tarball/([0-9a-f]{40})", path))
        if m:
            out = git("archive", "--format=tar.gz", f"--prefix={m.group(1)}-{m.group(2)}/", m.group(2))
            if out.returncode == 0:
                return self.send(200, out.stdout, "application/x-gzip")
        self.send(404, b'{"message": "Not Found"}')

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 443), Handler)
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(CERT, KEY)
server.socket = context.wrap_socket(server.socket, server_side=True)
server.serve_forever()
