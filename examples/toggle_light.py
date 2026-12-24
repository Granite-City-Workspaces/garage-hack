"""Your first change to the room: flip the board between on and blacked out."""
from garage import do, state

BOARD = "light.garage_vibe"
print("The board is", state(BOARD)["state"])
do("light.toggle", BOARD)
print("Now it is", state(BOARD)["state"])
