#!/usr/bin/env python3
"""checks/fake-github.py: a stand-in for GitHub, for tests in a virtual
machine that must never reach the real one (checks/update-track-vm-test.py).

    fake-github.py REPO CERT KEY LOG

REPO is Sona's repository. Any other repository is a git repository of
the same name next to it (/srv/sona-studio next to /srv/Sona), if there
is one, and Sona's otherwise.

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
import os
import re
import ssl
import subprocess
import sys

REPO, CERT, KEY, LOG = sys.argv[1:5]


def git(*args, repo=REPO):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, check=False)


def repo_named(name):
    """The repository for OWNER/NAME: NAME next to Sona's, or Sona's."""
    other = os.path.join(os.path.dirname(REPO), name)
    return other if name != os.path.basename(REPO) and os.path.isdir(other) else REPO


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
        m = re.fullmatch(r"/repos/[^/]+/([^/]+)/commits/([^/]+)", path)
        if m and host == "api.github.com":
            repo = repo_named(m.group(1))
            rev = git("rev-parse", "--verify", "--quiet", m.group(2) + "^{commit}", repo=repo)
            if rev.returncode != 0:
                return self.send(422, json.dumps({"message": "No commit found for SHA: "
                                                  + m.group(2)}).encode())
            rev = rev.stdout.decode().strip()
            tree = git("rev-parse", rev + "^{tree}", repo=repo).stdout.decode().strip()
            return self.send(200, json.dumps({"sha": rev, "commit": {"tree": {"sha": tree}}}).encode())
        m = (re.fullmatch(r"/[^/]+/([^/]+)/archive/([0-9a-f]{40})\.tar\.gz", path)
             if host == "github.com" else
             re.fullmatch(r"/repos/[^/]+/([^/]+)/tarball/([0-9a-f]{40})", path))
        if m:
            out = git("archive", "--format=tar.gz", f"--prefix={m.group(1)}-{m.group(2)}/",
                      m.group(2), repo=repo_named(m.group(1)))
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
