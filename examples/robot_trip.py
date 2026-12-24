"""Send the simulated robot to a point and back home."""
import pathlib
import sys
import time

import garage  # noqa: F401  (loads your key from .env)

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "robots" / "examples"))
from client import Garage  # noqa: E402

robot = Garage("sim")
print("Robot is", robot.get("status").json()["state"])
robot.post("goto", x=1200, y=1200)
time.sleep(1)
print("On its way:", robot.get("status").json()["state"])
time.sleep(8)
robot.post("home")
print("Heading home:", robot.get("status").json()["state"])
