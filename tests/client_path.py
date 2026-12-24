"""Makes the robot client in robots/examples importable from these tests."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "robots" / "examples"))


def robot():
    from client import Garage
    return Garage("sim")
