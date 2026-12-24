"""Drive with a game controller (pip install pygame). Staff must arm the robot first.

Left stick drives. Button 0 (A / Cross) is the deadman: let go and the robot stops. Button 1 (B / Circle) quits.
"""
import pygame

from client import Garage

g = Garage()
pygame.init()
if not pygame.joystick.get_count():
    raise SystemExit("no controller found")
pad = pygame.joystick.Joystick(0)
pad.init()
clock = pygame.time.Clock()
g.post("drive/start")
try:
    while True:
        pygame.event.pump()
        if pad.get_button(1):
            break
        held = pad.get_button(0)
        v = -pad.get_axis(1) if held else 0.0
        a = pad.get_axis(0) * 90 if held else 0.0
        g.post("drive/move", velocity=0.0 if abs(v) < 0.1 else v, angle=0.0 if abs(a) < 8 else a)
        clock.tick(8)
finally:
    g.post("stop")
    g.post("home")
