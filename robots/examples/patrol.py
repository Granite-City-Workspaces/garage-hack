"""Visit a list of points, then go home: python examples/patrol.py 1200,1200 1500,1300"""
import sys
import time

from client import Garage

g = Garage()
try:
    for arg in sys.argv[1:]:
        x, y = map(int, arg.split(","))
        g.post("goto", x=x, y=y)
        print("going to", x, y)
        for _ in range(60):
            time.sleep(2)
            s = g.get("status").json()["state"]
            if s not in ("moving", "cleaning"):
                break
        print("state:", s)
finally:
    g.post("home")
