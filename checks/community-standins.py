#!/usr/bin/env python3
"""checks/community-standins.py: stand-ins for nix and gh, for the tests of
Sona Community (checks/community-test.py, checks/community-window-test.py).
Nothing here builds, installs or reaches the internet.

    community-standins.py nix ARGS...
    community-standins.py gh ARGS...

The tests put two small programs called nix and gh on PATH that run this
file. Each call is written to $STANDIN_DIR/calls (one JSON list a line).
What the stand-ins answer comes from files in $STANDIN_DIR:

    profile.json       what is "installed" (nix profile)
    fail-list          nix profile list fails
    repos/OWNER__REPO  a folder standing in for a GitHub repository
    fail-add           nix profile add fails
    fail-add-REF-PART  nix profile add fails when the address has REF-PART
    fail-build         nix build fails
    fail-build-REF-PART  nix build fails for a program of the catalog when
                       its address has REF-PART
    gh-signed-in       gh is signed in
    gh-approve         gh auth login --web finishes (the code was typed)

nix build keeps the program file it was asked to build in built.json, and
gh keeps the file of the pull request in pr-file.json and its pull request
in pr.json.
"""

import base64
import json
import os
import sys
import time

DIR = os.environ["STANDIN_DIR"]
FAKE = "sha256-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
GOT = "sha256-BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB="


def path(name):
    return os.path.join(DIR, name)


def load(name, default):
    try:
        with open(path(name)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(name, data):
    with open(path(name), "w") as f:
        json.dump(data, f, indent=2)


def fail(text, code=1):
    sys.stderr.write(text + "\n")
    sys.exit(code)


def nix(args):
    if args[:2] == ["profile", "list"]:
        if os.path.exists(path("fail-list")):
            fail("error: could not open the database: database is locked")
        print(json.dumps({"version": 3, "elements": load("profile.json", {})}))
        return
    if args[:2] == ["profile", "add"]:
        ref = args[2]
        if os.path.exists(path("fail-add")) or any(
                n.startswith("fail-add-") and n[len("fail-add-"):] in ref
                for n in os.listdir(DIR)):
            fail("error: builder for '/nix/store/x-thing.drv' failed with exit code 1")
        name = ref.rsplit("#", 1)[-1]
        have = load("profile.json", {})
        if name in have:
            fail(f"error: an existing package already provides '{name}'")
        have[name] = {"originalUrl": ref, "attrPath": f"packages.x86_64-linux.{name}"}
        save("profile.json", have)
        return
    if args[:2] == ["profile", "remove"]:
        have = load("profile.json", {})
        if args[2] not in have:
            fail(f"warning: '{args[2]}' does not match any packages")
        del have[args[2]]
        save("profile.json", have)
        return
    if args[:3] == ["flake", "prefetch", "--json"]:
        where = args[3]
        if not where.startswith("github:"):
            fail("error: the stand-in only knows github: addresses")
        parts = where.removeprefix("github:").split("/")
        folder = path(os.path.join("repos", f"{parts[0]}__{parts[1]}"))
        if not os.path.isdir(folder):
            fail(f"error: unable to download 'https://github.com/{parts[0]}/{parts[1]}': "
                 "HTTP error 404")
        rev = ("b" if len(parts) > 2 else "a") * 40
        print(json.dumps({"hash": "sha256-" + "C" * 43 + "=", "locked": {"rev": rev},
                          "storePath": folder}))
        return
    if args[:2] == ["eval", "--json"]:
        print(json.dumps(["default"]))
        return
    if args[:1] == ["build"]:
        where = args[-1]
        folder, name = where.removeprefix("path:").rsplit("#", 1)
        if where.startswith("github:"):     # a program of the catalog, for an update
            if any(n.startswith("fail-build-") and n[len("fail-build-"):] in where
                   for n in os.listdir(DIR)):
                fail("error: unable to download 'https://github.com/pat/hello-talk/archive/x.tar.gz': "
                     "Could not resolve hostname (6) Could not resolve host: github.com")
            print(f"/nix/store/{'d' * 32}-{name}")
            return
        try:
            with open(os.path.join(folder, "programs", name + ".json")) as f:
                entry = json.load(f)
        except (OSError, ValueError):
            fail(f"error: flake 'path:{folder}' does not provide '{name}'")
        for f in ("flake.nix", "flake.lock", "build.nix", "takedowns.json"):
            if not os.path.exists(os.path.join(folder, f)):
                fail(f"error: {f} is missing")
        save("built.json", entry)
        if os.path.exists(path("fail-build")):
            fail("error: builder for '/nix/store/x-prog.drv' failed with exit code 2\n"
                 "last 2 log lines:\n> make: *** No rule to make target 'install'.")
        recipe = entry.get("recipe", {})
        if FAKE in (recipe.get("cargoHash"), recipe.get("vendorHash")):
            fail(f"error: hash mismatch in fixed-output derivation:\n"
                 f"         specified: {FAKE}\n            got:    {GOT}")
        print(f"/nix/store/{'d' * 32}-{name}")
        return
    fail("error: the stand-in nix doesn't know " + " ".join(args), 2)


def gh(args):
    signed = os.path.exists(path("gh-signed-in"))
    if args[:2] == ["auth", "status"]:
        sys.exit(0 if signed else 1)
    if args[:3] == ["auth", "login", "--web"]:
        print("! First copy your one-time code: ABCD-1234", flush=True)
        print("Open this URL to continue in your web browser: "
              "https://github.com/login/device", flush=True)
        end = time.monotonic() + 20
        while time.monotonic() < end:
            if os.path.exists(path("gh-approve")):
                open(path("gh-signed-in"), "w").close()
                print("Authentication complete.", flush=True)
                return
            time.sleep(0.2)
        fail("error: timed out")
    if not signed:
        fail("To get started with GitHub CLI, please run:  gh auth login", 4)
    if args[:2] == ["api", "user"]:
        print("tester")
        return
    if args[:2] == ["repo", "fork"]:
        # Like gh 2.108: --remote together with a repository name is refused,
        # with the error first and the whole help after it.
        named = [a for a in args[2:] if not a.startswith("-")]
        help_text = ("\nUsage:  gh repo fork [<repository>] [-- <gitflags>...] [flags]\n\nFlags:\n"
                     + "".join(f"      --flag-{i} string   Some option number {i}\n" for i in range(12))
                     + "      --fork-name string  Rename the forked repository\n")
        if named and any(a.startswith("--remote") for a in args):
            fail("the `--remote` flag is unsupported when a repository argument is provided" + help_text)
        if os.path.exists(path("gh-fork-fail")):
            fail("failed to fork: HTTP 403: Resource not accessible by integration" + help_text)
        return
    if args[0] == "api":
        rest = [a for a in args[1:]]
        method = "GET"
        if rest[:1] == ["-X"]:
            method, rest = rest[1], rest[2:]
        where = rest[0]
        fields = dict(a.split("=", 1) for a in rest[1:] if "=" in a and not a.startswith("-"))
        if where.endswith("/merge-upstream"):
            return
        if where.endswith("/git/ref/heads/main"):
            print("c" * 40)
            return
        if "/git/commits/" in where:
            return
        if where.endswith("/git/refs") and method == "POST":
            save("branch.json", fields)
            return
        if "/contents/" in where and method == "GET":
            fail("gh: Not Found (HTTP 404)")
        if "/contents/" in where and method == "PUT":
            save("pr-file.json", json.loads(base64.b64decode(fields["content"])))
            save("pr-put.json", {"where": where, **{k: v for k, v in fields.items()
                                                     if k != "content"}})
            return
        fail("gh: the stand-in doesn't know api " + where)
    if args[:2] == ["pr", "create"]:
        opts = {args[i]: args[i + 1] for i in range(2, len(args) - 1, 2)}
        save("pr.json", opts)
        print("https://github.com/sona-linux/sona-community/pull/7")
        return
    fail("gh: the stand-in doesn't know " + " ".join(args), 2)


def main():
    who, args = sys.argv[1], sys.argv[2:]
    with open(path("calls"), "a") as f:
        f.write(json.dumps([who] + args) + "\n")
    (nix if who == "nix" else gh)(args)


if __name__ == "__main__":
    main()
