# checks/app-pins-check.nix: app-pins.nix on a made-up Sona, with every
# kind of entry that a computer's list of app versions may hold. Only the
# Nix language works here: nothing is downloaded and nothing is built.
# flake.nix evaluates it with every system (appPinsChecked); by hand:
#
#     nix-instantiate --eval --strict checks/app-pins-check.nix \
#       --arg lib '(import <nixpkgs> { }).lib'
#
# It gives the checks that fail, in words: an empty list when all is well.
# What it proves:
#   - A version on the list counts only while the list it came from is newer
#     than this computer's Sona, each app by its own time.
#   - Only an app that this Sona knows, from the same repository, and only
#     if everything that tells its download is there: whole or not at all.
#   - Nothing but plain words and fingerprints is taken from the list, no
#     field that Sona's own entry doesn't have, and nothing of the core.
{ lib }:

let
  print = c: "sha256-" + lib.concatStrings (lib.genList (_: c) 43) + "=";
  commit = c: lib.concatStrings (lib.genList (_: c) 40);
  coreTime = 1000;
  locked = repo: {
    type = "github"; owner = "sona-linux"; inherit repo;
    rev = commit "a"; narHash = print "A"; lastModified = 900;
  };
  # This Sona: two apps as inputs, one of the team's programs, four programs
  # with a recipe, one of them the core's.
  sona = pins: import ../app-pins.nix {
    inherit lib coreTime pins;
    lock.nodes = {
      root.inputs = { studio = "studio"; cables = "cables"; local = "local"; };
      studio.locked = locked "studio";
      cables.locked = locked "cables";
      local.locked = { type = "path"; path = "/x"; };
    };
    inputs = lib.genAttrs [ "studio" "cables" "local" ] (name: {
      outPath = "/core/${name}"; rev = commit "a"; lastModified = 900;
    });
    names = [ "studio" "cables" "local" ];
    catalog = {
      game = { name = "Game"; repo = "sona-groop/game"; rev = commit "b"; hash = print "B"; version = "1"; };
      own-recipe = { name = "Own recipe"; version = "1"; };
    };
    programs = {
      rsgames = {
        from = "releases"; repo = "sona-linux/rsgames-releases"; tag = "v{version}"; why = "Because.";
        version = "2.3"; hash = print "C";
      };
      claude-code = {
        version = "2.1.1"; commit = commit "c"; sdkCompat = null; rollbackIndex = 3;
        platforms.linux = { checksum = print "D"; size = 5; };
      };
      open-world = { version = "2.38.0"; rev = commit "d"; codeHash = print "E"; soundsHash = print "F"; };
      antigravity-cli = { version = "1.6.5"; build = "77"; hash = print "H"; };
      fenrir = { part = "core"; version = "1"; rev = commit "e"; hash = print "G"; };
    };
  };

  # A list from after this Sona, with a newer version of everything.
  input = repo: {
    owner = "sona-linux"; inherit repo;
    rev = commit "1"; narHash = print "1"; lastModified = 1900;
  };
  full = {
    version = 1;
    from = { rev = commit "9"; lastModified = 2000; };
    inputs = { studio = input "studio"; cables = input "cables"; };
    catalog.game = { repo = "sona-groop/game"; rev = commit "2"; hash = print "2"; version = "1.1"; };
    programs = {
      rsgames = { rev = "2.4"; set = { version = "2.4"; hash = print "3"; }; };
      claude-code = {
        rev = "2.1.2";
        set = {
          version = "2.1.2"; commit = commit "f"; sdkCompat = null; rollbackIndex = 3;
          platforms.linux = { checksum = print "4"; size = 6; };
        };
      };
      open-world = { rev = commit "3"; set = { version = "2.39.0"; rev = commit "3"; codeHash = print "5"; soundsHash = print "6"; }; };
      fenrir = { rev = commit "4"; set = { version = "2"; rev = commit "4"; hash = print "7"; }; };
    };
  };

  # The apps that a list moves, by kind (no source is fetched for this).
  moved = pins:
    let v = (sona pins).versions; in
    lib.concatMap (kind: lib.attrNames (lib.filterAttrs (_: x: x.pinned) v.${kind})) [ "inputs" "catalog" "programs" ];
  # The full list, with one entry changed or taken away.
  with_ = path: value: lib.recursiveUpdate full (lib.setAttrByPath path value);
  # (Replaced whole, where recursiveUpdate would only add to it.)
  entry = kind: name: value: full // { ${kind} = full.${kind} // { ${name} = value; }; };
  less = kind: name: field: entry kind name (removeAttrs full.${kind}.${name} [ field ]);
  lessSet = name: field: with_ [ ] { } // {
    programs = full.programs // {
      ${name} = full.programs.${name} // { set = removeAttrs full.programs.${name}.set [ field ]; };
    };
  };
  held = kind: name: extra: entry kind name (full.${kind}.${name} // { held = true; } // extra);

  all = [ "cables" "studio" "game" "claude-code" "open-world" "rsgames" ];
  without = name: lib.remove name all;
  same = what: got: want: { inherit what; ok = got == want; };
  # None of these may move the app: the list of what does move.
  refused = name: what: pins: same "${name}: ${what}" (moved pins) (without name);
  rsgames = (sona full).programs.rsgames;

  checks = [
    (same "with no list, each app has this Sona's own version" (moved { }) [ ])
    (same "a list that is no list changes nothing" (moved [ "x" ]) [ ])
    (same "a newer list moves every app it names" (moved full) all)
    (same "but never a program of the core" ((sona full).versions.programs ? fenrir) false)
    (same "a list from before this Sona is passed over whole"
      (moved (with_ [ "from" "lastModified" ] 1000)) [ ])
    (same "and is not written down as the one in use"
      (sona (with_ [ "from" "lastModified" ] 1000)).versions.from null)
    (same "so is one without a time" (moved (full // { from = { }; })) [ ])

    # Each app by its own time.
    (refused "studio" "kept from a list older than this Sona" (held "inputs" "studio" { from = 1000; }))
    (refused "game" "kept from a list older than this Sona" (held "catalog" "game" { from = 999; }))
    (refused "rsgames" "kept from a list older than this Sona" (held "programs" "rsgames" { from = 1000; }))
    (same "kept from a list newer than this Sona, it counts" (moved (held "programs" "rsgames" { from = 1001; })) all)
    (refused "rsgames" "kept, but nobody noted when it was new" (held "programs" "rsgames" { }))
    (refused "game" "kept, but nobody noted when it was new" (held "catalog" "game" { }))
    (same "an input like that counts while it is no older than this Sona's own"
      (moved (held "inputs" "studio" { lastModified = 900; })) all)
    (refused "studio" "kept, no time noted, and older than this Sona's own" (held "inputs" "studio" { lastModified = 899; }))

    # Only what this Sona knows, from the same place.
    (same "an app this Sona does not know is passed over"
      (moved (entry "catalog" "brand-new" full.catalog.game)) all)
    (same "so is one of the team's with a recipe of its own"
      (moved (entry "catalog" "own-recipe" full.catalog.game)) all)
    (same "and an input that is not from GitHub" (moved (entry "inputs" "local" (input "local"))) all)
    (refused "studio" "from another repository" (with_ [ "inputs" "studio" "repo" ] "other"))
    (refused "studio" "from another owner" (with_ [ "inputs" "studio" "owner" ] "somebody"))
    (refused "game" "from another repository" (with_ [ "catalog" "game" "repo" ] "somebody/game"))

    # Whole, or not at all.
    (refused "studio" "without its fingerprint" (less "inputs" "studio" "narHash"))
    (refused "studio" "without its time" (less "inputs" "studio" "lastModified"))
    (refused "game" "without its fingerprint" (less "catalog" "game" "hash"))
    (refused "game" "without its version" (less "catalog" "game" "version"))
    (refused "rsgames" "without its fingerprint" (lessSet "rsgames" "hash"))
    (refused "rsgames" "without its version" (lessSet "rsgames" "version"))
    (refused "open-world" "without one of its two fingerprints" (lessSet "open-world" "soundsHash"))
    (refused "open-world" "without its commit" (lessSet "open-world" "rev"))
    (refused "claude-code" "without its fingerprints" (lessSet "claude-code" "platforms"))
    (refused "rsgames" "a fingerprint that is a number" (with_ [ "programs" "rsgames" "set" "hash" ] 5))
    (refused "claude-code" "fingerprints that are no set" (with_ [ "programs" "claude-code" "set" "platforms" ] "x"))
    (refused "rsgames" "an entry that is a word" (entry "programs" "rsgames" "2.4"))

    # Nothing that could lead a download elsewhere.
    (refused "studio" "a commit that is a branch" (with_ [ "inputs" "studio" "rev" ] "main"))
    (refused "game" "a version with a slash" (with_ [ "catalog" "game" "version" ] "1/../../other"))
    (refused "game" "a commit with a slash" (with_ [ "catalog" "game" "rev" ] "refs/heads/other"))
    (refused "game" "something that is no fingerprint" (with_ [ "catalog" "game" "hash" ] "none"))
    (refused "rsgames" "a version with a slash" (with_ [ "programs" "rsgames" "set" "version" ] "2.4/x"))
    (refused "rsgames" "a version with two dots" (with_ [ "programs" "rsgames" "set" "version" ] "2..4"))
    (refused "rsgames" "a version with a space" (with_ [ "programs" "rsgames" "set" "version" ] "2.4 x"))
    (refused "claude-code" "an address deep inside"
      (with_ [ "programs" "claude-code" "set" "platforms" "linux" "checksum" ] "https://example.invalid"))
    (same "a field that Sona's own entry does not have is left out"
      ((sona (with_ [ "programs" "rsgames" "set" "extra" ] "x")).programs.rsgames ? extra) false)
    (same "where a program comes from is Sona's to say"
      (sona (with_ [ "programs" "rsgames" "set" "repo" ] "somebody")).programs.rsgames.repo
      "sona-linux/rsgames-releases")
    (same "of a program that moves, the version and the fingerprint are the list's"
      { inherit (rsgames) version hash; } { version = "2.4"; hash = print "3"; })

    # What Sona Manager reads (/etc/sona/app-versions.json).
    (same "a moved app is written down with its new version" (sona full).versions.programs.rsgames
      { rev = "2.4"; version = "2.4"; pinned = true; })
    (same "one that did not move with its own" (sona { }).versions.programs.open-world
      { rev = commit "d"; version = "2.38.0"; pinned = false; })
    (same "two builds of one version are told apart" (sona full).versions.programs.antigravity-cli
      { rev = "1.6.5-77"; version = "1.6.5"; pinned = false; })
    (same "and this Sona's own time" (sona full).versions.core.lastModified coreTime)
  ];
in
map (c: c.what) (lib.filter (c: !c.ok) checks)
