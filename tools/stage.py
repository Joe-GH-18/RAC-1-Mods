#!/usr/bin/env python3
"""stage.py <command> ...: set up the scenes of the Golden Clank video in the running game.

Needs the game started under tools/trace.py (tools/ingame.py --restart does that).

  mark NAME            remember where Ratchet stands now (level, place, facing) as a spot
  go NAME              put him there again (travels to the spot's level first if needed)
  spots                list the spots
  travel LEVEL         fly to a level (0..18, Novalis 1, Batalia 8, Gemlik 13) as the ship menu does
  purchase             the purchase scene from the start: saves backed up, 40 gold bolts,
                       Golden Clank not bought, the mode off; then walk him to the gold display
  restore              after the purchase takes: the saves, gold bolts and purchase as before
  mode on|off          Giant Clank mode (presses L3 + R3)
  bomb                 the golden bomb ready again (no cooldown)
  view side|left|behind|front|top|off [DISTANCE]
                       the mod's debug camera (VIEW) around him, or the game's camera back
  rec NAME [SECONDS]   film the game window at 60 fps with the game's sound to
                       build/video/raw/NAME-NN.mkv; Ctrl+C (or SECONDS) stops
  orbit [--rec NAME] [--hold S] [--lead S] [--distance D] [--height H] [--pitch P] [--turns N]
                       Size Matters armor showcase: the debug camera circles Ratchet at an even
                       speed while the armor changes through the seven sets (none for --lead
                       seconds first, then each set for --hold); what he wore before comes back
                       at the end. Without --rec it is a dry run for framing; with it, the take is
                       filmed as by 'rec' and the swap times go to NAME-NN.json beside the video.
  where                level, place and state now

The spots are kept in build/stage/spots.json, the saves' backup in build/stage/savedata.
"""
import json
import math
import os
import shutil
import signal
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from ingame import OWNED, MODE, HERO_STATE, press, window          # noqa: E402
from live import peek                                             # noqa: E402

STAGE = os.path.join(ROOT, "build", "stage")
SPOTS = os.path.join(STAGE, "spots.json")
BOLTS_KEPT = os.path.join(STAGE, "gold_bolts.json")
SAVES_KEPT = os.path.join(STAGE, "savedata")
RAW = os.path.join(ROOT, "build", "video", "raw")
SAVEDATA = os.path.expanduser("~/.config/rpcs3/dev_hdd0/home/00000001/savedata")

HERO = 0x969CE0
PLACE, FACING = HERO + 0x80, HERO + 0x90         # 3 floats each: place, euler angles (+0x98 the yaw)
PLANET = 0x969C70
GOLD_BOLTS, GOLD_BOLT_BYTES = 0xA0CA34, 80       # flag bytes, 4 per planet; the count takes all 80
TRAVEL_LEVEL, TRAVEL_GO, TRAVEL_ARM = 0xA10704, 0xA1071C, 0xA10700
BOMB_WAIT = 0x1606320 + 0x330
LEVELS = ["Veldin", "Novalis", "Aridia", "Kerwan", "Eudora", "Rilgar", "Blarg Station", "Umbris",
          "Batalia", "Gaspar", "Orxon", "Pokitaru", "Hoven", "Gemlik Base", "Oltanis", "Quartu",
          "Kalebo III", "Drek's Fleet", "Veldin (2)"]
VIEWS = {"behind": 0.0, "side": math.pi / 2, "left": -math.pi / 2, "front": math.pi}   # VIEW turn 0 = behind him


def write(addr, data):
    out = subprocess.run([sys.executable, os.path.join(HERE, "peek.py"), f"w {addr:x} {data.hex()}"],
                         capture_output=True, text=True).stdout
    if "written" not in out:
        sys.exit(f"write at {addr:#x} failed: is tools/trace.py attached? ({out.strip()})")


def read(addr, n):
    got = peek(f"r {addr:x} {n}")
    if addr not in got:
        sys.exit("no answer: start the game with tools/ingame.py --restart (it attaches tools/trace.py)")
    return got[addr]


def u32(addr):
    return struct.unpack(">I", read(addr, 4))[0]


def owned():
    return struct.unpack(">H", read(OWNED, 2))[0]


def giant():
    """The address of the mod's GIANT block in the build installed (it moves with the texts)."""
    cache = os.path.join(STAGE, "giant.json")
    eboot = os.path.join(ROOT, "build", "EBOOT.elf")
    stamp = os.path.getmtime(eboot)
    try:
        kept = json.load(open(cache))
        if kept["stamp"] == stamp:
            return kept["giant"]
    except (OSError, ValueError, KeyError):
        pass
    code = ("import sys; sys.argv = ['build.py']; import build; from ppu import Elf; "
            "args = build.parse_args(); units, _ = build.build(args, Elf(args.src)); "
            "print(units['goldenclank'].addr['giant'])")
    py = os.path.join(ROOT, ".venv", "bin", "python")
    out = subprocess.run([py if os.path.exists(py) else sys.executable, "-c", code], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    addr = int(out.split()[-1])
    os.makedirs(STAGE, exist_ok=True)
    json.dump({"stamp": stamp, "giant": addr}, open(cache, "w"))
    return addr


def spots():
    try:
        return json.load(open(SPOTS))
    except (OSError, ValueError):
        return {}


def wait_level(level, timeout=120):
    """Until the level is loaded and Ratchet stands (hero state 0)."""
    start = time.time()
    while time.time() - start < timeout:
        if u32(PLANET) == level and u32(HERO + 0x2080) and u32(HERO_STATE) == 0:
            return
        time.sleep(1)
    sys.exit(f"not standing in {LEVELS[level]} after {timeout} s")


def travel(level):
    if u32(PLANET) == level:
        return
    print(f"flying to {LEVELS[level]} ...")
    write(TRAVEL_LEVEL, struct.pack(">I", level))
    write(TRAVEL_GO, struct.pack(">I", 1))
    write(TRAVEL_ARM, struct.pack(">I", 1))
    time.sleep(5)
    wait_level(level)


def place(x, y, z, facing):
    write(PLACE, struct.pack(">3f", x, y, z))
    write(FACING, bytes.fromhex(facing))


def set_mode(on):
    if owned() != 1:
        sys.exit("Golden Clank is not bought in this game")
    for _ in range(3):
        if u32(MODE) == on:
            print(f"Giant Clank mode {'on' if on else 'off'}")
            return
        press("l3", "r3")
        time.sleep(1.5)
    sys.exit("the mode did not switch (is Ratchet standing, not in a menu?)")


def view(how, distance):
    at = giant() + __import__("mods.goldenclank", fromlist=["G_VIEW"]).G_VIEW
    if how == "off":
        write(at, struct.pack(">I", 0))
        return
    pitch = 1.5707963 if how == "top" else 0.12
    turn = VIEWS.get(how, 0.0)
    distance = distance or (9.0 if how == "top" else 6.0)
    write(at + 4, struct.pack(">5f", distance, math.cos(pitch), -math.sin(pitch) if how == "top" else math.sin(pitch), turn, 1.8))
    write(at, struct.pack(">I", 1))


def backup_saves():
    if os.path.exists(SAVES_KEPT):
        print(f"saves already backed up in {SAVES_KEPT} (restore puts them back)")
        return
    os.makedirs(SAVES_KEPT)
    for name in os.listdir(SAVEDATA):
        if name.startswith("NPEA00385"):
            shutil.copytree(os.path.join(SAVEDATA, name), os.path.join(SAVES_KEPT, name))
    print(f"saves backed up to {SAVES_KEPT}")


def purchase():
    backup_saves()
    if not os.path.exists(BOLTS_KEPT):
        json.dump({"bolts": read(GOLD_BOLTS, GOLD_BOLT_BYTES).hex(), "owned": owned()},
                  open(BOLTS_KEPT, "w"))
    if u32(MODE) == 1:
        set_mode(0)
    travel(1)
    bolts = bytearray(bytes.fromhex(json.load(open(BOLTS_KEPT))["bolts"]))   # the count adds up all 80
    for i in range(GOLD_BOLT_BYTES):                                          # bytes: the ones he has and
        if sum(1 for b in bolts if b) >= 40:                                  # more up to 40
            break
        bolts[i] = bolts[i] or 1
    write(GOLD_BOLTS, bytes(bolts))
    write(OWNED, struct.pack(">H", 0))
    print("40 gold bolts, Golden Clank for sale. ", end="")
    if "room" in spots():
        go("room")
        print("Ratchet is at the spot 'room'.")
    else:
        print("Walk Ratchet into the gold weapons room, then 'stage.py mark room' for the next take.")
    print("The scene saves when it ends: run 'stage.py restore' when the takes are done.")


def restore():
    if os.path.exists(BOLTS_KEPT):
        kept = json.load(open(BOLTS_KEPT))
        write(GOLD_BOLTS, bytes.fromhex(kept["bolts"]))
        write(OWNED, struct.pack(">H", kept["owned"]))
        os.remove(BOLTS_KEPT)
        print("gold bolts and the purchase as before (in the running game)")
    if os.path.exists(SAVES_KEPT):
        for name in os.listdir(SAVES_KEPT):
            target = os.path.join(SAVEDATA, name)
            shutil.rmtree(target, ignore_errors=True)
            shutil.copytree(os.path.join(SAVES_KEPT, name), target)
        shutil.rmtree(SAVES_KEPT)
        print("saves put back; do not save again in this session (or restart: tools/ingame.py --restart)")


def go(name):
    spot = spots().get(name)
    if not spot:
        sys.exit(f"no spot '{name}' (spots: {', '.join(spots()) or 'none'})")
    travel(spot["level"])
    place(*spot["place"], spot["facing"])


def mark(name):
    level = u32(PLANET)
    x, y, z = struct.unpack(">3f", read(PLACE, 12))
    all_spots = spots()
    all_spots[name] = {"level": level, "place": [x, y, z], "facing": read(FACING, 16).hex()}
    os.makedirs(STAGE, exist_ok=True)
    json.dump(all_spots, open(SPOTS, "w"), indent=1)
    print(f"{name}: {LEVELS[level]} ({x:.1f}, {y:.1f}, {z:.1f})")


def rec_command(name, seconds=None):
    """The ffmpeg command filming the game window to build/video/raw/NAME-NN.mkv, and that path."""
    win = window()
    if not win:
        sys.exit("no game window")
    os.makedirs(RAW, exist_ok=True)
    n = 1
    while os.path.exists(os.path.join(RAW, f"{name}-{n:02}.mkv")):
        n += 1
    out = os.path.join(RAW, f"{name}-{n:02}.mkv")
    sink = subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True).stdout.strip()
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error",
           "-f", "x11grab", "-framerate", "60", "-window_id", win, "-i", os.environ.get("DISPLAY", ":0"),
           "-f", "pulse", "-i", sink + ".monitor",
           "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "16", "-pix_fmt", "yuv420p",
           "-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2", "-c:a", "aac", "-b:a", "256k"]
    cmd += (["-t", str(seconds)] if seconds else []) + [out]
    return cmd, out


def rec(name, seconds):
    cmd, out = rec_command(name, seconds)
    print(f"recording {out}" + (f" for {seconds} s" if seconds else ", Ctrl+C stops"))
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL)
    try:
        proc.wait()
    except KeyboardInterrupt:
        proc.send_signal(signal.SIGINT)
        proc.wait()
    print(f"saved {out}")


# Size Matters armor (mods/armor): the state block's +0x380 holds the set worn per slot (helmet, torso,
# left and right glove, left and right foot; 0 none, 1..7 as mods.armor.SETS), and the mod rebuilds his
# mesh in the frame after it changes. The showcase goes up the sets' protection (Wildfire 28% ... Chameleon
# 96%), the order the video introduces them in.
ARMOR_EQUIP = 0x1606320 + 0x380
ARMOR_IDS = {"Wildfire": 1, "Crystallix": 2, "Electroshock": 3, "Sludge": 4, "Mega-Bomb": 5,
             "Hyperborean": 6, "Chameleon": 7}
ORBIT_SETS = ("Wildfire", "Sludge", "Crystallix", "Electroshock", "Mega-Bomb", "Hyperborean", "Chameleon")
CMD, CMD_OUT = os.path.join(ROOT, "build", "cmd"), os.path.join(ROOT, "build", "cmd.out")


def quick_write(*pairs):
    """write() without a process per call: the orbit writes the camera's turn a few hundred times a
    second, so it moves on every game frame instead of in 20 Hz steps (peek.py polls at 50 ms)."""
    try:
        os.remove(CMD_OUT)
    except FileNotFoundError:
        pass
    with open(CMD + ".tmp", "w") as f:
        f.write("".join(f"w {addr:x} {data.hex()}\n" for addr, data in pairs))
    os.replace(CMD + ".tmp", CMD)
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        try:
            if open(CMD_OUT).read().endswith("done\n"):
                return
        except FileNotFoundError:
            pass
        time.sleep(0.001)
    sys.exit("no answer from tools/trace.py during the orbit")


def orbit(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="stage.py orbit")
    ap.add_argument("--rec", metavar="NAME", help="film the take to build/video/raw/NAME-NN.mkv")
    ap.add_argument("--hold", type=float, default=1.5, help="seconds per set (default 1.5)")
    ap.add_argument("--lead", type=float, default=1.0, help="seconds without armor first (default 1.0; 0 skips)")
    ap.add_argument("--turns", type=float, default=1.0, help="times round him over the whole take (default 1)")
    ap.add_argument("--start", default="front", choices=sorted(VIEWS), help="where the camera starts (default front)")
    ap.add_argument("--distance", type=float, default=4.0, help="camera distance (default 4.0, untested: try a dry run)")
    ap.add_argument("--height", type=float, default=1.0, help="the point looked at, above his feet (default 1.0)")
    ap.add_argument("--pitch", type=float, default=0.12, help="radians; positive looks up at him (default 0.12)")
    ap.add_argument("--sets", default=",".join(ORBIT_SETS), help="the order (default: up the protection)")
    a = ap.parse_args(argv)
    sets = [s.strip() for s in a.sets.split(",")]
    for s in sets:
        if s not in ARMOR_IDS:
            sys.exit(f"unknown set '{s}' (sets: {', '.join(ARMOR_IDS)})")
    at = giant() + __import__("mods.goldenclank", fromlist=["G_VIEW"]).G_VIEW
    worn = read(ARMOR_EQUIP, 6)
    total = a.lead + a.hold * len(sets)
    start = VIEWS[a.start]
    # gc_view feeds turn + his yaw (hero +0x98) to the game's COS/SIN (0x5e8078/0x5e8128), which are only
    # right within about +-4.5 rad (measured 2026-11-11: cos 6.5 gave 0.30, cos 8.5 gave -28.9; the
    # camera's rows stopped being unit length and the first take rolled and smeared into streaks). So
    # the sum is kept in [-pi, pi): his yaw read once (he stands still) and taken off again.
    yaw = struct.unpack(">f", read(FACING + 8, 4))[0]

    def turn(t):
        world = start + yaw + 2 * math.pi * a.turns * t / total
        return (world + math.pi) % (2 * math.pi) - math.pi - yaw

    def equip(i):
        return bytes(6) if i < 0 else bytes([ARMOR_IDS[sets[i]]] * 6)

    write(ARMOR_EQUIP, equip(-1 if a.lead > 0 else 0))
    write(at + 4, struct.pack(">5f", a.distance, math.cos(a.pitch), math.sin(a.pitch), turn(0), a.height))
    write(at, struct.pack(">I", 1))
    proc, out, rec_start = None, None, None
    if a.rec:
        cmd, out = rec_command(a.rec)
        rec_start = time.monotonic()
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL)
        time.sleep(1.0)                     # pre-roll: ffmpeg is filming before anything moves
    print(f"orbit: {total:.1f} s, {a.turns:g} turn(s), sets {', '.join(sets)}" + (f" -> {out}" if out else " (dry run)"))
    swaps, shown = [], -1 if a.lead > 0 else 0
    t0 = time.monotonic()
    offset = (t0 - rec_start) if rec_start else 0.0
    swaps.append({"set": "none" if shown < 0 else sets[0], "at": round(offset, 2)})
    try:
        while True:
            t = time.monotonic() - t0
            if t >= total:
                break
            i = min(int((t - a.lead) // a.hold), len(sets) - 1) if t >= a.lead else -1
            pairs = [(at + 0x10, struct.pack(">f", turn(t)))]
            if i != shown:
                shown = i
                pairs.append((ARMOR_EQUIP, equip(i)))
                swaps.append({"set": sets[i], "at": round(offset + t, 2)})
                print(f"  {offset + t:6.2f} s  {sets[i]}")
            quick_write(*pairs)
        quick_write((at + 0x10, struct.pack(">f", turn(total))))
        if proc:
            time.sleep(0.5)                 # post-roll on the last set, still
    finally:
        if proc:
            proc.send_signal(signal.SIGINT)
            proc.wait()
        write(at, struct.pack(">I", 0))
        write(ARMOR_EQUIP, worn)
    if out:
        side = os.path.splitext(out)[0] + ".json"
        json.dump({"video": os.path.basename(out), "total": total, "hold": a.hold, "lead": a.lead,
                   "note": "'at' is seconds into the video, from the clock: about 0.1-0.3 s early or late, "
                           "check the swap frames with frames.py --around before timing tags to them",
                   "swaps": swaps}, open(side, "w"), indent=1)
        print(f"saved {out}\n      {side}")
    print("camera and armor as before")


def where():
    level = u32(PLANET)
    x, y, z = struct.unpack(">3f", read(PLACE, 12))
    print(f"{LEVELS[level]} (level {level}), ({x:.1f}, {y:.1f}, {z:.1f}), hero state {u32(HERO_STATE):#x}, "
          f"mode {'on' if u32(MODE) == 1 else 'off'}, gold bolts {sum(1 for b in read(GOLD_BOLTS, GOLD_BOLT_BYTES) if b)}")


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    cmd, rest = args[0], args[1:]
    if cmd == "mark":
        mark(rest[0])
    elif cmd == "go":
        go(rest[0])
    elif cmd == "spots":
        for name, spot in spots().items():
            print(f"{name}: {LEVELS[spot['level']]} ({', '.join(f'{v:.1f}' for v in spot['place'])})")
    elif cmd == "travel":
        travel(int(rest[0]))
    elif cmd == "purchase":
        purchase()
    elif cmd == "restore":
        restore()
    elif cmd == "mode":
        set_mode(1 if rest[0] == "on" else 0)
    elif cmd == "bomb":
        write(BOMB_WAIT, struct.pack(">I", 0))
    elif cmd == "view":
        view(rest[0], float(rest[1]) if len(rest) > 1 else None)
    elif cmd == "rec":
        rec(rest[0], float(rest[1]) if len(rest) > 1 else None)
    elif cmd == "orbit":
        orbit(rest)
    elif cmd == "where":
        where()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
