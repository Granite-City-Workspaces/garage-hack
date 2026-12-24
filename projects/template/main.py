"""Start here. Copy this folder, rename it, and change what happens when the music starts."""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "examples"))
from garage import do, state  # noqa: E402

print("Press play on the music in Home Assistant. Ctrl+C to stop.")
was = state("media_player.garage")["state"]
while True:
    now = state("media_player.garage")["state"]
    if now != was:
        print("The music is", now)
        do("light.turn_on", "light.garage_vibe", brightness=60 if now == "playing" else 200)
        was = now
    time.sleep(1)
