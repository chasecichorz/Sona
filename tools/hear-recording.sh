#!/usr/bin/env bash
# tools/hear-recording.sh: what a recording from a hidden test machine says,
# turned into text with whisper (LESSONS.md, section 5).
#
#     tools/hear-recording.sh RECORDING.wav [PHRASE ...]
#
# RECORDING.wav is what a test recorded from the machine's sound card
# (QEMU's wavcapture), for example 1-graphical-setup.wav in the result of
#     nix build .#sona-first-start-graphical-test
# The text is printed. Each PHRASE must be heard (only letters and numbers
# are compared, in any case): the script says which were, and exits 1 when
# one was not. Nothing is played aloud.
#
# The whisper model is SONA_WHISPER_MODEL, or the one Sona's dictation keeps
# (~/.local/share/sona-dictate/ggml-small.en-q5_1.bin).
set -euo pipefail
if [ $# -lt 1 ]; then
  sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
  exit 2
fi
wav=$1
shift
model=${SONA_WHISPER_MODEL:-$HOME/.local/share/sona-dictate/ggml-small.en-q5_1.bin}
if [ ! -r "$model" ]; then
  echo "No whisper model at $model (set SONA_WHISPER_MODEL)."
  exit 2
fi
tmp=$(mktemp -d /tmp/hear.XXXXXX)
trap 'rm -rf "$tmp"' EXIT
here=$(cd "$(dirname "$0")/.." && pwd)
# A minute at a time: across a long silence whisper hears nothing after it.
# shellcheck disable=SC2016
nix shell --inputs-from "$here" nixpkgs#sox nixpkgs#whisper-cpp -c sh -c '
  sox "$1" -r 16000 -c 1 -b 16 "$2/all.wav"
  sox "$2/all.wav" "$2/part.wav" trim 0 60 : newfile : restart
  for f in "$2"/part*.wav; do
    whisper-cli -m "$3" -l en -f "$f" -mc 0 -np 2>/dev/null | sed "s/^\[[^]]*\] *//"
  done
' sh "$wav" "$tmp" "$model" | tee "$tmp/text"
echo
plain() {
  tr -cs '[:alnum:]' ' ' | tr '[:upper:]' '[:lower:]'
}
said=$(plain < "$tmp/text")
missing=0
for phrase in "$@"; do
  if printf '%s' " $said " | grep -F " $(printf '%s' "$phrase" | plain | sed 's/^ *//; s/ *$//') " >/dev/null; then
    echo "heard: $phrase"
  else
    echo "NOT heard: $phrase"
    missing=1
  fi
done
exit "$missing"
