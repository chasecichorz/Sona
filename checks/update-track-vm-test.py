# checks/update-track-vm-test.py: weekly or daily updates of Sona, with the
# real "sona update", "sona check" and "sona track" and the real Nix, in a
# virtual machine nobody sees.
#
#   nix build -L .#sona-update-track-test
#
# The machine is a Sona installed before weekly updates: its flake.nix is
# the installer's, with the bare address (main): github:sona-linux/Sona, or
# github:chasecichorz/Sona on a computer installed before Sona moved to
# github.com/sona-linux (December 23, 2026), which must be treated the
# same, and whose line Sona rewrites only with the new address.
# GitHub is a stand-in inside the machine (checks/fake-github.py, with its
# own certificate, and /etc/hosts sending github.com and api.github.com to
# it): a small made-up Sona with a main and a stable branch. Nothing goes
# out to the internet. Building and switching are stand-ins too (as in
# checks/reset-keep-test.py), but the stand-in nixos-rebuild checks that
# Nix takes /etc/nixos's flake.lock as it is (--no-update-lock-file), as
# the real one would read it. After that:
#   - "sona check" looks at the stable branch, and changes nothing;
#   - "sona update" moves the computer to weekly updates and gets stable,
#     says so once, and the next update does not;
#   - a computer that has a newer Sona from main than stable keeps it, in
#     a flake.lock Nix accepts for the stable branch;
#   - "sona track daily" goes back to main, and an update then gets main's
#     newest, and stays there;
#   - a computer set up by hand (like Chase's own) is not moved;
#   - an older computer's github:chasecichorz/Sona line is never rewritten
#     for the owner alone; when it is moved (to weekly), the new address is
#     written, and its kept flake.lock (owner chasecichorz) is still taken.

MOVED = "this computer now gets Weekly updates"
HELD = "already has a newer Sona than this week's version"

start_all()
machine.wait_for_unit("multi-user.target", timeout=600)

with subtest("A stand-in GitHub, with a made-up Sona"):
    machine.succeed("""
      set -e
      export HOME=/root GIT_CONFIG_NOSYSTEM=1
      git init --quiet --initial-branch=main /srv/Sona
      cd /srv/Sona
      git config user.name Test
      git config user.email test@example.invalid
      cat > flake.nix <<'EOF'
{
  outputs = { self }: {
    lib.sonaSystem = args: { built = self.rev or "dirty"; };
  };
}
EOF
      printf "What's new in Sona\\n==================\\n\\nDecember 1, 2026\\n----------------\\n\\n- One.\\n" > WHATS-NEW.txt
      git add -A
      GIT_COMMITTER_DATE='2026-12-01T10:00:00Z' git commit --quiet --date '2026-12-01T10:00:00Z' -m one
    """)
    machine.wait_for_unit("fake-github.service")
    machine.wait_until_succeeds("curl -sf https://api.github.com/repos/sona-linux/Sona/commits/main | grep -q sha")
    # Nix itself gets there, and there only, under both names.
    for owner in ("sona-linux", "chasecichorz"):
        machine.succeed(f"nix flake prefetch --refresh github:{owner}/Sona/main")
        machine.succeed(f"grep -q 'api.github.com/repos/{owner}/Sona/commits/main' /tmp/github.log")


def commit(name, day):
    machine.succeed(f"""
      set -e
      export HOME=/root GIT_CONFIG_NOSYSTEM=1
      cd /srv/Sona
      echo '- {name}.' >> WHATS-NEW.txt
      git add -A
      GIT_COMMITTER_DATE='2026-12-{day:02d}T10:00:00Z' git commit --quiet --date '2026-12-{day:02d}T10:00:00Z' -m {name}
    """)
    return machine.succeed("git -C /srv/Sona rev-parse HEAD").strip()


def branch(name, rev):
    machine.succeed(f"git -C /srv/Sona branch -f {name} {rev}")


def lock_sona():
    import json
    lock = json.loads(machine.succeed("cat /etc/nixos/flake.lock"))
    return lock["nodes"][lock["nodes"]["root"]["inputs"]["sona"]]


def url():
    return machine.succeed("grep -o 'inputs.sona.url = \"[^\"]*\"' /etc/nixos/flake.nix").strip()


def installed(flake_line):
    """/etc/nixos as an older installer made it, with Sona locked at main."""
    machine.succeed(f"""
      set -e
      mkdir -p /etc/nixos
      sed -e 's/@@username@@/sona/' -e 's|inputs.sona.url = .*|{flake_line}|' \
        /etc/sona-test/flake.nix > /etc/nixos/flake.nix
      echo '{{ ... }}: {{ }}' > /etc/nixos/configuration.nix
      echo '{{ ... }}: {{ }}' > /etc/nixos/hardware-configuration.nix
      rm -f /etc/nixos/flake.lock
      nix flake lock --refresh /etc/nixos
    """)


with subtest("Stand-ins for building and switching"):
    machine.succeed("""
      set -e
      sw=$(readlink -f /run/current-system/sw)
      mkdir -p /tmp/fakebin
      cp -a "$sw"/bin/. /tmp/fakebin/
      rm -f /tmp/fakebin/nixos-rebuild
      cat > /tmp/fakebin/nixos-rebuild <<'EOF'
#!/bin/sh
# STAND-IN
echo "nixos-rebuild $*" >> /tmp/ran
# Nix must take the flake.lock as it is: one that does not match flake.nix
# would be fetched anew, and the real nixos-rebuild would build that.
nix eval --no-update-lock-file --raw /etc/nixos#nixosConfigurations.sona.built > /tmp/built || exit 1
exit 0
EOF
      chmod +x /tmp/fakebin/nixos-rebuild
      sed -i "1s|.*|#!$(readlink -f /run/current-system/sw/bin/sh)|" /tmp/fakebin/nixos-rebuild
      mount --bind /tmp/fakebin "$sw/bin"
    """)
    machine.succeed("grep -q STAND-IN /run/current-system/sw/bin/nixos-rebuild")
    machine.succeed("test \"$(cat /etc/sona/flake)\" = /etc/nixos#sona")

m1 = machine.succeed("git -C /srv/Sona rev-parse HEAD").strip()
installed('inputs.sona.url = "github:sona-linux/Sona";')
assert lock_sona()["locked"]["rev"] == m1
m2 = commit("two", 8)
branch("stable", m2)
m3 = commit("three", 10)

with subtest("sona check looks at the weekly version, and changes nothing"):
    before = machine.succeed("sha256sum /etc/nixos/flake.nix /etc/nixos/flake.lock")
    machine.succeed("rm -f /tmp/github.log")
    code, out = machine.execute("sona check 2>&1")
    print(out)
    assert code == 10 and "Updates are available" in out and "Sona" in out, (code, out)
    asked = machine.succeed("cat /tmp/github.log")
    assert "/commits/stable" in asked, asked
    assert machine.succeed("sha256sum /etc/nixos/flake.nix /etc/nixos/flake.lock") == before
    out = machine.succeed("sona track")
    assert "Daily updates" in out, out

with subtest("sona update moves a plain install to weekly, once"):
    out = machine.succeed("sona update 2>&1")
    print(out)
    assert MOVED in out, out
    assert url() == 'inputs.sona.url = "github:sona-linux/Sona/stable"', url()
    node = lock_sona()
    assert node["locked"]["rev"] == m2, node
    assert node["original"].get("ref") == "stable", node
    assert machine.succeed("cat /tmp/built").strip() == m2
    out = machine.succeed("sona update 2>&1")
    assert MOVED not in out, out
    assert "Weekly updates" in machine.succeed("sona track")

with subtest("an older computer (chasecichorz) ahead of stable keeps its newer Sona"):
    branch("stable", m2)
    installed('inputs.sona.url = "github:chasecichorz/Sona";')
    assert lock_sona()["locked"]["rev"] == m3
    assert lock_sona()["locked"]["owner"] == "chasecichorz", lock_sona()
    code, out = machine.execute("sona check 2>&1")
    assert code == 0 and "Everything is up to date" in out, (code, out)
    out = machine.succeed("sona update 2>&1")
    print(out)
    assert MOVED in out and HELD in out, out
    # Moved for the weekly version, so the line is written with the new
    # address; the kept lock still fetches the old one, and Nix takes it.
    assert url() == 'inputs.sona.url = "github:sona-linux/Sona/stable"', url()
    node = lock_sona()
    assert node["locked"]["rev"] == m3 and node["original"].get("ref") == "stable", node
    assert node["original"]["owner"] == "sona-linux", node
    assert machine.succeed("cat /tmp/built").strip() == m3
    # The next weekly release, newer than what it has: it gets that.
    m4 = commit("four", 15)
    branch("stable", m4)
    out = machine.succeed("sona update 2>&1")
    assert HELD not in out, out
    assert lock_sona()["locked"]["rev"] == m4

with subtest("sona track daily goes back to main, and stays"):
    m5 = commit("five", 16)
    out = machine.succeed("sona track daily 2>&1")
    print(out)
    assert url() == 'inputs.sona.url = "github:sona-linux/Sona/main"', url()
    assert lock_sona()["locked"]["rev"] == m5
    m6 = commit("six", 17)
    out = machine.succeed("sona update 2>&1")
    assert MOVED not in out and url().endswith('/main"')
    assert lock_sona()["locked"]["rev"] == m6
    assert machine.succeed("cat /tmp/built").strip() == m6
    out = machine.succeed("sona changes")
    assert "Daily updates" in out or "daily" in out.lower(), out

with subtest("an older computer set up by hand stays on main, at its own address"):
    installed('inputs.sona.url = "github:chasecichorz/Sona";')
    machine.succeed("sed -i 's|modules = \\[ ./configuration.nix \\];|modules = [ ./configuration.nix ./mine.nix ];|' /etc/nixos/flake.nix")
    machine.succeed("echo '{ ... }: { }' > /etc/nixos/mine.nix")
    m7 = commit("seven", 18)
    out = machine.succeed("sona update 2>&1")
    assert MOVED not in out, out
    assert url() == 'inputs.sona.url = "github:chasecichorz/Sona"', url()
    assert lock_sona()["locked"]["rev"] == m7

with subtest("an older computer on weekly stays as it is: the owner alone moves nothing"):
    m8 = commit("eight", 19)
    branch("stable", m8)
    installed('inputs.sona.url = "github:chasecichorz/Sona/stable";')
    assert "Weekly updates" in machine.succeed("sona track")
    out = machine.succeed("sona track weekly 2>&1")
    assert "Nothing to change" in out, out
    m9 = commit("nine", 20)
    branch("stable", m9)
    out = machine.succeed("sona update 2>&1")
    assert MOVED not in out, out
    assert url() == 'inputs.sona.url = "github:chasecichorz/Sona/stable"', url()
    assert lock_sona()["locked"]["rev"] == m9
    assert machine.succeed("cat /tmp/built").strip() == m9
