"""Press play, skip a track, and show what is on."""
from garage import do, state

MUSIC = "media_player.garage"
do("media_player.media_play", MUSIC)
do("media_player.media_next_track", MUSIC)
now = state(MUSIC)["attributes"]
print(f"Now playing: {now['media_title']} by {now['media_artist']}")
do("media_player.volume_set", MUSIC, volume_level=1.0)
print(f"Asked for 100% volume, got {state(MUSIC)['attributes']['volume_level']:.0%}. The Garage caps it.")
