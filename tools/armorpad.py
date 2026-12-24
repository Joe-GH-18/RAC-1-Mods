#!/usr/bin/env python3
"""armorpad.py BUTTON[+BUTTON...] [...]: press buttons in a running game through the armor mod's
test input (mods/armor: STATE +0x3c0 held, +0x3c4 reads counted as pressed), via tools/peek.py.
Nothing outside the game sees the presses (no pad device, no keys). Buttons: cross circle square
triangle start select l1 r1 l2 r2 l3 r3 up down left right stick (left stick forward), joined by + for a chord, and :READS for
how many pad reads it counts as newly pressed (1 by default, for the menus; Ratchet's moves want
about 4), and @SECONDS for how long it is held; "wait:SECONDS" pauses.
"""
import subprocess
import sys
import time
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
STATE = 0x1606320
HELD, PRESS_N = STATE + 0x3C0, STATE + 0x3C4
BITS = dict(l2=0x1, r2=0x2, l1=0x4, r1=0x8, triangle=0x10, circle=0x20, cross=0x40, square=0x80,
            select=0x100, l3=0x200, r3=0x400, start=0x800, up=0x1000, right=0x2000, down=0x4000, left=0x8000,
            stick=0x10000)   # stick: the left stick pushed forward (mods/armor's armor_pad)
PRESS_READS = 1          # pad reads a press is reported as "pressed" for (more: one press moves the menus twice)
HOLD = 0.15


def peek(*commands):
    out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "peek.py"), ",".join(commands)],
                         capture_output=True, text=True).stdout
    if "done" not in out:
        sys.exit("no answer from tools/trace.py")
    return out


def press(names, hold=HOLD):
    """names: BUTTON[+BUTTON...][:READS][@SECONDS] (READS: pad reads it counts as pressed, PRESS_READS
    without; the menus want 1, Ratchet's moves more; SECONDS: how long it is held, HOLD without)."""
    names, _, held = names.partition("@")
    if held:
        hold = float(held)
    names, _, reads = names.partition(":")
    bits = 0
    for name in names.split("+"):
        bits |= BITS[name]
    peek(f"w {HELD:x} {bits:08x}", f"w {PRESS_N:x} {int(reads or PRESS_READS):08x}")
    time.sleep(hold)
    peek(f"w {HELD:x} 00000000", f"w {PRESS_N:x} 00000000")
    time.sleep(0.25)


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        if arg.startswith("wait:"):
            time.sleep(float(arg[5:]))
        else:
            press(arg)
