# Garage robots: builder kit

Build against a robot vacuum without touching a real one. You get a simulated robot, a Robot API with personal keys, and three example scripts. The same code can work on a real robot later, once staff review it.

**No real robot is connected.** The API and simulator are tested.

## Already running
In the sandbox, the simulator and the API are up and your key is in `.env`. Try `python examples/robot_trip.py` from the project folder. The steps below are only for running the robot kit without the rest.

## Run it on its own
Needs git, Node 20+, Python 3.11+. On Windows, run the simulator in WSL or on a Linux or Mac machine.

```bash
cd robots
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
./mock/start_mock.sh                       # terminal 1: simulated robot
cp config.example.json config.json
python keys_tool.py add keys.json "Your Name" --level staff --robots sim    # prints your key once
ROBOT_API_CONFIG=config.json python -m uvicorn robot_api.app:create_app --factory --port 8790   # terminal 2
export ROBOT_API_KEY=<your key>            # terminal 3
python examples/patrol.py 1200,1200 1500,1300
```

Interactive API docs: `http://127.0.0.1:8790/docs`. Send your key in the `X-Robot-Key` header.

## What you can call
All paths start with `/v1/robots/{robot}`. Coordinates are whole centimeters on the robot's own map.

| Call | Key level | What it does |
|---|---|---|
| `GET /status`, `/map`, `/map.svg` | read | State, battery, dock, floor plan. Obstacles and photos are never included |
| `POST /stop` | read | Stops the robot. Any valid key, no rate limit |
| `POST /locate`, `/goto`, `/zone`, `/home` | api | Play a sound, drive to a point, clean a rectangle, go home |
| `POST /drive/start`, `/drive/move`, `/drive/stop` | drive | Manual driving, after staff arm the robot |
| `POST /drive/arm`, `/drive/disarm` | staff | Allow driving for up to 60 minutes |

## Rules the API enforces
- Every key has a name, a level, a list of robots and an end date. Revoking one works at once.
- A robot moves only if staff turned motion on **and** set an allowed area. Points and zones outside it are refused.
- No motion during quiet hours (off in the sandbox, midnight to 6 AM in `config.example.json`), while the robot is busy or in error, or below 30% battery.
- One driver at a time, speed capped at 40%. If your commands stop for 3 seconds, driving ends.
- Every command and refusal is logged with your name.

The position on the map lags, so the area check while driving is only a backup. Real driving needs a physical edge and a staff member in the room.

## Examples
| File | Shows |
|---|---|
| `examples/patrol.py` | Visit points, then go home |
| `examples/drive_gamepad.py` | Game controller with a hold-to-drive button (`pip install pygame`). Not yet tried with a controller |
| `examples/client.py` | Small client to copy into your own project |

## Tests
`python -m pytest -q` runs without a robot. With the simulator on, `ROBOT_MOCK_URL=http://127.0.0.1:8780 python -m pytest -q` also tests against it.

Simulator quirk: after manual driving it refuses `goto` until restarted, because its own position is no longer a whole number.

## Project ideas
Voice packs, a live map for a Garage screen, "nearest robot to a spill", a race timer, a light-painting path planner, or navigation logs for robot learning. The simulator is [Valetudo](https://valetudo.cloud), a volunteer project (Apache 2.0): please don't take Garage-specific questions to its support channels.
