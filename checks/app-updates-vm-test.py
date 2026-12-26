# checks/app-updates-vm-test.py: Sona's apps update every day on their
# own, apart from the core, with the real "sona update apps", the real
# timers' services, the real Nix and the real app-pins.nix, in a virtual
# machine nobody sees.
#
#   nix build -L .#sona-app-updates-test
#
# GitHub is a stand-in inside the machine (checks/fake-github.py): a small
# made-up Sona (main and stable branches) with one app input, sona-studio,
# whose own repository is there too, and three programs with a recipe in it
# (program-versions.json). The made-up Sona reads the computer's
# sona-app-pins.json with Sona's real app-pins.nix. The list of app
# versions is published on the app-pins branch by the real
# tools/publish-app-pins.sh (its checks are stand-ins). Building and
# switching are stand-ins that evaluate what the real ones would build:
# the Sona (core) commit and the app version it was built with. Nothing
# goes out to the internet. After that:
#   - a computer on weekly updates gets the app's new version from main's
#     list while its core stays on stable, and flake.lock is not touched;
#   - an app that is open (it runs in a terminal) is skipped, and the
#     half-hourly service updates it after it was closed;
#   - "sona revert" goes back from the app update, and that version does
#     not come again the next day; the next newer one does;
#   - while the machine runs another system version than its newest one,
#     as after choosing an older one in the boot menu, nothing is changed;
#   - a program with a recipe in Sona is updated the same way, one that is
#     not installed is not spoken of, and one of the core waits;
#   - with daily app updates turned off, the daily service does nothing;
#   - the next weekly release brings the core and that app version
#     together, and the list is then passed over;
#   - an update that a timer started while the internet is away (as when a
#     computer wakes up and its Wi-Fi is not back yet) waits for it. When
#     GitHub can't be reached, the half-hourly timer's service starts it
#     again until it works, and its service never counts as failed. The
#     nightly update does the same, unless it was switched off by then;
#   - while Sona's own store of ready-built parts is down, Nix is told to go
#     without it;
#   - the programs from Flathub (flatpak is a stand-in) are updated with the
#     apps, for each person as that person, never as root. The one who asked
#     hears of their own and does not wait for the other one's, which a
#     service brings with a notice. The nightly update of everything brings
#     them, too;
#   - an update that brings a newer Sona Manager, and with it newer services,
#     is not stopped by its own switch when it runs in one of them (the
#     nightly update), doesn't wait for one that waits for it, and doesn't
#     end one that still downloads from Flathub. For these three the switch
#     is a real one, to a system version that is there already.

import json

start_all()
machine.wait_for_unit("multi-user.target", timeout=600)

GIT = "export HOME=/root GIT_CONFIG_NOSYSTEM=1 GIT_AUTHOR_NAME=Test GIT_AUTHOR_EMAIL=t@example.invalid GIT_COMMITTER_NAME=Test GIT_COMMITTER_EMAIL=t@example.invalid"


def at(day, hour=10):
    when = f"2026-12-{day:02d}T{hour:02d}:00:00Z"
    return f"GIT_COMMITTER_DATE='{when}' GIT_AUTHOR_DATE='{when}'"


with subtest("A stand-in GitHub, with a made-up Sona and its app"):
    machine.succeed(f"""
      set -e
      {GIT}
      git init --quiet --initial-branch=main /srv/sona-studio
      cd /srv/sona-studio
      echo 1 > VERSION
      git add -A
      {at(1)} git commit --quiet -m one
      git init --quiet --initial-branch=main /srv/Sona
      cd /srv/Sona
      cp /etc/sona-test/app-pins.nix app-pins.nix
      mkdir installer
      cp /etc/sona-test/flake.nix installer/flake.nix
      cat > flake.nix <<'EOF'
{{
  inputs.sona-studio.url = "github:sona-linux/sona-studio";
  inputs.sona-studio.flake = false;
  outputs = inputs@{{ self, ... }}:
    let
      lib = {{
        filter = builtins.filter;
        mapAttrs = builtins.mapAttrs;
        genAttrs = names: f: builtins.listToAttrs (map (n: {{ name = n; value = f n; }}) names);
        filterAttrs = p: s: builtins.listToAttrs (builtins.filter (x: p x.name x.value)
          (map (n: {{ name = n; value = s.${{n}}; }}) (builtins.attrNames s)));
        optionalString = yes: text: if yes then text else "";
      }};
      # As Sona's flake.nix reads the computer's sona-app-pins.json.
      pinsFor = dir: import ./app-pins.nix {{
        inherit lib inputs;
        lock = builtins.fromJSON (builtins.readFile ./flake.lock);
        names = [ "sona-studio" ];
        pins = if builtins.pathExists (dir + "/sona-app-pins.json")
          then builtins.fromJSON (builtins.readFile (dir + "/sona-app-pins.json")) else {{ }};
        coreTime = self.lastModified or 0;
        catalog = {{ }};
        programs = builtins.fromJSON (builtins.readFile ./program-versions.json);
      }};
    in {{
      lib.appInputNames = [ "sona-studio" ];
      lib.sonaSystem = args: let p = pinsFor args.dir; in {{
        built = "${{self.rev or "dirty"}} app ${{builtins.readFile "${{p.inputs.sona-studio}}/VERSION"}}";
        versions = builtins.toJSON p.versions;
      }};
    }};
}}
EOF
      printf "What's new\\n\\n- One.\\n" > WHATS-NEW.txt
      # The publisher hands these to the computer it tries a list on. (Here
      # a stand-in does the trying.)
      mkdir checks
      touch program-starts.nix checks/program-starts-test.py
      echo '{{ "rsgames": {{ "version": "1.0", "hash": "sha256-1" }},
              "mega-city": {{ "version": "1.0", "hash": "sha256-1" }},
              "fenrir": {{ "version": "1.0", "hash": "sha256-1", "part": "core" }} }}' > program-versions.json
    """)
    machine.wait_for_unit("fake-github.service")
    machine.wait_until_succeeds("curl -sf https://api.github.com/repos/sona-linux/sona-studio/commits/main | grep -q sha", timeout=120)
    machine.succeed(f"""
      set -e
      {GIT}
      cd /srv/Sona
      git add -A
      nix flake lock 2>&1
      git add -A
      {at(2)} git commit --quiet -m one
      git branch stable
    """)

core1 = machine.succeed("git -C /srv/Sona rev-parse stable").strip()

with subtest("Stand-ins for building and switching"):
    machine.succeed("""
      set -e
      sw=$(readlink -f /run/current-system/sw)
      mkdir -p /tmp/fakebin
      cp -a "$sw"/bin/. /tmp/fakebin/
      rm -f /tmp/fakebin/nixos-rebuild
      cat > /tmp/fakebin/nixos-rebuild <<'EOF'
#!/bin/sh
# STAND-IN: what the real one would build, from flake.lock as it is.
echo "nixos-rebuild $*" >> /tmp/ran
echo "$NIX_CONFIG" > /tmp/nix-config
nix eval --no-update-lock-file --raw /etc/nixos#nixosConfigurations.sona.built > /tmp/built.new || exit 1
nix eval --no-update-lock-file --raw /etc/nixos#nixosConfigurations.sona.versions > /tmp/versions.new || exit 1
mv /tmp/built.new /tmp/built
# As the new system's /etc/sona/app-versions.json (app-pins.nix).
rm -f /etc/sona/app-versions.json
mv /tmp/versions.new /etc/sona/app-versions.json
# At the end of this test it takes its time, and then really switches, the
# way nixos-rebuild does it.
[ -s /tmp/switch-to ] || exit 0
touch /tmp/building
while [ -e /tmp/hold ]; do sleep 0.2; done
new=$(cat /tmp/switch-to)
ln -sfn "$new" /nix/var/nix/profiles/system
exec systemd-run --collect --no-ask-password --quiet --service-type=exec \
  --unit=nixos-rebuild-switch-to-configuration --wait --verbose --output=cat \
  "$new/bin/switch-to-configuration" test
EOF
      chmod +x /tmp/fakebin/nixos-rebuild
      sed -i "1s|.*|#!$(readlink -f /run/current-system/sw/bin/sh)|" /tmp/fakebin/nixos-rebuild
      # In this system version and in the one it switches to.
      newer=$(readlink -f /run/current-system/specialisation/newer/sw)
      mount --bind /tmp/fakebin "$sw/bin"
      mountpoint -q "$newer/bin" || mount --bind /tmp/fakebin "$newer/bin"
    """)
    machine.succeed("grep -q STAND-IN /run/current-system/sw/bin/nixos-rebuild")
    # A test machine has no system profile. On a real computer it names the
    # newest system version, which is the one that runs.
    machine.succeed("ln -sfn \"$(readlink -f /run/current-system)\" /nix/var/nix/profiles/system")
    machine.succeed("test \"$(cat /etc/sona/flake)\" = /etc/nixos#sona")
    # The real services and timers are there.
    machine.succeed("systemctl cat sona-app-updates.service sona-app-updates-waiting.service")
    machine.succeed("systemctl is-enabled sona-app-updates.timer sona-app-updates-waiting.timer")

with subtest("A computer on weekly updates, installed from stable"):
    machine.succeed("""
      set -e
      mkdir -p /etc/nixos
      sed -e 's/@@username@@/sona/' /etc/sona-test/flake.nix > /etc/nixos/flake.nix
      grep -q 'inputs.sona.url = "github:sona-linux/Sona/stable";' /etc/nixos/flake.nix
      echo '{ ... }: { }' > /etc/nixos/configuration.nix
      echo '{ ... }: { }' > /etc/nixos/hardware-configuration.nix
      rm -f /etc/nixos/flake.lock /etc/nixos/sona-app-pins.json
      nix flake lock --refresh /etc/nixos
      nixos-rebuild switch --flake /etc/nixos#sona
    """)
    assert machine.succeed("cat /tmp/built").strip() == f"{core1} app 1"


def lock_hash():
    return machine.succeed("sha256sum /etc/nixos/flake.lock /etc/nixos/flake.nix")


def built():
    return machine.succeed("cat /tmp/built").strip()


# The app gets a fix; main takes it in, with a change of the core too.
# Stable stays where it is (the weekly release has not come yet).
machine.succeed(f"""
  set -e
  {GIT}
  cd /srv/sona-studio
  echo 2 > VERSION
  git add -A
  {at(5)} git commit --quiet -m two
  cd /srv/Sona
  nix flake update sona-studio
  echo '- Two, a change of the core.' >> WHATS-NEW.txt
  git add -A
  {at(6)} git commit --quiet -m two
""")
core2 = machine.succeed("git -C /srv/Sona rev-parse main").strip()



def publish():
    out = machine.succeed(f"""
      set -e
      {GIT}
      rm -rf /tmp/pub
      git clone --quiet /srv/Sona /tmp/pub
      cd /tmp/pub
      SONA_PINS_CHECKS=true SONA_PINS_NAMES='["sona-studio"]' \\
        SONA_PINS_STABLE_CHECK='nix eval --raw "path:$1#nixosConfigurations.sona.built"' \\
        bash /etc/sona-test/publish-app-pins.sh "$(git rev-parse HEAD)" 2>&1
    """)
    print(out)
    assert "Published the app versions" in out, out
    return json.loads(machine.succeed("git -C /srv/Sona show app-pins:app-pins.json"))


with subtest("main's app versions are published, after its checks"):
    pins = publish()
    assert pins["from"]["rev"] == core2, pins
    assert list(pins["inputs"]) == ["sona-studio"], pins

with subtest("An open app is not updated under the person"):
    before = lock_hash()
    # Sona Studio, open in a terminal.
    machine.succeed("""
      set -e
      mkdir -p /tmp/apps
      printf '#!/bin/sh\nwhile :; do sleep 2; done\n' > /tmp/apps/sona-studio
      sed -i "1s|.*|#!$(readlink -f "$(command -v sh)")|" /tmp/apps/sona-studio
      chmod +x /tmp/apps/sona-studio
      command -v script
      (setsid script -qfc /tmp/apps/sona-studio /dev/null >/dev/null 2>&1 &)
    """)
    machine.wait_until_succeeds("pgrep -f '^/nix/store/[^ ]* /tmp/apps/sona-studio$'", timeout=60)
    out = machine.succeed("sona update apps 2>&1")
    print(out)
    assert "Sona Studio is open" in out, out
    assert built() == f"{core1} app 1", built()
    machine.succeed("test ! -e /etc/nixos/sona-app-pins.json")
    machine.succeed("test -e /var/lib/sona/app-updates-waiting")
    assert lock_hash() == before
    # Still open: the half-hourly service leaves it.
    machine.succeed("systemctl start sona-app-updates-waiting.service")
    assert built() == f"{core1} app 1", built()

with subtest("Closed, it is updated by the half-hourly service; the core stays"):
    pid = machine.succeed("pgrep -f '^/nix/store/[^ ]* /tmp/apps/sona-studio$'").strip()
    machine.succeed(f"kill {pid}")
    machine.wait_until_fails("pgrep -f '^/nix/store/[^ ]* /tmp/apps/sona-studio$'", timeout=60)
    machine.succeed("rm -f /tmp/github.log")
    machine.succeed("systemctl start sona-app-updates-waiting.service")
    print(machine.succeed("journalctl -u sona-app-updates-waiting.service --no-pager | tail -n 20"))
    assert built() == f"{core1} app 2", built()
    assert lock_hash() == before, "flake.lock or flake.nix changed"
    machine.succeed("test ! -e /var/lib/sona/app-updates-waiting")
    # It used the list it had: nothing was asked of GitHub.
    machine.succeed("test ! -s /tmp/github.log")
    versions = json.loads(machine.succeed("cat /etc/sona/app-versions.json"))
    assert versions["inputs"]["sona-studio"]["pinned"] is True, versions
    changes = machine.succeed("sona changes")
    print(changes)
    assert "Updated: Sona Studio." in changes, changes


def daily(service="sona-app-updates.service"):
    """The daily timer's service, and what it said this time."""
    since = machine.succeed("date '+%F %T'").strip()
    code, out = machine.execute(f"sleep 1; systemctl start {service} 2>&1")
    said = machine.succeed(f"journalctl -u {service} --no-pager -o cat --since '{since}'")
    print(said)
    assert code == 0, out
    return said


with subtest("sona revert goes back from the app update, and it does not come again"):
    number = machine.succeed("sona changes | grep -m1 'Updated: Sona Studio' | sed 's/^Change \\([0-9]*\\),.*/\\1/'").strip()
    out = machine.succeed(f"sona revert {number} 2>&1")
    print(out)
    assert "The next newer one does." in out, out
    assert built() == f"{core1} app 1", built()
    machine.succeed("test ! -e /etc/nixos/sona-app-pins.json")
    assert lock_hash() == before
    said = daily()
    assert "that you took back does not come again by itself" in said, said
    assert built() == f"{core1} app 1", built()

# The app's next version, on main and on the list.
machine.succeed(f"""
  set -e
  {GIT}
  cd /srv/sona-studio
  echo 3 > VERSION
  git add -A
  {at(6)} git commit --quiet -m three
  cd /srv/Sona
  nix flake update sona-studio
  git add -A
  {at(7)} git commit --quiet -m "the app again"
""")
publish()

with subtest("An older system version from the boot menu: nothing is changed"):
    newest = machine.succeed("readlink /nix/var/nix/profiles/system").strip()
    machine.succeed("ln -sfn /srv /nix/var/nix/profiles/system")
    said = daily()
    assert "isn't running its newest system version" in said, said
    assert built() == f"{core1} app 1", built()
    machine.succeed(f"ln -sfn {newest} /nix/var/nix/profiles/system")

with subtest("Daily app updates turned off: the daily service does nothing"):
    out = machine.succeed("sona app-updates off 2>&1")
    assert "only when you update them" in out, out
    daily()
    assert built() == f"{core1} app 1", built()
    assert "only when you update them" in machine.succeed("sona app-updates")
    machine.succeed("sona app-updates on")
    said = daily()
    assert "Updated: Sona Studio." in said, said
    assert built() == f"{core1} app 3", built()
    assert lock_hash() == before

with subtest("A program with a recipe in Sona is updated too, but nothing of the core"):
    machine.succeed(f"""
      set -e
      {GIT}
      cd /srv/Sona
      sed -i 's/"1.0"/"1.1"/' program-versions.json
      git add -A
      {at(8)} git commit --quiet -m three
    """)
    core3 = machine.succeed("git -C /srv/Sona rev-parse main").strip()
    pins = publish()
    assert sorted(pins["programs"]) == ["mega-city", "rsgames"], pins
    machine.succeed("test -e /run/current-system/sw/bin/rsgames")
    machine.fail("test -e /run/current-system/sw/bin/sona-mega-city")
    out = machine.succeed("sona update apps 2>&1")
    print(out)
    assert "Updated: RS Games." in out and "Mega City" not in out, out
    versions = json.loads(machine.succeed("cat /etc/sona/app-versions.json"))
    assert versions["programs"]["rsgames"] == {"pinned": True, "rev": "1.1", "version": "1.1"}, versions
    assert "fenrir" not in versions["programs"], versions
    assert built() == f"{core1} app 3", built()
    assert lock_hash() == before

with subtest("The weekly release brings the core, and the list is passed over"):
    machine.succeed("git -C /srv/Sona branch -f stable main")
    out = machine.succeed("sona update 2>&1")
    print(out)
    assert built() == f"{core3} app 3", built()
    versions = json.loads(machine.succeed("cat /etc/sona/app-versions.json"))
    assert versions["from"] is None and versions["inputs"]["sona-studio"]["pinned"] is False, versions
    out = machine.succeed("sona update apps 2>&1")
    assert "up to date" in out, out

def next_version(number, hour):
    """The app's next version, on main and on the list."""
    machine.succeed(f"""
      set -e
      {GIT}
      cd /srv/sona-studio
      echo {number} > VERSION
      git add -A
      {at(9, hour)} git commit --quiet -m {number}
      cd /srv/Sona
      nix flake update sona-studio
      git add -A
      {at(9, hour + 1)} git commit --quiet -m "the app, version {number}"
    """)
    publish()


def said_by(service, words):
    machine.wait_until_succeeds(f"journalctl -b -u {service} --no-pager -o cat | grep -qF '{words}'", timeout=120)


def rests(service):
    """The service did what it had to, and no switch to a new system will
    say that it failed."""
    machine.wait_until_succeeds(f"systemctl show -p ActiveState --value {service} | grep -qx inactive", timeout=120)


STORES = "fake-nixos-store.service fake-sona-store.service"

with subtest("The Wi-Fi is not back yet: the daily update waits for it"):
    next_version(4, 10)
    machine.succeed(f"systemctl stop {STORES} fake-github.service")
    machine.succeed("systemctl start --no-block sona-app-updates.service")
    said_by("sona-app-updates.service", "There is no connection to the internet. Waiting for it")
    # Meanwhile the system is not kept from anyone.
    machine.succeed("flock --nonblock /run/sona-manager.lock true")
    machine.succeed(f"systemctl start fake-github.service {STORES}")
    said_by("sona-app-updates.service", "The connection to the internet is there. Going on.")
    rests("sona-app-updates.service")
    assert built() == f"{core3} app 4", built()
    assert machine.succeed("cat /tmp/nix-config").strip() == ""
    machine.succeed("test ! -e /var/lib/sona/updates-again/sona-app-updates")

with subtest("GitHub can't be reached: the half-hourly timer starts the update again"):
    next_version(5, 12)
    machine.succeed("systemctl stop fake-github.service")
    said = daily()
    assert "Is the internet connected?" in said and "Sona tries again within half an hour." in said, said
    rests("sona-app-updates.service")
    machine.succeed("test ! -e /var/lib/sona/app-updates-waiting")
    # Not yet.
    machine.succeed("systemctl start sona-app-updates-waiting.service; sleep 1")
    rests("sona-app-updates.service")
    assert built() == f"{core3} app 4", built()
    machine.succeed("test -e /var/lib/sona/updates-again/sona-app-updates")
    machine.succeed("systemctl start fake-github.service")
    machine.succeed("systemctl start sona-app-updates-waiting.service")
    machine.wait_until_succeeds("grep -q 'app 5' /tmp/built", timeout=120)
    rests("sona-app-updates.service")
    machine.succeed("test ! -e /var/lib/sona/updates-again/sona-app-updates")
    # Nothing waits any more, so the next time nothing is started.
    machine.succeed("systemctl start sona-app-updates-waiting.service")
    machine.succeed("systemctl show -p ConditionResult --value sona-app-updates-waiting.service | grep -qx no")

with subtest("The nightly update is tried again too, unless it was switched off"):
    # Switched on, NixOS has this link for it ("systemctl enable" makes none).
    wanted = "/run/systemd/system/timers.target.wants/sona-auto-update.timer"
    machine.succeed("systemctl stop fake-github.service")
    for on in (False, True):
        said = daily("sona-auto-update.service")
        assert "Sona tries again within half an hour." in said, said
        machine.succeed("test -e /var/lib/sona/updates-again/sona-auto-update")
        if on:
            machine.succeed("systemctl start fake-github.service")
            machine.succeed(f"mkdir -p $(dirname {wanted})"
                            f" && ln -s /etc/systemd/system/sona-auto-update.timer {wanted}"
                            " && systemctl daemon-reload")
        machine.execute("systemctl is-enabled sona-auto-update.timer")
        machine.succeed("systemctl start sona-app-updates-waiting.service")
        machine.wait_until_fails("test -e /var/lib/sona/updates-again/sona-auto-update", timeout=120)
        rests("sona-auto-update.service")
    said = machine.succeed("journalctl -b -u sona-auto-update.service --no-pager -o cat")
    print(said)
    assert said.count("Sona tries again") == 2 and "already up to date" in said.split("Sona tries again")[-1], said
    machine.succeed(f"rm {wanted} && systemctl daemon-reload")

with subtest("Sona's own store is down: the update goes on without it"):
    next_version(6, 14)
    machine.succeed("systemctl stop fake-sona-store.service")
    out = machine.succeed("sona update apps 2>&1")
    print(out)
    assert built() == f"{core3} app 6", built()
    settings = machine.succeed("cat /tmp/nix-config").split("\n")
    assert settings[1:4] == ["substituters = https://cache.nixos.org/", "max-jobs = 1", "cores = 1"], settings
    machine.succeed("systemctl start fake-sona-store.service")

with subtest("Each person's programs from Flathub are updated, as that person"):
    machine.succeed("""
      set -e
      cat > /tmp/fakebin/flatpak <<'EOF'
#!/bin/sh
# STAND-IN: one program, whose version is in a file in the home folder. The
# newest one is in /srv/flathub. It notes who runs it, and how.
app=$HOME/.local/share/flatpak/app/org.gnome.Mines
case "$1" in
  list) printf 'org.gnome.Mines\\t%s\\tMines\\tflathub\\n' "$(cat "$app/version")" ;;
  update)
    while [ -e "/srv/hold-$(id -un)" ]; do touch "/tmp/held-$(id -un)"; sleep 0.2; done
    echo "$(id -un) $(id -gn) $HOME ${XDG_RUNTIME_DIR-none} ${ROOTS_OWN-none} $(ps -o tty= -p $$)" >> "/srv/ran/$(id -un)"
    if cmp -s /srv/flathub "$app/version"; then echo "Nothing to update."; exit; fi
    echo "Updating app/org.gnome.Mines/x86_64/stable"
    cat /srv/flathub > "$app/version" ;;
esac
EOF
      chmod +x /tmp/fakebin/flatpak
      mkdir -m 777 /srv/ran
      for who in sona mia; do
        runuser -u $who -- mkdir -p /home/$who/.local/share/flatpak/app/org.gnome.Mines
        echo old | runuser -u $who -- tee /home/$who/.local/share/flatpak/app/org.gnome.Mines/version
      done
    """)

    def new_version():
        machine.succeed("date +%N > /srv/flathub")

    def ran():
        out = machine.succeed("cd /srv/ran; for f in *; do [ -e $f ] && cat $f; done; rm -f /srv/ran/*")
        return sorted(line.split() for line in out.splitlines())

    def news(who):
        path = f"/home/{who}/.local/state/sona/flathub-news.json"
        out = machine.succeed(f"[ -e {path} ] && stat -c %U {path} && cat {path}; rm -f {path}").splitlines()
        assert not out or (out[0] == who and json.loads(out[1])["programs"] == ["Mines"]), out
        return bool(out)

    def others():
        """The service for the other people's has done its work."""
        machine.wait_until_fails("systemctl is-active sona-flathub.service", timeout=60)

    new_version()
    daily()
    got = ran()
    print(got)
    assert [line[:3] for line in got] == [["mia", "users", "/home/mia"], ["sona", "users", "/home/sona"]], got
    assert all(line[-1] == "?" for line in got), got
    assert news("sona") and news("mia")
    # Asked for by sona, as sudo tells it.
    new_version()
    machine.succeed("rm -f /tmp/held-mia; touch /srv/hold-mia")
    out = machine.succeed("ROOTS_OWN=secret SUDO_USER=sona SUDO_UID=$(id -u sona) timeout 60 sona update apps 2>&1")
    print(out)
    assert "Updated from Flathub: Mines. Your other apps are up to date." in out, out
    assert out.count("Progress: Updating Mines.") == 1, out
    # Hers is still being downloaded, and was not waited for.
    machine.succeed("systemctl is-active sona-flathub.service")
    assert not news("mia")
    machine.succeed("rm /srv/hold-mia")
    others()
    print(machine.succeed("journalctl -b -u sona-flathub.service --no-pager -o cat"))
    got = ran()
    assert "mia" in [line[0] for line in got] and all(line[4] == "none" for line in got), got
    assert news("mia") and not news("sona")
    new_version()
    machine.succeed("sona app-updates off")
    daily()
    assert ran() == []
    out = machine.succeed("SUDO_USER=sona SUDO_UID=$(id -u sona) sona update 2>&1")
    print(out)
    assert "Updated from Flathub: Mines. Everything else was already up to date." in out, out
    others()
    assert news("mia") and not news("sona")
    new_version()
    said = daily("sona-auto-update.service")
    assert all(f"For {who}: Updated from Flathub: Mines." in said for who in ("mia", "sona")), said
    assert news("mia") and news("sona")
    machine.fail("test -e /root/.local/share/flatpak")

def next_release(day):
    machine.succeed(f"""
      set -e
      {GIT}
      cd /srv/Sona
      echo '- A change of the core on day {day}.' >> WHATS-NEW.txt
      git add -A
      {at(day)} git commit --quiet -m "day {day}"
      git branch -f stable main
    """)


this_version = machine.succeed("readlink -f /run/current-system").strip()
newer_version = machine.succeed("readlink -f /run/current-system/specialisation/newer").strip()

with subtest("The nightly update changes its own service, and goes on to its end"):
    next_release(10)
    machine.succeed(f"echo {newer_version} > /tmp/switch-to")
    said = daily("sona-auto-update.service")
    assert "The update is done." in said, said
    assert machine.succeed("readlink -f /run/current-system").strip() == newer_version
    changes = machine.succeed("sona changes")
    print(changes)
    assert changes.count("The update is done.") == 2, changes

with subtest("An update does not wait for a service that waits for it"):
    next_release(11)
    machine.succeed(f"""
      set -e
      echo {this_version} > /tmp/switch-to
      rm -f /tmp/building
      touch /tmp/hold /var/lib/sona/app-updates-waiting
      systemd-run --unit=somebody -E SUDO_USER=sona -E SUDO_UID=$(id -u sona) $(readlink -f /run/current-system/sw/bin/sona) update
    """)
    machine.wait_until_succeeds("test -e /tmp/building", timeout=120)
    machine.succeed("systemctl start --no-block sona-app-updates-waiting.service")
    machine.wait_until_succeeds("journalctl -b -u sona-app-updates-waiting.service | grep -q 'Waiting for it to finish'", timeout=60)
    machine.succeed("rm /tmp/hold")
    machine.wait_until_fails("systemctl is-active somebody.service", timeout=120)
    said = machine.succeed("journalctl -b -u somebody.service --no-pager -o cat")
    print(said)
    assert "The update is done." in said, said
    assert machine.succeed("readlink -f /run/current-system").strip() == this_version
    # And then it has its turn.
    machine.wait_until_succeeds("systemctl show -p ActiveState --value sona-app-updates-waiting.service | grep -qx inactive", timeout=120)

with subtest("An update does not end a download from Flathub that is still going on"):
    next_release(12)
    new_version()
    news("mia")
    machine.succeed(f"""
      set -e
      echo {newer_version} > /tmp/switch-to
      sona app-updates on
      rm -f /tmp/held-mia
      touch /srv/hold-mia
      systemctl start --no-block sona-app-updates.service
    """)
    machine.wait_until_succeeds("test -e /tmp/held-mia", timeout=60)
    out = machine.succeed("SUDO_USER=sona SUDO_UID=$(id -u sona) timeout 90 sona update 2>&1")
    print(out)
    assert "The update is done." in out, out
    assert machine.succeed("readlink -f /run/current-system").strip() == newer_version
    others()
    said = machine.succeed("journalctl -b -u sona-flathub.service --no-pager -o cat")
    assert "For mia: The programs from Flathub are being updated already." in said, said
    machine.succeed("systemctl show -p ActiveState --value sona-app-updates.service | grep -qx activating")
    machine.succeed("rm /srv/hold-mia")
    machine.wait_until_succeeds("systemctl show -p ActiveState --value sona-app-updates.service | grep -qx inactive", timeout=60)
    assert news("mia")
