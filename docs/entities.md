# The room, entity by entity

The limits below copy the real room, so your code meets them early. The names are the ones the real room uses or plans to use: `media_player.garage_lobby`, `light.garage_vibe` and `sensor.garage_now_playing` don't exist there yet.

| Entity | What works | Design around |
|---|---|---|
| `media_player.garage` | play, pause, next track, volume, mute | Volume stops at 75%. There is no "previous track" |
| `media_player.garage_cave` | on, off, volume, mute, input (HDMI 2, HDMI 3) | Volume stops at 40% |
| `media_player.garage_lobby` | on, off, volume up and down, mute | You can't set an exact volume. Inputs only cycle: call `script.garage_lobby_next_input` |
| `light.garage_vibe` | on, off, brightness 10 to 255 | "Off" means a black screen, not power off |
| `sensor.garage_now_playing` | `track`, `artist` and `album` attributes | Read only |
| `vacuum.garage` | start, pause, stop, return to base, locate, fan speed | Same simulated robot as the Robot API |

## Where the sandbox differs from the real room
- **The real TVs are slow.** Turning on can take 15 to 90 seconds. Check the state, don't assume.
- **A real TV that is off can show `unavailable`.** Home Assistant ignores commands to an unavailable entity. The sandbox shows `off`.
- **The five songs are made up,** and the player makes no sound.
- **`input_*` and `sim_*` entities exist only here.** They hold the pretend state. Don't build on them.
- **Restarting Home Assistant resets the room,** not your automations.

The whole room is defined in `ha/config/packages/garage.yaml`.
