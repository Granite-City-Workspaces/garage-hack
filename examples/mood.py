"""Set the whole room at once: python examples/mood.py focus   (or: social, demo)"""
import sys

from garage import do, state

MUSIC, SCREEN, BOARD = "media_player.garage", "media_player.garage_cave", "light.garage_vibe"
MOODS = {
    "focus": {"volume": 0.15, "board": 40, "screen": False},
    "social": {"volume": 0.45, "board": 120, "screen": False},
    "demo": {"volume": 0.10, "board": 255, "screen": True},
}

name = sys.argv[1] if len(sys.argv) > 1 else "focus"
if name not in MOODS:
    sys.exit(f"Pick one of: {', '.join(MOODS)}")
mood = MOODS[name]

do("media_player.media_play", MUSIC)
do("media_player.volume_set", MUSIC, volume_level=mood["volume"])
do("light.turn_on", BOARD, brightness=mood["board"])
do("media_player.turn_on" if mood["screen"] else "media_player.turn_off", SCREEN)
print(f"The room is set for {name}: music at {mood['volume']:.0%}, screen {state(SCREEN)['state']}.")
