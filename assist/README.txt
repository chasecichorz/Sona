Sona Assist
===========

Sona Assist lets someone using Sona ask a trusted helper to connect to
their computer and fix it from a command line, even when the screen reader
is not talking. The idea comes from SAS, the Stormux Assistance System, by
Storm Dragon (git.stormux.org/storm/sas). SAS-LICENSE.txt is its licence.

The files here
- sona-assist         what the person asking for help runs
                      (what a helper's computer runs is not part of Sona;
                      only helpers have it)
- desk                the help desk, which runs on the help server
- server-setup        sets the help desk up on the help server
- relay.json          where the help server is
- relay_known_hosts   the help server's identity, so nothing can pose as it
- helpers.pub         the helpers' public keys: who may connect when asked
- client_key          the key every Sona computer uses to reach the help
                      desk; see below

About client_key
This key is shared by every Sona computer, and it is here in public ON
PURPOSE: every Sona computer needs it to reach the help desk, so it cannot
be a secret. On the help server it is allowed to do exactly one thing:
open a tunnel on one of twenty ports and hand one short request to the
help desk program. It cannot get a command line, read files or reach
anything else there. It gives no way into anyone's computer: only the
helpers' own keys, which are not here, can do that, and only while that
person has asked for help.

How a session works
1. The person opens Sona Assist (the first button in Sona Manager's Get
   Support category, which Control+Alt+H opens; or sona-assist in a
   terminal), fills in what is wrong, and types their password. It is a
   window with a few fields. With no screen reader running, or when
   Control+Alt+H is pressed twice, the window speaks by itself. On the
   text console, the same is asked as questions.
2. Their computer starts a login service of its own that listens only on
   the computer itself, with the helpers' keys and no others, and opens a
   tunnel from the help server to it.
3. The help desk tells the helpers' computers, which say it aloud.
4. A helper accepts and logs in through the tunnel as the administrator.
   The helper chooses Desktop or Command line. Desktop switches Linda
   Remote on for the person, with a key made for that one time, and asks
   the helper's own Linda to connect, so the helper hears and controls
   the desktop and needs no command line. It goes off with the session.
   Through the same tunnel the helper can also copy files with scp or
   sftp, which give nothing the command line doesn't already have.
5. When the person presses Enter, or four hours pass, or the computer is
   restarted, the login service and the tunnel are gone. Nothing is left
   behind: no account, no password, no setting.

Voice help
In the window, "Talk with the helper by voice" (Alt+T) is off unless the
person checks it. Checked, the request says so, and once it is with the
helpers, Sona Chat opens in a window of its own (sona-chat --private
--transmit), joins the main room of Sona's Mumble server
(sonalinux.com:64738) as "NAME, Sona Assist", and transmits at once:
nothing has to be pressed. Everyone in the main room hears them. It has
no certificate, so the server never takes it and the person's usual Sona
Chat for one person, and it saves nothing to their server list. The
helper's Sona Chat opens there when the helper connects
(sona-assist-helper; Control+T talks). The window closes when the help
session ends. Only without Sona Chat is terminal Barnard used, in a
terminal, also without a certificate. The text console has no voice
help.

The help desk's own account
On the help server, the help desk runs as an account of its own,
sona-assist, that nobody can log in to. It has no password and gets no
terminal. The keys it accepts are in a file only the server's
administrator can change, and each key can do one thing:
- client_key, which every Sona computer has: open a tunnel on one of the
  ports in relay.json and hand one request to the help desk.
- a helper's key (helpers.pub): ask the help desk what is waiting, say
  "I am coming", and reach those tunnels. Nothing else on the server.
So a helper needs no login on the help server, only their own key.

Because client_key is public, anyone can pose as a Sona computer, so the
help desk is kept within limits:
- One connection, one help line. A sweeper on the server (the
  sona-assist-sweep service, run as root) watches which connection holds
  which tunnel port. A connection that holds more than one is closed at
  once. One that holds a line for a minute and a half without asking for
  help is closed too, and so is one that asks on a line it does not hold.
- A request is only taken when the login service of the person's
  computer really answers through the tunnel, with the key the request
  names. A line with nothing behind it is turned away.
- A new request waits 20 seconds, out of sight, before helpers hear of it
  (in pending/ until then, and in requests/ after). One that is made and
  dropped again at once never reaches them.
- Two requests may wait from one address (two people in one house), and
  four from one network (a /24, or for IPv6 a /64). One address may make
  six new requests in half an hour, one network twelve. A waiting request
  is never taken away for another while its owner is still connected.
- A connection whose other end has gone is closed after two minutes. The
  account as a whole may run 200 processes and use 1 GB of memory, and no
  more. Requests whose owner has gone are cleared away.

Setting up the help server
Copy this folder to the server (a Debian or Ubuntu server with python3)
and run, there:

    sudo ./server-setup

It makes the account, puts the help desk in /opt/sona-assist/desk, writes
the keys to /etc/ssh/sona-assist.keys, adds sshd settings for that one
account, sets its limits and starts the sweeper (sona-assist-sweep). The
server needs systemd and ssh-keyscan, and the help desk takes no requests
while the sweeper is not running. Then it asks sshd what it would do for the
account and compares: if something else in the server's settings is read
first and wins, it takes its settings out again and says which ones. Run
it again whenever helpers.pub, desk, relay.json or server-setup itself
changes. The top of server-setup says exactly what it does.

Becoming a helper
Helpers are people Sona's developer trusts with other people's computers,
so it is by invitation. A helper makes a key of their own, whose public
half is added to helpers.pub here (and server-setup is run again on the
help server), and gets the helper's program from the developer. In the
helper's ~/.ssh/config, the help desk is:

    Host sona-help-desk
        HostName sonalinux.com
        User sona-assist
        IdentityFile ~/.ssh/sona-help
        IdentitiesOnly yes
