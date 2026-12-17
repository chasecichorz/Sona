"""Sona MUD keys: Alt+Up and Alt+Down go to Sona MUD, unread by Linda.

Sona MUD reads its channel history with Alt+Up and Alt+Down, the keys
MUSHclient soundpacks use. In a text box Linda keeps those keys for reading
by sentence: it passes the key on, sees the cursor did not move, moves by
sentence itself and reads that. In Sona MUD's one-line command box that
was "blank", said before every history message. Here, in Sona MUD's own
text boxes only, the keys are passed on and Linda reads nothing itself;
Sona MUD says the message.
"""

import editableText
import globalPluginHandler
from NVDAObjects import NVDAObject
from scriptHandler import script

# Linda names a program by its executable, without NixOS's wrapper
# decoration: Sona MUD is "sona-mud".
APP_NAMES = frozenset({"sona-mud", "sona_mud"})


def _isSonaMud(obj) -> bool:
	try:
		return obj.appModule.appName in APP_NAMES
	except Exception:  # noqa: BLE001
		return False


class SonaMudText(NVDAObject):
	"""A text box in Sona MUD: its history keys go to Sona MUD."""

	@script(gestures=["kb:alt+upArrow", "kb:alt+downArrow"])
	def script_sonaMudHistory(self, gesture):
		gesture.send()


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def chooseNVDAObjectOverlayClasses(self, obj, clsList):
		if _isSonaMud(obj) and any(issubclass(c, editableText.EditableText) for c in clsList):
			clsList.insert(0, SonaMudText)
