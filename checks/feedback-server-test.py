#!/usr/bin/env python3
"""checks/feedback-server-test.py: Sona's feedback service
(feedback-server/sona-feedback-server) and GitHub's "Feedback to issues"
script (feedback-server/feedback-to-issues), with no network and no GitHub:

- the rules: a good report is approved; too short, too long, control
  characters, more than 3 links, a wrong kind are refused with a reason;
- secrets and personal details (password phrases, a private key, tokens,
  a card number that passes Luhn, a phone number, an email address) never
  go public: private, with the reason told; harmless look-alikes (a
  version, an IP address, a date, Sona's own support number) stay public;
- spam: link stuffing, a shortened link, a bad word, the same text again
  are held as doubtful (private);
- rate limits: 5 an hour per address, an IPv6 /64 counted as one address,
  and 20 a day;
- similar titles are counted together (+1), the same person only once;
- the real server on 127.0.0.1: invalid UTF-8 refused, the feed wants the
  secret, status addresses, the private notice to a stand-in ntfy holds no
  words of the submission;
- feedback-to-issues --dry-run against it: issues made once, +1 comments,
  a closed issue gets a new one, nothing posted twice, a half-finished run
  (no ack) does not post again, private ones never appear.

    python3 checks/feedback-server-test.py SONA
"""

import http.server
import importlib.machinery
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails.append(what)


def load(path, name):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


GOOD_TEXT = "When I press Control+Alt+T nothing opens, and the screen reader says nothing at all."


def report(title="The terminal does not open", text=GOOD_TEXT, kind="problem", **more):
    return dict(kind=kind, title=title, text=text, **more)


def rules(fb, scratch):
    store = fb.Store(os.path.join(scratch, "rules.sqlite"))
    now = 1_800_000_000.0
    ip = iter(f"198.51.100.{n}" for n in range(1, 250))

    def send(payload, addr=None):
        return store.submit(payload, addr or next(ip), now)

    code, a = send(report())
    check(code == 200 and a["status"] == "public" and a.get("token"),
          "a good problem report is approved, with a status token")
    code, a = send(report(title="Add a talking calculator", kind="feature",
                          text="A calculator that speaks every result would help a lot."))
    check(code == 200 and a["status"] == "public", "a good feature request is approved")

    for payload, words, what in (
            (report(title="Hi"), "too short", "a title under 5 characters"),
            (report(title="x" * 121), "too long", "a title over 120 characters"),
            (report(text="It broke."), "too short", "a description under 20 characters"),
            (report(text="y" * 5001), "too long", "a description over 5000 characters"),
            (report(title="Bad\x07 bell title"), "not text", "a control character in the title"),
            (report(text=GOOD_TEXT + "\x1b[31m"), "not text", "an escape in the description"),
            (report(title="Looks fine ‮exe.txt"), "not text", "a right-to-left override"),
            (report(kind="rant"), "Report a problem", "a wrong kind"),
            (report(text=GOOD_TEXT + " https://a.example https://b.example "
                    "https://c.example https://d.example"), "links", "four links"),
            ("not a dict", "could not be read", "something that is not an object"),
    ):
        code, a = send(payload)
        check(code == 400 and a["status"] == "refused" and words in a["message"],
              f"refused: {what} ({a.get('message')})")

    for text, what in (
            ("It asks for a password. My password is hunter22 and it fails.", "password is"),
            ("The root password does not work after the update, please help.", "root password"),
            ("I typed pw: Tr0ub4dor&3 into the box and nothing happened.", "pw:"),
            ("-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAA\n-----END", "a private key"),
            ("My GitHub token ghp_abcdefghijklmnopqrstuvwxyz0123456789 stopped working.", "ghp_ token"),
            ("The OpenAI key sk-proj-abcdefghijklmnop1234567890 is refused here.", "sk- key"),
            ("Slack keeps failing with xoxb-123456789012-abcdefghijkl here.", "xox token"),
            ("AWS says AKIAIOSFODNN7EXAMPLE is wrong when I try to back up.", "AKIA key"),
            ("I paid with 4111 1111 1111 1111 and the store crashed afterwards.", "a card number"),
            ("Please call me back at (512) 555-0147 about this problem.", "a phone number"),
            ("You can write to me at someone.blind@example.org about this.", "an email address"),
    ):
        code, a = send(report(text=text))
        check(code == 200 and a["status"] == "private" and a["why"] == "secret"
              and "because it seems" in a["message"],
              f"private, never public: {what} ({a.get('message', '')[:90]})")
    code, a = send(report(text="Something private happened and I want only the team to see it.",
                          private=True))
    check(a["status"] == "private" and a["why"] == "asked" and "not be made public" in a["message"],
          "asked to be private: private")
    code, a = send(report(text=GOOD_TEXT, details="Sona version: from December 22, 2026\n"
                          "Contact: someone@example.org"))
    check(a["status"] == "private" and a["why"] == "secret",
          "an email address in the computer details: private")

    for text, what in (
            ("Sona 25.11 on kernel 6.18.2, address 192.168.4.30, crashed on 2026-12-22 10:30.",
             "a version, an IP address and a date"),
            ("I called Sona support at (832) 205-8101 and wrote to support@sonalinux.com.",
             "Sona's own phone number and email"),
            ("The build failed: /nix/store/0rcn6d4kxx8wv6wrqjy6sbh9k3qhl1x2-sona-manager.",
             "a store path"),
            ("The password box in Sona Manager reads its label twice with Linda.",
             "the word password alone"),
    ):
        code, a = send(report(title="A harmless " + what[:40], text=text))
        check(a["status"] == "public", f"stays public: {what} ({a.get('message', '')[:80]})")

    for text, title, what in (
            ("Look https://spam.example/aaaaaaaaaaaa https://spam.example/bbbbbbbbbbbbbbb ok",
             "Great offer for you all", "mostly links"),
            ("Please read this page, it explains the problem: https://bit.ly/3xyzabc",
             "Explained on a page", "a shortened link"),
            ("Best online casino bonus here, sign up now and win big money.",
             "Win money now friends", "a bad word"),
            ("THIS IS COMPLETELY BROKEN AND NOTHING WORKS AT ALL ON MY COMPUTER EVER!!!",
             "Everything broken now", "shouting"),
    ):
        code, a = send(report(title=title, text=text))
        check(a["status"] == "private" and a["why"] == "doubtful",
              f"doubtful, private: {what} ({a.get('message', '')[:80]})")
    same = "My braille display stops after the computer wakes up from sleep, every time."
    send(report(title="Braille stops after sleep", text=same))
    code, a = send(report(title="Braille dies when waking", text=same))
    check(a["status"] == "private" and a["why"] == "doubtful" and "same text" in a["message"],
          "the same text again: doubtful")

    # Rate limits.
    store2 = fb.Store(os.path.join(scratch, "rate.sqlite"))
    results = [store2.submit(report(title=f"Problem number {n} here",
                                    text=GOOD_TEXT + f" Try {n}, part {n * 7}."), "203.0.113.9", now + n)
               for n in range(6)]
    check([c for c, _ in results[:5]] == [200] * 5 and results[5][0] == 429
          and "last hour" in results[5][1]["message"], "5 an hour from one address, the 6th refused")
    code, _a = store2.submit(report(title="From another address", text=GOOD_TEXT + " Other."),
                             "203.0.113.10", now + 7)
    check(code == 200, "another address is not held back")
    v6 = [store2.submit(report(title=f"Six problem {n} here", text=GOOD_TEXT + f" V6 {n}."),
                        f"2001:db8:1:2::{n + 1:x}", now + n) for n in range(6)]
    check(v6[5][0] == 429, "IPv6: six addresses in one /64 count as one")
    code, _a = store2.submit(report(title="Other network ok", text=GOOD_TEXT + " Net."),
                             "2001:db8:1:3::1", now)
    check(code == 200, "IPv6: another /64 is not held back")
    day = [store2.submit(report(title=f"Daily item {n} here", text=GOOD_TEXT + f" Day {n}."),
                         "203.0.113.50", now + n * 3700)[0] for n in range(21)]
    check(day[:20] == [200] * 20 and day[20] == 429, "20 a day from one address, the 21st refused")

    # Duplicates.
    store3 = fb.Store(os.path.join(scratch, "dup.sqlite"))
    _c, first = store3.submit(report(title="Linda stops talking after update"), "192.0.2.1", now)
    _c, second = store3.submit(report(title="Linda stops talking after the update",
                                      text="Since today's update Linda goes quiet after a minute."),
                               "192.0.2.2", now + 60)
    check(second.get("merged") and second["id"] == first["id"],
          "a similar title from someone else is counted with the first")
    _c, third = store3.submit(report(title="linda stops talking after update!",
                                     text="Same person again, adding that it happens in Firefox."),
                              "192.0.2.2", now + 120)
    count = store3.db.execute("SELECT count FROM items WHERE id=?", (first["id"],)).fetchone()[0]
    check(third.get("merged") and count == 2, "the same person again is not counted twice")
    _c, other = store3.submit(report(title="Linda stops talking after update", kind="feature",
                                     text="A feature: a setting so Linda can never stop talking."),
                              "192.0.2.3", now + 180)
    check(not other.get("merged"), "the same title of the other kind is not merged")
    _c, late = store3.submit(report(title="Linda stops talking after update",
                                    text="Weeks later this happens again on my laptop computer."),
                             "192.0.2.4", now + 15 * 86400)
    check(not late.get("merged"), "after 14 days a similar title is new again")
    feed = store3.feed()
    check([i["count"] for i in feed if i["id"] == first["id"]] == [2]
          and len([i for i in feed if i["id"] == first["id"]][0]["more"]) == 2,
          "the feed has the count and the others' words")


class StandInNtfy(http.server.BaseHTTPRequestHandler):
    got = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        StandInNtfy.got.append((self.headers.get("Authorization"), json.loads(body)))
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *a):
        pass


def call(method, url, body=None, headers=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=10) as r:
            return r.status, r.read().decode(), dict(r.headers)
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode(), dict(err.headers)


def live(sona, scratch):
    secret = "s" * 48
    creds = os.path.join(scratch, "creds")
    os.makedirs(creds)
    with open(os.path.join(creds, "feed-secret"), "w") as f:
        f.write(secret + "\n")
    with open(os.path.join(creds, "ntfy-token"), "w") as f:
        f.write("tk_standin\n")
    ntfy = http.server.ThreadingHTTPServer(("127.0.0.1", 0), StandInNtfy)
    threading.Thread(target=ntfy.serve_forever, daemon=True).start()
    port = free_port()
    env = dict(os.environ, CREDENTIALS_DIRECTORY=creds, STATE_DIRECTORY=scratch,
               SONA_FEEDBACK_PORT=str(port), SONA_FEEDBACK_NOTIFY_EVERY="1",
               NTFY_URLS=f"http://127.0.0.1:{ntfy.server_address[1]}",
               SONA_FEEDBACK_PUBLIC=f"http://127.0.0.1:{port}/feedback")
    server = subprocess.Popen([sys.executable, os.path.join(sona, "feedback-server",
                                                             "sona-feedback-server")], env=env)
    base = f"http://127.0.0.1:{port}/feedback"
    try:
        for _ in range(100):
            try:
                if call("GET", base + "/health")[0] == 200:
                    break
            except OSError:
                time.sleep(0.1)
        code, text, _h = call("POST", base + "/submit", raw=b'{"kind": "problem", "title": "\xff\xfe"}')
        check(code == 400 and "UTF-8" in text, "the server refuses text that is not UTF-8")
        code, text, _h = call("POST", base + "/submit", raw=b"x" * 70000)
        check(code == 400 and "too big" in text, "the server refuses a body over 64 KB")
        code, text, _h = call("GET", base + "/approved")
        check(code == 401, "the feed wants the secret")
        code, text, _h = call("GET", base + "/approved", headers={"Authorization": "Bearer nope"})
        check(code == 401, "the feed refuses a wrong secret")
        auth = {"Authorization": "Bearer " + secret}

        code, text, _h = call("POST", base + "/submit", report(
            title="Sona Manager reads a button twice",
            text="On the Feedback page the Send button is read twice by the screen reader.",
            details="Sona version: from December 22, 2026\nScreen reader: Linda"),
            headers={"X-Real-IP": "192.0.2.77"})
        first = json.loads(text)
        check(code == 200 and first["status"] == "public" and "/status/" in first["status_url"],
              "a public one gets a status address")
        code, text, _h = call("GET", first["status_url"])
        check(code == 200 and "not on GitHub yet" in text, "its status: not on GitHub yet")
        secret_words = "My password is CorrectHorse99 and the login fails each morning."
        code, text, _h = call("POST", base + "/submit", report(
            title="Login fails each morning", text=secret_words),
            headers={"X-Real-IP": "192.0.2.78"})
        priv = json.loads(text)
        check(priv["status"] == "private" and "status_url" not in priv,
              "a private one: no status address")
        end = time.time() + 15
        while time.time() < end and not StandInNtfy.got:
            time.sleep(0.2)
        check(len(StandInNtfy.got) == 1, "Chase's phone is told once about the private one")
        if StandInNtfy.got:
            auth_header, msg = StandInNtfy.got[0]
            whole = json.dumps(msg)
            check(auth_header == "Bearer tk_standin" and msg["topic"] == "sona-feedback",
                  "on the topic sona-feedback, with the service's own token")
            check("CorrectHorse99" not in whole and "Login fails" not in whole
                  and "password" not in whole.lower() and "sona-feedback-admin" in whole,
                  f"the phone message holds none of its words ({msg['message']})")

        # The GitHub side, with a made-up GitHub.
        script = os.path.join(sona, "feedback-server", "feedback-to-issues")
        gstate = os.path.join(scratch, "github.json")
        genv = dict(os.environ, SONA_FEEDBACK_URL=base, SONA_FEEDBACK_SECRET=secret,
                    GITHUB_REPOSITORY="sona-linux/Sona")

        def post(*extra):
            p = subprocess.run([sys.executable, script, "--dry-run", "--state", gstate, *extra],
                               env=genv, capture_output=True, text=True, timeout=60)
            return p.returncode, p.stdout + p.stderr

        def gh():
            with open(gstate) as f:
                return json.load(f)

        rc, out = post("--no-ack")
        check(rc == 0 and len(gh()["issues"]) == 1, "a half-finished run makes the issue")
        rc, out = post()
        state = gh()
        check(rc == 0 and len(state["issues"]) == 1 and "already issue" in out,
              "the next run finds that issue and does not post it again")
        issue = state["issues"][0]
        check(issue["labels"] == ["feedback: problem"] and
              state["labels"] == ["feedback: problem", "feedback: feature"],
              "labelled feedback: problem, and both labels made")
        check("CorrectHorse99" not in json.dumps(state) and "Login fails" not in json.dumps(state),
              "the private one never reaches GitHub")
        check("sona-feedback-id: 1 -->" in issue["body"] and "    Screen reader: Linda" in issue["body"],
              "the issue has its hidden number and the computer details")
        code, text, h = call("GET", first["status_url"])
        check(code == 302 and h.get("Location") == issue["html_url"],
              "its status address now leads to the issue")
        check(issue["html_url"].startswith("https://github.com/sona-linux/Sona/issues/"),
              f"the issue is on sona-linux/Sona, Sona's home since December 23, 2026 ({issue['html_url']})")
        check(subprocess.run([sys.executable, script, "--help"], capture_output=True, text=True)
              .stdout.count("GITHUB_REPOSITORY (sona-linux/Sona)") == 1,
              "the script's own default is sona-linux/Sona")
        rc, out = post()
        check("0 waiting" in out and len(gh()["issues"]) == 1, "nothing is posted twice")

        code, text, _h = call("POST", base + "/submit", report(
            title="Sona Manager reads the button twice",
            text="The Send button on Feedback is spoken two times, also @octocat has it."),
            headers={"X-Real-IP": "192.0.2.79"})
        dup = json.loads(text)
        check(dup.get("merged") and dup.get("issue_url") == issue["html_url"],
              "a similar one later is counted with the posted issue")
        rc, out = post()
        state = gh()
        check(len(state["comments"]) == 1 and state["comments"][0]["body"].startswith("+1 (1 more person)"),
              "a +1 comment: +1 (1 more person)")
        check("@⁠octocat" in state["comments"][0]["body"],
              "an @name in someone's words notifies nobody")
        rc, out = post()
        check(len(gh()["comments"]) == 1, "the +1 is not posted twice")

        state["issues"][0]["state"] = "closed"
        with open(gstate, "w") as f:
            json.dump(state, f)
        call("POST", base + "/submit", report(
            title="Sona Manager reads a button twice",
            text="It is back again: the Send button is read twice since this morning."),
            headers={"X-Real-IP": "192.0.2.80"})
        rc, out = post()
        state = gh()
        check(len(state["issues"]) == 2 and "after #1001 was closed" in state["issues"][1]["body"],
              "after the issue was closed, new reports get a new issue that points to it")
        rc, out = post()
        check(len(gh()["issues"]) == 2 and len(gh()["comments"]) == 1, "and that is not posted twice")
        code, text, _h = call("POST", base + "/ack", {"id": 2, "issue_number": 5, "count": 1,
                                                      "issue_url": "https://github.com/x/y/issues/5"},
                              headers=auth)
        check(code == 409, "a private one can not be marked as posted")
        # An issue posted before Sona moved keeps its old address, which
        # GitHub sends on to sona-linux/Sona.
        old_url = "https://github.com/chasecichorz/Sona/issues/1001"
        code, text, _h = call("POST", base + "/ack", {"id": 1, "issue_number": 1001, "count": 1,
                                                      "issue_url": old_url}, headers=auth)
        code2, _t, h = call("GET", first["status_url"])
        check(code == 200 and code2 == 302 and h.get("Location") == old_url,
              "an issue from before the move, at chasecichorz/Sona, still leads there")
        rc, out = subprocess.run([sys.executable, script], env=dict(genv, SONA_FEEDBACK_SECRET=""),
                                 capture_output=True, text=True).returncode, ""
        check(rc == 0, "without the secret (a fork) the script does nothing and does not fail")
        rc, out = subprocess.run([sys.executable, script, "--dry-run"],
                                 env=dict(genv, SONA_FEEDBACK_URL=f"http://127.0.0.1:{free_port()}/feedback"),
                                 capture_output=True, text=True).returncode, ""
        check(rc == 0, "a server that is away does not fail the job")

        # The admin command, on the same database.
        admin = os.path.join(sona, "feedback-server", "sona-feedback-admin")
        aenv = dict(os.environ, SONA_FEEDBACK_DB=os.path.join(scratch, "feedback.sqlite"))
        out = subprocess.run([sys.executable, admin, "list"], env=aenv, capture_output=True,
                             text=True).stdout
        check("2: " in out and "may hold private details" in out, "admin list shows the private one")
        out = subprocess.run([sys.executable, admin, "show", "2"], env=aenv, capture_output=True,
                             text=True).stdout
        check("CorrectHorse99" in out, "admin show reads it in full, on the server")
        p = subprocess.run([sys.executable, admin, "publish", "2"], env=aenv, capture_output=True,
                           text=True)
        check(p.returncode != 0, "one that may hold a password can not be published")
        subprocess.run([sys.executable, admin, "delete", "2"], env=aenv, capture_output=True)
        out = subprocess.run([sys.executable, admin, "show", "2"], env=aenv, capture_output=True,
                             text=True).stdout
        check("CorrectHorse99" not in out and "deleted" in out, "admin delete wipes its words")
    finally:
        server.terminate()
        server.wait(10)
        ntfy.shutdown()


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    sona = os.path.abspath(sys.argv[1])
    fb = load(os.path.join(sona, "feedback-server", "sona-feedback-server"), "sona_feedback_server")
    scratch = tempfile.mkdtemp(prefix="sona-feedback-")
    try:
        rules(fb, scratch)
        os.makedirs(os.path.join(scratch, "live"))
        live(sona, os.path.join(scratch, "live"))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print(f"{len(fails)} failed." if fails else "All feedback server checks passed.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
