"""Linda's Pocket TTS add-on (pockettts-linda.nix), with a stand-in pocket-tts.

The real Pocket TTS needs its model from the internet, which a check does
not have. So a stand-in pocket-tts program, with stand-in pocket_tts and
torch modules, makes a tone as long as the text instead of speech. Then the
add-on's own test (tests/driver_test.py in its repository) runs the real
driver and the real helper (worker.py) against stand-ins for Linda's modules:
the pipes, index marks, cancelling, Sonic's rate, the voices that come with
the add-on, a person's own voices folder, and the spoken notice when a
recording needs the voice cloning model. Nothing is played.

What a person hears was checked with the real model by recording it and
turning it into text (the add-on's README says how); this check guards the
add-on's working parts.

usage: python3 pockettts-addon-test.py ADDON SOURCE
  ADDON   the add-on as Sona installs it (share/linda/addons/pocketTTS)
  SOURCE  the add-on's repository (for tests/driver_test.py)
"""
import os
import shutil
import subprocess
import sys
import tempfile

addon, source = sys.argv[1], sys.argv[2]

FAKE_POCKET_TTS = '''
import json, math, os, signal, threading, time
from pathlib import Path
import numpy

class _Chunk:
    def __init__(self, samples):
        self._samples = samples
    def numpy(self):
        return self._samples

class TTSModel:
    sample_rate = 24000
    has_voice_cloning = False

    @classmethod
    def load_model(cls, quantize=False, **kw):
        # As on a processor without AVX2, when the check asks for it: the
        # quantized model kills the helper ("Illegal instruction").
        if quantize and os.environ.get("FAKE_CRASH_QUANTIZED"):
            os.kill(os.getpid(), signal.SIGILL)
        return cls()

    def get_state_for_audio_prompt(self, voice, truncate=False):
        if isinstance(voice, Path) and voice.suffix != ".safetensors":
            raise ValueError("you're trying to use voice cloning")
        if isinstance(voice, Path):
            json.loads(voice.read_text())
        return {"voice": str(voice)}

    def generate_audio_stream(self, state, text, stop=None, **kw):
        # 60 ms of tone for each letter, in chunks of 80 ms, made a little
        # faster than they play.
        total = int(0.06 * len(text) * self.sample_rate)
        step = int(0.08 * self.sample_rate)
        for start in range(0, total, step):
            if stop is not None and stop.is_set():
                return
            n = min(step, total - start)
            t = numpy.arange(start, start + n) / self.sample_rate
            time.sleep(0.02)
            yield _Chunk((0.3 * numpy.sin(2 * math.pi * 220 * t)).astype("float32"))

def export_model_state(state, dest):
    Path(dest).write_text(json.dumps(state))
'''


def main():
	work = tempfile.mkdtemp(prefix="pockettts-")
	try:
		site = os.path.join(work, "site")
		os.makedirs(os.path.join(site, "pocket_tts"))
		os.makedirs(os.path.join(site, "torch"))
		with open(os.path.join(site, "pocket_tts", "__init__.py"), "w") as f:
			f.write(FAKE_POCKET_TTS)
		with open(os.path.join(site, "torch", "__init__.py"), "w") as f:
			f.write(
				"import types\n_threads = [1]\n"
				"def set_num_threads(n):\n    _threads[0] = n\n"
				"def get_num_threads():\n    return _threads[0]\n"
				"backends = types.SimpleNamespace(cpu=types.SimpleNamespace(get_cpu_capability=lambda: 'AVX2'))\n"
			)
		# A pocket-tts program shaped like the one nixpkgs makes, so that the
		# add-on finds its Python and its site folders the same way.
		bindir = os.path.join(work, "bin")
		os.makedirs(bindir)
		program = os.path.join(bindir, "pocket-tts")
		with open(program, "w") as f:
			f.write(
				f"#!{sys.executable}\n# -*- coding: utf-8 -*-\n"
				"import sys;import site;import functools;"
				f"functools.reduce(lambda k, p: site.addsitedir(p, k), [{site!r}], site._init_pathinfo());\n"
				"raise SystemExit('stand-in')\n"
			)
		os.chmod(program, 0o755)
		voices = os.path.join(work, "voices")
		os.makedirs(voices)
		with open(os.path.join(voices, "My Recording.wav"), "wb") as f:
			f.write(b"RIFF")
		with open(os.path.join(voices, "george_copy.safetensors"), "w") as f:
			f.write('{"voice": "george"}')
		home = os.path.join(work, "home")
		os.makedirs(home)
		env = {
			"PATH": bindir + os.pathsep + os.path.dirname(sys.executable),
			"HOME": home,
			"POCKETTTS_VOICES_DIR": voices,
		}
		# The voices that come with the add-on are real Pocket TTS voices,
		# which the stand-in cannot read; a copy of the add-on gets stand-in
		# voices of the same names.
		addonCopy = os.path.join(work, "addon")
		shutil.copytree(addon, addonCopy)
		# A copy of the store's files is read-only, as they were.
		for folder, _dirs, files in os.walk(addonCopy):
			os.chmod(folder, 0o755)
			for name in files:
				os.chmod(os.path.join(folder, name), 0o644)
		bundled = os.path.join(addonCopy, "synthDrivers", "pockettts", "voices")
		names = sorted(os.listdir(bundled))
		assert names, "the add-on brings no voices of its own"
		for name in names:
			assert name.endswith(".safetensors"), name
			with open(os.path.join(bundled, name), "w") as f:
				f.write('{"voice": "bundled"}')
		def driverTest(extra):
			result = subprocess.run(
				[sys.executable, "-I", os.path.join(source, "tests", "driver_test.py"), addonCopy, os.path.join(work, "out")],
				env=dict(env, **extra),
				stdout=subprocess.PIPE,
				stderr=subprocess.STDOUT,
				text=True,
				timeout=600,
			)
			print(result.stdout)
			assert result.returncode == 0, "the add-on's test failed"
			with open(os.path.join(home, ".local", "state", "linda", "pockettts.log")) as f:
				return f.read()

		# A processor that crashes the quantized model: the driver starts the
		# helper again without quantization, and everything still works.
		text = driverTest({"FAKE_CRASH_QUANTIZED": "1"})
		assert "quantized False" in text, text
		print("pockettts-addon-test: a helper that crashes at its start is started again without quantization")
		# Then the usual way.
		text = driverTest({})
		assert "quantized True" in text, text
		# Finding pocket-tts however it was installed: NixOS, pip, pipx, uv.
		finder = subprocess.run(
			[sys.executable, "-I", os.path.join(source, "tests", "finder_test.py"), addonCopy],
			stdout=subprocess.PIPE,
			stderr=subprocess.STDOUT,
			text=True,
			timeout=120,
		)
		print(finder.stdout)
		assert finder.returncode == 0, "the add-on's finder test failed"
		# The recording was turned down for want of the cloning model.
		assert "voice cloning" in text, text
		print("pockettts-addon-test: all passed")
	finally:
		shutil.rmtree(work, ignore_errors=True)


main()
