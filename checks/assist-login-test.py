# checks/assist-login-test.py: Sona Assist's own login service on a computer
# with SSH switched off (assist-login.nix). The helper logs in as root with
# their key, to an sshd started the way assist/sona-assist starts it.
# Root's password is locked, as on a normal install: without PAM, OpenSSH
# refuses that account; with the PAM service assist-login.nix makes, the key
# login works. Nothing leaves the test machine.

machine.wait_for_unit("multi-user.target")

with subtest("SSH is off, and root's password is locked"):
    # Locked, as after an install where root got no password of its own
    # (the test machine's own root has an empty one).
    machine.succeed("passwd -l root")
    machine.fail("systemctl is-active sshd.service")
    machine.succeed("test ! -e /etc/ssh/sshd_config || ! systemctl is-enabled sshd.service")
    print(machine.succeed("passwd -S root; grep '^root:' /etc/shadow | cut -d: -f2 | cut -c1-3"))
    status = machine.succeed("passwd -S root").split()
    assert status[1].startswith("L"), status
    machine.succeed("getent passwd sshd && getent group sshd")
    machine.succeed("test -e /etc/pam.d/sshd")

machine.succeed(
    "mkdir -m 700 -p /run/at && cd /run/at && "
    "ssh-keygen -q -t ed25519 -N '' -f host && ssh-keygen -q -t ed25519 -N '' -f helper && "
    "cp helper.pub keys && chmod 600 keys"
)


def sshd(port, pam):
    # The options assist/sona-assist gives its sshd (only the port, the
    # files and UsePAM differ).
    opts = {
        "Port": port, "ListenAddress": "127.0.0.1", "HostKey": "/run/at/host",
        "AuthorizedKeysFile": "/run/at/keys", "PidFile": "none",
        "PermitRootLogin": "prohibit-password", "AllowUsers": "root",
        "PasswordAuthentication": "no", "KbdInteractiveAuthentication": "no",
        "UsePAM": "yes" if pam else "no",
        "AllowTcpForwarding": "no", "X11Forwarding": "no",
        "AllowAgentForwarding": "no", "PrintMotd": "no", "LogLevel": "VERBOSE",
        "PerSourcePenalties": "no",
    }
    args = " ".join(f"-o {k}={v}" for k, v in opts.items())
    machine.succeed(f"$(readlink -f $(command -v sshd)) -D -e -f /dev/null {args} "
                    f">/run/at/sshd-{port}.log 2>&1 &")
    machine.wait_for_open_port(port)


def login(port):
    return machine.execute(
        f"ssh -i /run/at/helper -p {port} -o BatchMode=yes -o StrictHostKeyChecking=no "
        f"-o UserKnownHostsFile=/dev/null root@127.0.0.1 echo HELPER-IN")


with subtest("Without PAM (as before December 20, 2026), the helper is refused"):
    sshd(2201, pam=False)
    code, out = login(2201)
    print(machine.succeed("cat /run/at/sshd-2201.log"))
    assert code != 0 and "HELPER-IN" not in out, out
    # Refused for the locked account, not for anything about the files.
    said = machine.succeed("cat /run/at/sshd-2201.log")
    assert "bad ownership" not in said, said
    assert "locked" in said.lower() or "not allowed" in said.lower(), said

with subtest("With Sona's PAM service for sshd, the helper's key gets in"):
    sshd(2202, pam=True)
    code, out = login(2202)
    print(machine.succeed("cat /run/at/sshd-2202.log"))
    assert code == 0 and "HELPER-IN" in out, out
