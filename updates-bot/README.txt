Sona updates bot
================

A bot on Sona's Mumble server (sonalinux.com). When a pull request is
merged into main of github.com/chasecichorz/Sona, it tells every channel,
as a text message and out loud:

  Hey, Sona updates bot here. Just changed: Raw Life and similar games no
  longer crash at start.

Merges close together (within about two minutes of each other) become one
message: "Three changes just went in", then each one. More than five: the
first five, and "and N more". The daily automatic refreshes ("Refresh the
system", "Refresh programs") and other robots' pull requests are left out.
The pull request's title is what is said, so a plain title matters.

The files here
- sona-updates-bot          the bot
- mumble.py                 a small Mumble client, just what the bot needs
- sona-updates-bot.service  its systemd service
- server-setup              installs or updates it all on the server
- listen-test               a test listener: joins a channel, keeps what
                            it hears

How it hears of a merge
GitHub's webhook for Sona already reaches sona-ntfy-github on the server
(it sends Chase's phone messages; nginx passes
https://sonalinux.com/hooks/github to it). That program hands every
closed pull request on to the bot, unchanged and with GitHub's signature,
at 127.0.0.1:2589. The bot checks the signature itself, with the same
secret, so nothing else can make it talk. The lines in sona-ntfy-github
(it is not in this repository) are:

  BOT = "http://127.0.0.1:2589/merged"   # sona-updates-bot

  def hand_to_bot(body, signature):
      req = urllib.request.Request(BOT, data=body, method="POST", headers={
          "Content-Type": "application/json", "X-Hub-Signature-256": signature})
      try:
          with urllib.request.urlopen(req, timeout=10):
              pass
      except Exception as err:  # noqa: BLE001
          sonantfy.log(f"updates bot: {type(err).__name__}")

  and in do_POST, after the signature is checked and the JSON read:

      if event == "pull_request" and isinstance(payload, dict) and payload.get("action") == "closed":
          threading.Thread(target=hand_to_bot, args=(body, signature), daemon=True).start()

If the bot is off, sona-ntfy-github only logs "updates bot: URLError";
phone messages go on as before.

Speech
Piper, with the en_US lessac medium voice, in /opt/piper (eSpeak NG if
Piper is missing). The bot turns it into Opus and whispers it to the root
channel and every channel under it, so everyone hears it wherever they
are. The bot sits in the root channel. It is registered with its own
certificate (/root/secrets/mumble-updates-bot.pem), so nobody else can
take its name. Mumble's ACLs needed no change: everyone may already write
and whisper in every channel.

On the server
- Install or update:  sudo ./server-setup   (from a copy of this folder)
- Log:                sudo journalctl -u sona-updates-bot
- Turn it off:        sudo systemctl disable --now sona-updates-bot
- Test without GitHub: sign a made-up merged pull request with the webhook
  secret and post it to 127.0.0.1:2589/merged (or to sona-ntfy-github at
  127.0.0.1:2587/hooks/github, which also sends a phone message), while
  /usr/local/lib/sona-updates-bot/listen-test listens in a channel.
