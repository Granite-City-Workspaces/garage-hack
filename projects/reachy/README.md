# Reachy says hello

**What it does:** a pretend [Reachy Mini](https://github.com/pollen-robotics/reachy_mini) wakes up, looks around, wiggles its antennas, bows and goes to sleep. You see each move as a line of text.

**Try it:** in the sandbox, open two terminals.

```
python projects/reachy/sim.py
python projects/reachy/main.py
```

On your own computer with Docker, start each command with `docker compose exec workspace`.

**Make it yours:** change `hello()` in `main.py`.

**Good to know:** `sim.py` is a small stand-in written for this sandbox, not the maker's simulator. It knows three calls: `goto`, `wake_up` and `goto_sleep`. It does not check how far a joint can turn, so a move that works here may be limited on a real robot. Ask staff for a supervised session before anything runs on a real one.

**Made by:** Granite City
