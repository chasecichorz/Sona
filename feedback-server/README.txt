Sona feedback: problem reports and feature requests
===================================================

People send a problem report or a feature request from Sona Manager's
Feedback category, or with "sona feedback" in a terminal. No account is
needed. It goes to Sona's own server, https://sonalinux.com/feedback/.
Public ones become GitHub issues on chasecichorz/Sona; private ones are
read by the Sona team only, on the server.

The parts
---------

- sona-feedback-server: the service on Sona's server. Python's standard
  library only. It listens on 127.0.0.1:2590; nginx passes
  https://sonalinux.com/feedback/ to it, with a body limit of 64 KB and at
  most 1 request a second per address (nginx-location.conf,
  nginx-zone.conf). It runs as a systemd service with no account of its
  own (DynamicUser) and a locked-down unit (sona-feedback.service). It
  keeps everything in one SQLite file, /var/lib/private/sona-feedback.
  Sender addresses are never kept, only a salted hash of each (an IPv6
  address counts as its /64).
- sona-feedback-admin: for the Sona team, as root on the server. Reads
  the private queue, shows one in full, lets a doubtful one go public,
  deletes one.
- server-setup: installs or updates all of it on the server. Run it there
  as root, from a copy of this folder. Safe to run again.
- feedback-to-issues: run by GitHub's "Feedback to issues" job
  (.github/workflows/feedback-to-issues.yml) every 15 minutes, and by
  hand from the Actions tab. It makes the GitHub issues.

What the server does with each submission
-----------------------------------------

1. Refuses it, with a plain reason the person is told, when the title is
   not 5 to 120 characters, the description not 20 to 5000, either has
   control or invisible characters, there are more than 3 links, or the
   address sent too many: 5 kept in an hour, 20 in a day, 30 tries of any
   kind in an hour.
2. Keeps it private when the sender asked for that, or when it seems to
   hold a password ("my password is", "root password"), a private key, a
   token (ghp_, github_pat_, sk-, xox, AKIA, glpat-, a JWT, and similar), a
   card number (checked with Luhn), a phone number or an email address
   (Sona's own support number and sonalinux.com addresses excepted). The
   person is told why, and to change a real password.
3. Keeps it private as doubtful when it looks like spam or abuse: a
   shortened link, mostly links, a title that is a link, a word from a
   small list, mostly capitals, one character many times, few letters,
   or the same text sent before in the last 7 days. A person looks first:
   sona-feedback-admin publish lets it go public.
4. Otherwise approves it. If one of the same kind with a similar title
   came in the last 14 days, it is counted with that one (the same person
   is counted once) instead of becoming a new issue.

For private ones, Chase's phone is told on the ntfy topic sona-feedback
that one came in: only its number, its kind, and why in a few words.
Never its title or its words. At most one message every 10 minutes.

The approved ones, and the server's link to GitHub
--------------------------------------------------

The server holds no GitHub credential at all. GitHub's job fetches
/feedback/approved and tells the server what each became with
/feedback/ack. Both need the feed's shared secret: on the server in
/root/secrets/sona-feedback-feed-secret, on GitHub the repository secret
SONA_FEEDBACK_SECRET. Ten wrong tries in 10 minutes from one address are
refused for a while. The job writes issues with the repository's own
GITHUB_TOKEN (issues: write only). A new one becomes an issue labelled
"feedback: problem" or "feedback: feature"; one more people sent gets a
"+1" comment; if its issue was closed, a new issue points to the old
one. A hidden mark in each issue and comment means nothing is posted
twice, even after a run that stopped half-way.

Each public submission gets a status address,
https://sonalinux.com/feedback/status/CODE, that leads to its issue once
it is posted.

Turning it off
--------------

On the server:  sudo systemctl disable --now sona-feedback
Sona Manager then says the server could not be reached. To stop the
issues only, turn off the "Feedback to issues" workflow in GitHub's
Actions tab. Nothing else on the server depends on it.

Tests
-----

- python3 checks/feedback-server-test.py SONA-FOLDER: the rules, the
  real server on 127.0.0.1 with a stand-in ntfy, and feedback-to-issues
  --dry-run against it. No network, no GitHub.
- checks/feedback-page-test.py: Sona Manager's Feedback page on a hidden
  display, sending to this server run on 127.0.0.1. See its first lines
  for how to run it with a session bus of its own.
