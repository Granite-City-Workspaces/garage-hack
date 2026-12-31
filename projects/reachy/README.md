# Reachy Mini

A pretend [Reachy Mini](https://github.com/pollen-robotics/reachy_mini) you can program. He runs the maker's own software in its simulation mode, so the calls you make here are the ones the real robot answers. All his recorded emotions and dances are included.

**See him:** http://localhost:8791, or in Codespaces the **Ports** tab, then **Reachy**. Keep it open while you work. It's a simple drawing, not the maker's 3D model.

**Try it:** in the sandbox terminal (on your own computer with Docker, put `docker compose exec workspace` in front):

```
python projects/reachy/routine.py projects/reachy/routines/hello.json
python projects/reachy/routine.py --list
```

## Two ways to build

**A routine (no code).** A `.json` list of steps. Copy one from `routines/` and change it.

| Step | Does |
|---|---|
| `{"emotion": "cheerful1"}` | Plays a recorded emotion |
| `{"dance": "yeah_nod"}` | Plays a recorded dance |
| `{"move": true, "yaw": 0.4, "seconds": 0.8}` | Moves the head. `yaw` turns, `pitch` nods, `roll` tilts, `body` turns the base, `antennas` takes `[right, left]` |
| `{"wait": 1}` | Holds still, in seconds |

Angles are radians. Anything you leave out of a move goes back to straight. He wakes up first and goes to sleep at the end by himself. The checker tells you when a move goes too far.

**Python.** `python projects/reachy/main.py` moves him with plain web calls. Change `hello()`. With this you can make him react to the music, the lights or a game.

## On the real one
Send your routine as a pull request, in `routines/`. The checks play it on the pretend robot. If staff take it, they play it on the real Reachy with someone next to him, and you can come and watch. A routine is a list, not a program, so there is nothing of yours to run on him. Python projects need a staff review first.

## Good to know
- He ignores a move that arrives while another one is running. Wait for it to end.
- No sound, camera or microphone here. On the real robot, many emotions make a sound.
- The simulation doesn't feel weight or bumps, so a real move can look a little different.
- Two turns that are fine alone can be out of reach together. `routine.py` tells you.

**Made by:** Granite City, with [Reachy Mini](https://github.com/pollen-robotics/reachy_mini) software by Pollen Robotics (Apache 2.0).
