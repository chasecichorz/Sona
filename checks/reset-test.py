# checks/reset-test.py: "Reset this computer" (sona reset, Sona Manager's
# Reset This Computer), without a virtual machine.
#
#     python3 checks/reset-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only.
# Everything happens in a scratch folder that stands in for /etc/nixos,
# /etc/sona, /var/lib/sona and the home folders: the real files are never
# read or written, nothing is built, and the computer is never restarted
# (the build, nix-env and switch-to-configuration are stand-ins).
#
# What it proves:
#   - Only a plain installed Sona can be reset: the flake.nix the installer
#     writes (also on daily updates, the old testing track, and with Linda straight from its
#     developers) can; one with modules or home settings of its own (like
#     Chase's own desktop), one with more .nix files, another setup name
#     are turned down, and nothing is changed; on Arch the Arch backend
#     decides (its own test is in checks/manager-backends-test.py).
#   - Keep my files: added programs, services, desktops and settings go;
#     removed programs come back; the accounts (sona-users.json), how
#     people log in, the keyboard layout and the hardware fixes stay; the
#     change is in Recent Changes; the reset waits for the restart in
#     reset-pending.json, with the accounts and the new system named.
#   - A failed build leaves every file exactly as it was, and nothing waits.
#   - Remove everything: the account the installer wrote and its
#     automatic login are taken out of configuration.nix and flake.nix,
#     sona-users.json goes, the first-start setup is asked for (and not
#     when the build fails), and a configuration.nix with accounts written
#     by hand is turned down. At the next start the accounts, their home
#     folders and Sona Manager's list of changes go, and the Wi-Fi
#     networks stay or go as chosen.
#   - The first-start setup (sona-first-start): the account name made
#     from a name, the checks on names, what it writes into Sona
#     Manager's files, and that a setup cut short takes its half-made
#     account out again.
#   - At the next start (sona-reset finish): the desktop's settings, Sona's
#     settings and the "once" notes go, Linda's settings are Sona's
#     starting ones again but with the person's voice, speed, sound
#     output, braille and keyboard layout, and their own files, the AI
#     helper histories, the speech settings, the screen reader chosen and
#     the sound output stay. Started with an older system instead, it
#     changes nothing.

import atexit
import importlib.machinery
import importlib.util
import json
import os
import shutil
import sys
import tempfile

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="reset-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
os.environ.update(HOME=os.path.join(scratch, "me"),
                  XDG_CONFIG_HOME=os.path.join(scratch, "me", ".config"))
ETC = os.path.join(scratch, "etc-nixos")
STATE = os.path.join(scratch, "etc-sona")
VAR = os.path.join(scratch, "var-lib-sona")
for d in (ETC, STATE, VAR, os.environ["HOME"]):
    os.makedirs(d)

failures = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failures.append(what)


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


m = load("sona_manager", os.path.join(TOP, "sona-tools", "sona"))
for attr in ("APPS_FILE", "PREVIOUS_FILE", "SERVICES_FILE", "EXTRA_FILE", "DESKTOPS_FILE",
             "SETTINGS_FILE", "USERS_FILE", "HARDWARE_FILE", "PROGRAMS_FILE"):
    setattr(m, attr, os.path.join(ETC, os.path.basename(getattr(m, attr))))
m.PROGRAMS_STATE = os.path.join(STATE, "programs.json")
m.SETTINGS_LIST = os.path.join(STATE, "settings.json")
m.FLAKE_FILE = os.path.join(STATE, "flake")
m.PLAIN_SETUP = ETC + "#sona"
m.HISTORY = os.path.join(VAR, "history.json")
m.RESET_PENDING = os.path.join(VAR, "reset-pending.json")
m.RESET_BUILD_DIR = os.path.join(VAR, "reset-build")
m.SYSTEM_PROFILE = os.path.join(scratch, "profile-system")
m.load_choice.__defaults__ = (m.PROGRAMS_FILE,)
m.load_removed.__defaults__ = (m.PROGRAMS_FILE,)
m.on_arch = lambda: False
m.normal_accounts = lambda: [{"name": "kim", "uid": 1000, "home": "/home/kim"}]
with open(m.FLAKE_FILE, "w") as f:
    f.write(ETC + "#sona")
with open(m.SETTINGS_LIST, "w") as f:
    json.dump([], f)

# The stand-ins for the build and for setting the next start. Each command
# is noted; the build "works" unless told otherwise.
NEW_SYSTEM = os.path.join(scratch, "store", "nixos-system-reset")
os.makedirs(os.path.join(NEW_SYSTEM, "bin"))
ran = []
build = {"works": True}


def fake_run_logged(cmd, log, codes=False, timeout=None, env=None):
    ran.append(cmd)
    ok = True
    if cmd[:2] == ["nixos-rebuild", "build"]:
        ok = build["works"]
        if ok:
            result = os.path.join(os.getcwd(), "result")
            if os.path.lexists(result):
                os.remove(result)
            os.symlink(NEW_SYSTEM, result)
    return (0 if ok else 1) if codes else ok


m.run_logged = fake_run_logged
lines = []

with open(os.path.join(TOP, "installer", "flake.nix")) as f:
    INSTALLER_FLAKE = f.read()
PLAIN = INSTALLER_FLAKE.replace("@@username@@", "kim")


def write(name, text):
    with open(os.path.join(ETC, name), "w") as f:
        f.write(text)


def read(name):
    try:
        with open(os.path.join(ETC, name)) as f:
            return f.read()
    except FileNotFoundError:
        return None


def snapshot():
    return {n: read(n) for n in sorted(os.listdir(ETC))}


CONFIGURATION = """{ config, pkgs, ... }:
{
  imports = [ ./hardware-configuration.nix ];
  networking.hostName = "kims-computer";
  # Define a user account. Don't forget to set a password with 'passwd'.
  users.users."kim" = {
    isNormalUser = true;
    description = "Kim";
    extraGroups = [ "networkmanager" "wheel" "audio" "video" "brlapi" ];
    packages = with pkgs; [
    #  thunderbird
    ];
  };

  # Enable automatic login for the user.
  services.displayManager.autoLogin.enable = true;
  services.displayManager.autoLogin.user = "kim";
  system.stateVersion = "26.11";
}
"""
write("flake.nix", PLAIN)
write("configuration.nix", CONFIGURATION)
write("hardware-configuration.nix", "{ ... }: { }\n")


def setting(name, value):
    return {"loc": name.split("."), "value": value}


def setup_changed():
    """A Sona that was used for a while: a program added, one removed,
    a service and a desktop switched on, settings changed, a person added
    and a hardware fix."""
    write("sona-apps.json", json.dumps(["hello"]))
    write(".sona-apps-previous.json", json.dumps([]))
    write("sona-programs.json", json.dumps({"base": "full", "removed": ["evolution", "talking-maps"],
                                            "added": ["sona-arcade"]}))
    write("sona-services.json", json.dumps({"ssh": True}))
    write("sona-extra-services.json", json.dumps(["services.jellyfin"]))
    write("sona-desktops.json", json.dumps({"desktops": ["sona", "kde"], "start": "kde"}))
    write("sona-settings.json", json.dumps({
        "networking.hostName": setting("networking.hostName", "renamed"),
        "time.timeZone": setting("time.timeZone", "Europe/Paris"),
        "services.displayManager.autoLogin.enable":
            setting("services.displayManager.autoLogin.enable", False),
        "services.xserver.xkb.layout": setting("services.xserver.xkb.layout", "de"),
    }))
    write("sona-users.json", json.dumps({"jo": {"new": True, "description": "Jo", "admin": False}}))
    write("sona-hardware.json", json.dumps({"broadcom": True}))
    write("sona-speech-rate.json", json.dumps({"percent": 50, "linda_rate": 50, "speechd_rate": 0}))


# ---------- who can be reset ----------

check("a plain installed Sona can be reset", m.reset_problem() is None)
# Sona moved from github.com/chasecichorz to github.com/sona-linux on
# December 23, 2026; a computer installed before then has the old address.
check("the installer's flake.nix names sona-linux/Sona",
      '"github:sona-linux/Sona/stable"' in PLAIN)
for home in ("github:sona-linux/Sona", "github:chasecichorz/Sona"):
    for ref, what in (("/stable", "weekly updates"), ("/testing", "the old testing track"),
                      ("/main", "daily updates"), ("", "an older install's bare address (main)")):
        write("flake.nix", PLAIN.replace('"github:sona-linux/Sona/stable"', f'"{home}{ref}"'))
        check(f"also on {what}, at {home}", m.reset_problem() is None)
write("flake.nix", PLAIN.replace('"github:sona-linux/Sona/stable"', '"github:someone/Sona/stable"'))
check("someone else's Sona is turned down", "changed by hand" in (m.reset_problem() or ""))
write("flake.nix", PLAIN.replace('  inputs.sona.url', m.LINDA_DIRECT_LINES + '  inputs.sona.url'))
check("also with Linda straight from its developers", m.reset_problem() is None)
write("flake.nix", PLAIN.replace("modules = [ ./configuration.nix ];",
                                 "homeModules.kim = [ ./kim-home.nix ];\n"
                                 "      modules = [ ./configuration.nix ./kims-desktop.nix ];"))
problem = m.reset_problem()
check("a flake.nix with parts of its own (like Chase's desktop) is turned down",
      bool(problem) and "changed by hand" in problem)
write("flake.nix", PLAIN)
write("kims-desktop.nix", "{ ... }: { }\n")
problem = m.reset_problem()
check("more .nix files of its own are turned down, and named",
      bool(problem) and "kims-desktop.nix" in problem)
os.remove(os.path.join(ETC, "kims-desktop.nix"))
m.PLAIN_SETUP = "/etc/nixos#sona"
check("another setup name is turned down", bool(m.reset_problem()))
m.PLAIN_SETUP = ETC + "#sona"
m.on_arch = lambda: True
nixos_backend = m.backend
m.backend = type("Arch", (), {"reset_problem": lambda self: "Arch's own reason"})()
check("on Arch, the Arch backend says whether it can be reset (checks/manager-backends-test.py)",
      m.reset_problem() == "Arch's own reason")
m.backend = nixos_backend
m.on_arch = lambda: False
write("flake.nix", PLAIN.replace("modules = [ ./configuration.nix ];",
                                 "modules = [ ./configuration.nix ./kims-desktop.nix ];"))
setup_changed()
before = snapshot()
try:
    m.do_reset("keep-files", lines.append, restart=False)
    refused = False
except RuntimeError:
    refused = True
check("do_reset itself turns down a computer that isn't plain, and changes nothing",
      refused and snapshot() == before and not ran)
write("flake.nix", PLAIN)

# ---------- Keep my files ----------

setup_changed()
m.remember()
result = m.do_reset("keep-files", lines.append, restart=False)
after = snapshot()
check("the added program, services and desktops are gone",
      all(after.get(n) is None for n in ("sona-apps.json", ".sona-apps-previous.json",
                                         "sona-services.json", "sona-extra-services.json",
                                         "sona-desktops.json")))
check("the programs are as the installer chose them (removed ones come back)",
      json.loads(after["sona-programs.json"]) == {"base": "full", "removed": ["evolution"],
                                                  "added": []})
settings = json.loads(after["sona-settings.json"])
check("how people log in and the keyboard layout stay; other settings go",
      sorted(settings) == ["services.displayManager.autoLogin.enable",
                           "services.xserver.xkb.layout"])
check("the accounts, the hardware fixes, the speech speed and the installer's files stay",
      after["sona-users.json"] == before["sona-users.json"]
      and after["sona-hardware.json"] == before["sona-hardware.json"]
      and after["sona-speech-rate.json"] == before["sona-speech-rate.json"]
      and after["configuration.nix"] == CONFIGURATION and after["flake.nix"] == PLAIN)
check("the new system is built, then set as the next start (not switched to now)",
      [c[:2] for c in ran] == [["nixos-rebuild", "build"], ["nix-env", "-p"],
                               [os.path.join(NEW_SYSTEM, "bin", "switch-to-configuration"), "boot"]])
with open(m.RESET_PENDING) as f:
    pending = json.load(f)
check("the rest waits for the restart, with the accounts and the new system named",
      pending["mode"] == "keep-files" and pending["system"] == NEW_SYSTEM
      and pending["users"] == [{"name": "kim", "uid": 1000, "home": "/home/kim"}]
      and oct(os.stat(m.RESET_PENDING).st_mode & 0o777) == "0o600")
history = m.recent_changes()
check("the reset is in Recent Changes, so it can be undone",
      bool(history) and "Reset this computer" in history[0]["text"]
      and json.loads(history[0]["before"][m.APPS_FILE]) == ["hello"])
check("it says to restart", "Restart the computer" in result)
check("a second reset waits until the first is finished",
      "already waiting" in (m.reset_problem() or ""))
os.remove(m.RESET_PENDING)

# ---------- a failed build ----------

setup_changed()
before = snapshot()
ran.clear()
build["works"] = False
try:
    m.do_reset("keep-files", lines.append, restart=False)
    failed = False
except RuntimeError as e:
    failed = "nothing was changed" in str(e)
check("a failed build says nothing was changed", failed)
check("and every file is exactly as it was", snapshot() == before)
check("and nothing waits for the restart", not os.path.exists(m.RESET_PENDING))
build["works"] = True

# ---------- at the next start: sona-reset finish ----------

ROOT = os.path.join(scratch, "root")
os.environ["SONA_RESET_ROOT"] = ROOT
os.environ["SONA_RESET_AS_USER"] = "here"
r = load("sona_reset", os.path.join(TOP, "sona-tools", "sona-reset"))
LINDA_INI = os.path.join(TOP, "linda", "nvda.ini")
HOME = os.path.join(ROOT, "home", "kim")


def put(path, text):
    full = os.path.join(HOME, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", newline="") as f:
        f.write(text)


def there(path):
    return os.path.lexists(os.path.join(HOME, path))


def get(path):
    with open(os.path.join(HOME, path), newline="") as f:
        return f.read()


OLD_LINDA = ("schemaVersion = 25\r\n[general]\r\n\tlanguage = de\r\n"
             "[speech]\r\n\tsynth = espeak\r\n\t[[espeak]]\r\n\t\tvoice = en-us\r\n"
             "\t\trate = 55\r\n[keyboard]\r\n\tkeyboardLayout = desktop\r\n"
             "[audio]\r\n\toutputDevice = Headset\r\n[remote]\r\n\tenabled = False\r\n")


def make_home():
    shutil.rmtree(HOME, ignore_errors=True)
    put("Documents/letter.txt", "Dear Sam")
    put("Music/song.ogg", "la la")
    put(".config/dconf/user", "binary settings")
    put(".config/sona/manager.json", "{}")
    put(".config/sona/menu.json", "{}")
    put(".config/sona/speechd.json", '{"DefaultRate": "40"}')
    put(".config/sona/reader", "orca")
    put(".config/sona/sound.json", "{}")
    put(".config/sona/claude-history.json", "[]")
    put(".config/sona/cloud/drive.json", "{}")
    put(".local/state/sona/welcomed", "")
    put(".config/linda/nvda.ini", OLD_LINDA)
    put(".config/linda/gestures.ini", "[globalCommands]\r\n")
    put(".config/linda/profiles/game.ini", "")
    put(".config/linda/addons/mine/manifest.ini", "")
    put(".config/speech-dispatcher/speechd.conf", "DefaultRate 40\n")


def make_pending(system):
    os.makedirs(os.path.join(ROOT, "var", "lib", "sona"), exist_ok=True)
    with open(os.path.join(ROOT, "var", "lib", "sona", "reset-pending.json"), "w") as f:
        json.dump({"mode": "keep-files", "system": system,
                   "users": [{"name": "kim", "uid": 1000, "home": "/home/kim"}]}, f)


os.makedirs(os.path.join(ROOT, "run"), exist_ok=True)
os.makedirs(os.path.join(ROOT, "nix", "store", "new-system"), exist_ok=True)
os.makedirs(os.path.join(ROOT, "nix", "store", "old-system"), exist_ok=True)
os.symlink(os.path.join(ROOT, "nix", "store", "old-system"), os.path.join(ROOT, "run", "booted-system"))

make_home()
make_pending("/nix/store/new-system")
r.finish(LINDA_INI)
check("started with an older system: nothing is changed, and nothing waits any more",
      there(".config/dconf/user") and get(".config/linda/nvda.ini") == OLD_LINDA
      and not os.path.exists(os.path.join(ROOT, "var", "lib", "sona", "reset-pending.json")))

os.remove(os.path.join(ROOT, "run", "booted-system"))
os.symlink(os.path.join(ROOT, "nix", "store", "new-system"), os.path.join(ROOT, "run", "booted-system"))
make_pending("/nix/store/new-system")
r.finish(LINDA_INI)
check("the files stay", get("Documents/letter.txt") == "Dear Sam" and get("Music/song.ogg") == "la la")
check("the desktop's settings go (Home Manager puts Sona's in)", not there(".config/dconf/user"))
check("Sona's settings go", not there(".config/sona/manager.json") and not there(".config/sona/menu.json"))
check("the speech settings, the screen reader chosen, the sound output, cloud folders and "
      "the AI helper history stay",
      all(there(".config/sona/" + n) for n in ("speechd.json", "reader", "sound.json",
                                               "claude-history.json", "cloud/drive.json"))
      and there(".config/speech-dispatcher/speechd.conf"))
check("the notes of what Sona did once go", not there(".local/state/sona/welcomed"))
linda = get(".config/linda/nvda.ini")
check("Linda keeps its voice, speed, keyboard layout and sound output",
      "\t\trate = 55\r\n" in linda and "synth = espeak" in linda
      and "keyboardLayout = desktop" in linda and "outputDevice = Headset" in linda)
check("Linda's other settings are Sona's starting ones again",
      "language = de" not in linda and "host = sonalinux.com" in linda
      and "showWelcomeDialogAtStartup = False" in linda and "openevv" not in linda.split("[speech]")[0])
check("Linda's file keeps its line ends and only its owner can read it",
      "\r\n" in linda and "\n" not in linda.replace("\r\n", "")
      and oct(os.stat(os.path.join(HOME, ".config/linda/nvda.ini")).st_mode & 0o777) == "0o600")
check("Linda's own key changes and profiles go; its add-ons stay",
      not there(".config/linda/gestures.ini") and not there(".config/linda/profiles")
      and there(".config/linda/addons/mine/manifest.ini"))
check("nothing waits any more", not os.path.exists(os.path.join(ROOT, "var", "lib", "sona",
                                                                "reset-pending.json")))
make_pending("/nix/store/new-system")
r.finish(LINDA_INI)
check("done twice (the power went halfway the first time), it is the same",
      get(".config/linda/nvda.ini") == linda and get("Documents/letter.txt") == "Dear Sam")

# ---------- Remove everything ----------

m.FIRST_START_FLAG = os.path.join(VAR, "first-start")
setup_changed()
ran.clear()
m.do_reset("everything", lines.append, restart=False, keep_wifi=False)
after = snapshot()
config = after["configuration.nix"]
code = "\n".join(line.split("#", 1)[0] for line in config.splitlines())
check("Remove everything takes the installer's account and its automatic login out",
      "users.users" not in code and "autoLogin" not in code and '"kim"' not in code
      and "networking.hostName" in config and "system.stateVersion" in config)
check("and out of flake.nix", 'users = [ ];' in after["flake.nix"])
check("and the accounts made in Sona Manager, and all the settings",
      after.get("sona-users.json") is None and after.get("sona-settings.json") is None)
check("the hardware fixes and the speech speed stay",
      after["sona-hardware.json"] == before["sona-hardware.json"]
      and after["sona-speech-rate.json"] == before["sona-speech-rate.json"])
with open(m.RESET_PENDING) as f:
    pending = json.load(f)
check("the first-start setup is asked for, and the Wi-Fi choice noted",
      os.path.exists(m.FIRST_START_FLAG) and pending["mode"] == "everything"
      and pending["keepWifi"] is False)
os.remove(m.RESET_PENDING)
os.remove(m.FIRST_START_FLAG)

write("configuration.nix", CONFIGURATION)
write("flake.nix", PLAIN)
setup_changed()
before = snapshot()
build["works"] = False
try:
    m.do_reset("everything", lines.append, restart=False)
except RuntimeError:
    pass
check("a failed build for Remove everything changes nothing, and asks for no setup",
      snapshot() == before and not os.path.exists(m.FIRST_START_FLAG)
      and not os.path.exists(m.RESET_PENDING))
build["works"] = True

write("configuration.nix", CONFIGURATION.replace("  system.stateVersion",
                                                 "  users.users.sam.isNormalUser = true;\n  system.stateVersion"))
before = snapshot()
try:
    m.do_reset("everything", lines.append, restart=False)
    refused = None
except RuntimeError as e:
    refused = str(e)
check("accounts written by hand in configuration.nix are turned down, and nothing is changed",
      bool(refused) and "by hand" in refused and snapshot() == before)
write("configuration.nix", CONFIGURATION)

# At the next start.
ACCOUNTS = os.path.join(ROOT, "etc")
os.makedirs(ACCOUNTS, exist_ok=True)
WIFI_DIR = os.path.join(ROOT, "etc", "NetworkManager", "system-connections")


def everything_pending(keep_wifi):
    shutil.rmtree(WIFI_DIR, ignore_errors=True)
    os.makedirs(WIFI_DIR)
    with open(os.path.join(WIFI_DIR, "Home.nmconnection"), "w") as f:
        f.write("[connection]\nid=Home\ntype=wifi\n")
    with open(os.path.join(WIFI_DIR, "Wired.nmconnection"), "w") as f:
        f.write("[connection]\nid=Wired\ntype=ethernet\n")
    with open(os.path.join(ROOT, "etc", "passwd"), "w") as f:
        f.write("root:x:0:0::/root:/bin/sh\nhandmade:x:1001:100::/home/handmade:/bin/sh\n"
                "nixbld1:x:30001:30000::/var/empty:/bin/false\n")
    make_home()
    os.makedirs(os.path.join(ROOT, "home", "handmade"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "var", "lib", "systemd", "linger"), exist_ok=True)
    open(os.path.join(ROOT, "var", "lib", "systemd", "linger", "kim"), "w").close()
    with open(os.path.join(ROOT, "var", "lib", "sona", "history.json"), "w") as f:
        f.write("[]")
    with open(os.path.join(ROOT, "var", "lib", "sona", "reset-pending.json"), "w") as f:
        json.dump({"mode": "everything", "system": "/nix/store/new-system", "keepWifi": keep_wifi,
                   "users": [{"name": "kim", "uid": 1000, "home": "/home/kim"}]}, f)


everything_pending(True)
r.finish(LINDA_INI)
check("the accounts' home folders go, also one made by hand, and what was kept for them",
      not os.path.exists(HOME) and not os.path.exists(os.path.join(ROOT, "home", "handmade"))
      and not os.path.exists(os.path.join(ROOT, "var", "lib", "systemd", "linger", "kim")))
check("Sona Manager's list of changes goes",
      not os.path.exists(os.path.join(ROOT, "var", "lib", "sona", "history.json")))
check("Keep Wi-Fi networks on: the Wi-Fi network stays",
      os.path.exists(os.path.join(WIFI_DIR, "Home.nmconnection")))
check("the first-start setup comes next",
      os.path.exists(os.path.join(ROOT, "var", "lib", "sona", "first-start")))
everything_pending(False)
r.finish(LINDA_INI)
check("Keep Wi-Fi networks off: the Wi-Fi network goes, a wired one stays",
      not os.path.exists(os.path.join(WIFI_DIR, "Home.nmconnection"))
      and os.path.exists(os.path.join(WIFI_DIR, "Wired.nmconnection")))
r.remove_home("/etc")
check("a home folder outside /home is never removed", os.path.isdir(os.path.join(ROOT, "etc")))

# ---------- the first-start setup ----------

os.environ["SONA_FIRST_START_ROOT"] = ROOT
os.environ["SONA_FIRST_START_SYSTEM"] = "nixos"
fs = load("sona_first_start", os.path.join(TOP, "sona-tools", "sona-first-start"))
check("account names come from the person's name",
      fs.suggest_account("Zoë O'Neil") == "zoe" and fs.suggest_account("Sam Jones") == "sam"
      and fs.suggest_account("42") == "user")
check("bad account names, taken ones and bad computer names are said",
      fs.account_problem("Kim", taken=False) and fs.account_problem("kim", taken=True)
      and fs.account_problem("kim", taken=False) is None
      and fs.hostname_problem("-pc") and fs.hostname_problem("kims-pc") is None
      and fs.name_problem("a:b") and fs.name_problem("Kim Lee") is None)
os.symlink(os.path.join(TOP, "installer", "sona-start-installer.py"),
           os.path.join(scratch, "sona_start_installer.py"))
fs.SHARE = scratch
installer = fs.load_installer()
check("the install disc's speed chooser is used as it is",
      installer.SPEECH_RATES[0] == 10 and installer.speech_rate_values(30) == (10, 7)
      and installer.LATER == "")
os.makedirs(os.path.join(ROOT, "etc", "nixos"), exist_ok=True)
for name in ("sona-users.json", "sona-settings.json"):
    path = os.path.join(ROOT, "etc", "nixos", name)
    if os.path.exists(path):
        os.remove(path)
answers = {"name": "Kim Lee", "account": "kim", "autologin": False, "hostname": "kims-pc",
           "rate": {"percent": 30, "linda_rate": 10, "speechd_rate": 7}}
fs.write_setup(answers)
with open(os.path.join(ROOT, "etc", "nixos", "sona-users.json")) as f:
    users = json.load(f)
with open(os.path.join(ROOT, "etc", "nixos", "sona-settings.json")) as f:
    settings = json.load(f)
with open(os.path.join(ROOT, "etc", "nixos", "sona-speech-rate.json")) as f:
    rate = json.load(f)
check("the account is written as Sona Manager writes an added administrator",
      users == {"kim": {"new": True, "description": "Kim Lee", "admin": True}})
check("automatic login off, the person still named, and the computer's name",
      settings["services.displayManager.autoLogin.enable"]["value"] is False
      and settings["services.displayManager.autoLogin.user"]["value"] == "kim"
      and settings["services.displayManager.autoLogin.user"]["loc"] ==
      ["services", "displayManager", "autoLogin", "user"]
      and settings["networking.hostName"]["value"] == "kims-pc")
check("the speech speed, as the install disc writes it", rate["percent"] == 30)
removed = []
fs.remove_account = removed.append
with open(os.path.join(ROOT, "var", "lib", "sona", "first-start.json"), "w") as f:
    json.dump({"account": "kim"}, f)
check("a setup cut short while making the account starts again", fs.resume() is False)
check("and takes the half-made account out",
      removed == ["kim"] and not os.path.exists(os.path.join(ROOT, "etc", "nixos", "sona-users.json"))
      and not os.path.exists(os.path.join(ROOT, "etc", "nixos", "sona-settings.json"))
      and not os.path.exists(os.path.join(ROOT, "var", "lib", "sona", "first-start.json")))
with open(os.path.join(ROOT, "var", "lib", "sona", "first-start.json"), "w") as f:
    json.dump({"account": "kim", "system": os.path.join(ROOT, "nix", "store", "new-system")}, f)
check("cut short after its system was set and started: only the end is left",
      fs.resume() is True)

# A build that fails: the setup says why and tries again with the same
# account, which is not made a second time (found on December 22, 2026,
# in a real reset in a virtual machine: the second try stopped at "there
# is already an account called kim").
made, builds, spoken = [], [], []
fs.make_account = lambda a, pw: made.append(a["account"])
fs.write_setup = lambda a: None
fs.remove_account = lambda name: None
results = [(None, "syntax error."), ("/nix/store/kims-system", "")]
fs.build_system = lambda say: builds.append(1) or results[len(builds) - 1]


class FakeScreen:
    def show(self, *a):
        pass

    def key(self, timeout=None):
        return fs.ENTER


class FakeVoice:
    def say(self, text, interrupt=True):
        spoken.append(text)


class FakeSetup:
    answers = {"account": "kim", "name": "Kim Lee"}
    password = "pw"


check("a failed build is tried again, and the setup goes on",
      fs.make(FakeSetup(), FakeVoice(), FakeScreen()) is True and len(builds) == 2)
check("the account is made once only", made == ["kim"])
check("what went wrong is said, and how to go on",
      any("syntax error" in t and "Press Enter to try again" in t for t in spoken))
with open(os.path.join(ROOT, "var", "lib", "sona", "first-start.json")) as f:
    check("the system made is noted, for a restart cut short",
          json.load(f).get("system") == "/nix/store/kims-system")

# ---------- the first-start setup on Sona on Arch ----------
# No system is built: the account gets its login from sona-setup (as the Arch installer's
# last step), the computer its name, and the speed goes into the new account's own Linda and
# Speech Dispatcher settings, written as that account.

os.environ["SONA_FIRST_START_SYSTEM"] = "arch"
arch_home = os.path.join(scratch, "arch-home")
os.makedirs(arch_home)
LINDA_START = "[speech]\n\tsynth = openevv\n\t[[openevv]]\n\t\trate = 19\n\t\trateBoost = True\n[general]\n"
with open(os.path.join(scratch, "linda-start.ini"), "w") as f:
    f.write(LINDA_START)
os.environ["SONA_FIRST_START_LINDA_INI"] = os.path.join(scratch, "linda-start.ini")
os.makedirs(os.path.join(ROOT, "etc", "speech-dispatcher"), exist_ok=True)
with open(os.path.join(ROOT, "etc", "speech-dispatcher", "speechd.conf"), "w") as f:
    f.write("DefaultModule openevv\nDefaultRate 0\n")
fsa = load("sona_first_start_arch", os.path.join(TOP, "sona-tools", "sona-first-start"))
fsa.SHARE = scratch
fsa.LINDA_INI = os.path.join(scratch, "linda-start.ini")
ran_arch = []
login_works = {"ok": True}


def arch_run(cmd, **kw):
    ran_arch.append(cmd)
    import subprocess
    if cmd[:1] == ["runuser"]:
        # As the account: here the scratch home folder stands in for its own.
        return subprocess.run(cmd[cmd.index("--") + 1:], env=dict(os.environ, HOME=arch_home), **kw)
    if cmd[0] == fsa.SONA_SETUP:
        return subprocess.CompletedProcess(cmd, 0 if login_works["ok"] else 1,
                                           "Done: LightDM is the login screen.\n" if login_works["ok"]
                                           else "sona-setup: there is no user called kim\n", "")
    return subprocess.CompletedProcess(cmd, 1, "", "no hostnamectl here")


fsa.run = arch_run
check("on Arch nothing is built, and a setup that got that far is finished",
      fsa.build_system(lambda *a, **k: None) == ("arch", "") and fsa.booted_system() == "arch")
fsa.write_setup({"name": "Kim Lee", "account": "kim", "autologin": True, "hostname": "kims-pc",
                 "rate": {"percent": 30, "linda_rate": 10, "speechd_rate": 7}})
check("the login is set up as the Arch installer's last step does, logging kim in",
      [fsa.SONA_SETUP, "--replace-login", "kim"] in ran_arch)
with open(os.path.join(ROOT, "etc", "hostname")) as f:
    check("the computer's name is written when hostnamectl can't", f.read() == "kims-pc\n")
with open(os.path.join(arch_home, ".config", "linda", "nvda.ini"), newline="") as f:
    linda_text = f.read()
check("Linda starts with Sona's settings at the speed chosen",
      f"\t\trate = {installer.reader_rates(7)['openevv'][0]}\r\n\t\trateBoost = False\r\n" in linda_text
      and "= 19" not in linda_text and "= True" not in linda_text and "synth = openevv" in linda_text
      and oct(os.stat(os.path.join(arch_home, ".config", "linda", "nvda.ini")).st_mode & 0o777) == "0o600")
with open(os.path.join(arch_home, ".config", "speech-dispatcher", "speechd.conf")) as f:
    sd_text = f.read()
with open(os.path.join(arch_home, ".config", "sona", "speechd.json")) as f:
    check("Speech Dispatcher too, as Sona Manager's Speech category writes it",
          "DefaultRate 7\n" in sd_text and "DefaultRate 0" not in sd_text
          and json.load(f) == {"DefaultRate": "7"})
with open(os.path.join(arch_home, ".config", "linda", "nvda.ini"), "w") as f:
    f.write("mine")
ran_arch.clear()
fsa.write_setup({"name": "Kim Lee", "account": "kim", "autologin": False, "hostname": "kims-pc",
                 "rate": {"percent": 50, "linda_rate": 50, "speechd_rate": 0}})
with open(os.path.join(arch_home, ".config", "linda", "nvda.ini")) as f:
    check("a settings file already there is never written over", f.read() == "mine")
check("with automatic login off, the talking login screen asks",
      [fsa.SONA_SETUP, "--replace-login", "--no-autologin", "kim"] in ran_arch)
login_works["ok"] = False
try:
    fsa.write_setup({"name": "Kim Lee", "account": "kim", "autologin": True, "hostname": "kims-pc"})
    refused = ""
except RuntimeError as e:
    refused = str(e)
check("a login that can't be set up is said, so the setup asks again",
      "there is no user called kim" in refused)

# The second half alone (apply_answers, sona-first-start apply): what a graphical front end
# calls with the answers it collected.
login_works["ok"] = True
made_arch = []
fsa.make_account = lambda a, pw: made_arch.append((a["account"], pw))
fsa.remove_account = lambda name: made_arch.append(("removed", name))
good = {"name": "Kim Lee", "account": "kim", "autologin": True, "hostname": "kims-pc",
        "rate": {"percent": 30, "linda_rate": 10, "speechd_rate": 7}}
check("bad answers are said, and nothing is made",
      fsa.apply_answers(dict(good, account="Kim"), "pw")[0] is None
      and fsa.apply_answers(good, "")[1] == "The password can't be empty."
      and fsa.apply_answers(dict(good, autologin="yes"), "pw")[0] is None and made_arch == [])
check("good answers make the account and its setup",
      fsa.apply_answers(good, "pw") == ("arch", "") and made_arch == [("kim", "pw")])
with open(os.path.join(ROOT, "var", "lib", "sona", "first-start.json")) as f:
    check("and the setup is noted as done, for a restart cut short", json.load(f).get("system") == "arch")
login_works["ok"] = False
made_arch.clear()
result = fsa.apply_answers(good, "pw")
check("a login that can't be set up takes the account out again, and says why",
      result[0] is None and "there is no user called kim" in result[1]
      and ("removed", "kim") in made_arch)

print()
if failures:
    print(f"{len(failures)} FAILED:")
    for f in failures:
        print("  " + f)
    sys.exit(1)
print("Reset this computer: all checks passed.")
