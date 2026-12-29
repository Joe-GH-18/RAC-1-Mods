# Box Breaker, Charge Boots, strafing and a thruster dash for Ratchet & Clank HD

Mods for the first Ratchet & Clank in its PS3 HD version (**NPEA00385**, the European release,
also the first game on the European Trilogy disc). Most of them bring over mechanics from
Ratchet & Clank 2.

**Download:** the zip on the [newest release](../../releases/latest). Install steps: [Patching the game](#patching-the-game), or the
[video guide](https://www.youtube.com/watch?v=FPXuF6PraIQ).

| ![Golden Clank, bought with all 40 gold bolts](docs/images/goldenclank-ride.jpg) | ![Co-op Clank: Player 2 flies beside Ratchet](docs/images/coop-train.jpg) |
|---|---|
| Golden Clank, bought with all 40 gold bolts | Co-op Clank: Player 2 flies beside Ratchet |

| ![Weapon levels: a level 2 weapon against Drek](docs/images/weaponlevels-gold.jpg) | ![Golden Clank against Drek](docs/images/goldenclank-drek.jpg) |
|---|---|
| Weapon levels: a level 2 weapon against Drek | Golden Clank against Drek |

| ![Strafing around Drek's robots](docs/images/strafing-drek.jpg) | ![Charge Boots](docs/images/chargeboots.jpg) |
|---|---|
| Strafing around Drek's robots | Charge Boots |

Videos: [Charge Boots and Box Breaker](https://www.youtube.com/watch?v=LuFbO9jl1jE), [Clank's dash](https://www.youtube.com/watch?v=dIVSotUPpyw), [Strafing](https://www.youtube.com/watch?v=57EwdtyJQCE),
[Weapon levels](https://www.youtube.com/watch?v=xbJ8rXMvoO8), [Golden Clank](https://www.youtube.com/watch?v=dLaxxnAyuPM), [Co-op Clank](https://www.youtube.com/watch?v=apCcVZSC4k8),
[Size Matters armor](https://www.youtube.com/watch?v=51kwhFtvou4)

| Mod | What it does | Controls |
|---|---|---|
| Box Breaker | The hyper-strike breaks every crate within 14 units, with RC2's screen shake; the bolts fly to Ratchet. | Jump, then Square |
| Charge Boots | RC2's charge dash, with its animation, sounds and boots model. An item of its own under Foot Items on the pause menu's Gadgets page, on by default. | Tap R1 twice and hold it |
| Bolt crank boost | Turns a bolt crank at the speed of a charge. | Tap R1 twice and hold it at a crank |
| Strafing | RC2's strafing, backwards walk and side flips, and RC2's quicker speeding up and slowing down. | Hold L2 or R2 |
| Clank's thruster dash | Clank makes Ratchet's Thruster-Pack long jump: wings and jets out, lying flat, breaking crates, bouncing off walls. | As Clank: hold R1, push the stick, press X |
| Weapon levels | Weapons collect experience from the enemies they kill and reach a second level once: the game's own gold version where there is one, three rockets a shot for the R.Y.N.O., twice the damage for the Visibomb Gun, Walloper and Drone Device. The Taunter collects what the enemies it lured are worth; at level 2 a lured enemy that reaches Ratchet stands stunned until it is hit or a few seconds pass. A bar in the weapon display shows the experience; a level-up fills the weapon up and comes with a message, a flash, a burst of gold and rising gold smoke from the weapon; level 2 weapons are gold in Ratchet's hand, have a gold icon and a "Gold" name, and draw bolts in. | Kill enemies with the weapon in hand |
| Golden Clank | Sold for all 40 gold bolts in the gold weapons rooms (Novalis and the Gemlik Base). Clank and his packs are gold from then on, and Giant Clank mode can be switched on in any level. | L3 + R3 switches Giant Clank mode; Square, Circle and Triangle are his |
| Size Matters armor | The armor sets of Ratchet & Clank: Size Matters, on an Armor page of the pause menu, with their powers. | See [Size Matters armor](#size-matters-armor) |
| Co-op Clank | Player 2 is Clank: he leaves Ratchet's back, flies with him, zaps, rams and ground-pounds. With nobody on the second pad, the Clank Zapper on the pause menu makes him fight on his own. | See [Co-op Clank](#co-op-clank) |

Everything was made and tested on RPCS3 under Linux. It has not been tried on a console.

## Patching the game

You need Python 3 and the game's **decrypted** executable. The Charge Boots and Strafing also
need **Ratchet & Clank 2's game data** from your own copy, and the armor your own **Size Matters
disc image** (see below); the other mods do not.

1. In RPCS3 choose *Utilities > Decrypt PS3 Binaries* and pick the game's
   `dev_hdd0/game/NPEA00385/USRDIR/EBOOT.BIN`. RPCS3 writes `EBOOT.elf` next to it.
   (With the Trilogy disc, `PS3_GAME/USRDIR/RC1.ppu.self` decrypts to the same file.)
2. Run the patcher and answer its questions:

   ```
   python patch.py
   ```

   On Windows you can double-click `patch.bat` instead.

   It lists the executables it finds in RPCS3's game folder and in the current folder, says
   which of them can be patched, and asks which one to use; you can also type or drag in the
   path of another file. Then it asks which mods you want (all of them when you just press
   Enter) and where the result should go. The first choice there writes `EBOOT.BIN` in the
   same folder, which is the file RPCS3 boots, and keeps the file that was there as
   `EBOOT.BIN.bak`.
3. Close RPCS3 completely and start the game again.

Without questions: `python patch.py EBOOT.elf -o EBOOT.BIN`, or `--replace` to put the
result in the file's own place (the file is kept as `<file>.bak`). That puts in every mod;
`--mods boxbreaker,strafing` picks some, and `python patch.py --list` shows their names.

Every mod is a patch file of its own in `patches/`, and any of them can be combined. To
change your choice later, run the patcher again on the patched file: it recognises its own
mods and starts again from the unmodified executable next to it (RPCS3's `EBOOT.elf`, or the
copy it kept as `.bak`).

### The Size Matters disc image (armor)

The armor's models, textures and icons are made from your own **Ratchet & Clank: Size Matters for
the PS2, Europe/Australia** (SCES-55019), as an `.iso`. Put it next to `patch.py` or in your
Downloads folder and the patcher finds it. Otherwise it asks for it, or take
`--sm /path/to/SizeMatters.iso`. Without it, the armor is left out. RC1's own data is needed too:
the folder `rc1/ps3data`, which is already next to the game's executable.

The patched file contains data from your disc, so keep it to yourself.

### Ratchet & Clank 2's data (Charge Boots, Strafing)

These two mods use RC2's charge and backwards-walk animations, its charge sounds and its
Charge Boots model. None of that is in this repository: the patcher takes it from your own
RC2, the folder `rc2/ps3data` of the Trilogy disc (in `PS3_GAME/USRDIR`, next to
`RC1.ppu.self`), and checks it against checksums. It finds that folder by itself when the
executable you patch sits in the same `USRDIR`; otherwise it asks for the folder, or take
`--rc2 /path/to/rc2/ps3data`. Without RC2's data the patcher offers the other mods.

The patcher only accepts the one executable it was made for (it compares checksums), so a
wrong file, or one modified by something else, is refused instead of broken.

**To undo it**, copy `EBOOT.BIN.bak` back over `EBOOT.BIN`.

## Co-op Clank

Bind a second controller as Player 2 in RPCS3 (Configuration > Pads) before starting the game.
For online play, run the game on one PC and share it with Parsec or the like.

| Player 2's pad | Clank |
|---|---|
| Start or Cross | Jump off Ratchet's back |
| Left stick | Fly, relative to the camera |
| Cross | Boost |
| R2 / L2 | Fly higher / lower |
| Circle (hold) | Zap: Tesla lightning from his antenna, on the nearest enemy ahead |
| Square | Ram: a barrel-roll dash through the target |
| Triangle | Ground pound: a ring of lightning around where he lands |
| Select (hold) | Back onto Ratchet's back |

- All three attacks draw on the energy bar under his badge; it refills over time and faster on
  Ratchet's back. The ram and the pound hit harder and cost more than the zap.
- His damage grows with the furthest planet unlocked on the ship's list: two ticks of the zap
  kill the minor enemies of that part of the game, tougher ones take longer.
- While he is off Ratchet's back, Ratchet has no pack: no Heli-Pack glide. The double jump stays.
- The camera keeps both players in the picture while Player 2 plays.
- With Golden Clank bought, L3 + R3 on Player 1's pad with Clank out makes Player 2 a small gold
  Giant Clank, with Ratchet riding on his back.
- **AI Clank:** the Clank Zapper, the fourth entry under Back Packs on the pause menu's Gadgets
  page. With nobody on Player 2's pad he jumps off when enemies are near, fights, and docks
  again after five quiet seconds. The choice is kept in the save file.
- He stays on Ratchet's back during Clank's own sections, Giant Clank's sections and the game's
  scenes.

## Size Matters armor

Ratchet wears the armor of Ratchet & Clank: Size Matters, chosen with an **Armor** button on the
pause menu. [Video](https://www.youtube.com/watch?v=51kwhFtvou4)

| ![Crystallix: the Hyper Strike raises crystals](docs/images/armor-crystallix.jpg) | ![Ice II: the Hyper Strike freezes every enemy around him](docs/images/armor-ice.jpg) |
|---|---|
| Crystallix: the Hyper Strike raises crystals | Ice II: the Hyper Strike freezes every enemy around him |

![Wildfire](docs/images/armor-wildfire.jpg)

Wildfire: a wrench hit sets enemies on fire.

- Seven armors: Wildfire, Crystallix, Electroshock, Sludge, Mega-Bomb, Hyperborean and Chameleon,
  each as helmet, body, gloves and boots. Any mix works.
- On the Armor page, up and down pick the piece, left and right change it, Cross puts the whole
  set on. What Ratchet wears is kept in the save.
- The pieces protect Ratchet as in Size Matters, and full sets have their powers and effects,
  including the six combined sets (Fire-Bomb, Shock Crystal, Wildburst, Triple Wave, Ice II,
  Stalker). Shardblast, which Size Matters only describes, is added as a 14th set.

`mods/armor/cover.bin` is not game data: it holds one byte for each triangle of Ratchet's model and
each armor, saying which pieces hide that triangle. To build the armor from source, also set
`SM_ISO=/path/to/SizeMatters.iso` (see [Building from source](#building-from-source)).

The armor was made and tested on RPCS3 only, not on a console.

## What is in here

- `patch.py`: the patcher. Plain Python, no packages needed.
- `rc2data.py`: takes the RC2 data two mods use from your copy of RC2 (patch.py and build.py
  use it).
- `smdata.py`: takes the Size Matters armor's data from your disc image (patch.py and build.py
  use it).
- `patches/`: one patch file per mod (`boxbreaker`, `chargeboots`, `strafing`, `clank`,
  `weaponlevels`, `goldenclank`, `coop`, `armor`); the bolt crank boost is part of the Charge Boots. They contain the mods'
  own code only, no game data.
- `mods/`: the source of the mods, one file or folder each, with what the mod does and where
  its numbers come from at the top. `game.py` holds what they share (the game's functions and
  addresses, the memory they use), `sweep.py` the crate sweep three of them call.
- `build.py`: assembles the mods and writes the patched executable and the patch files.
- `tools/`: what the mods were found and tested with (disassembly, cross references, a
  reader for the game's archives, a tracer that reads a running RPCS3's memory).

## Building from source

Only needed to change the mods. It takes the packages in `requirements.txt` (capstone and
keystone), the same decrypted executable and RC2's data (`rc2/ps3data` next to the executable,
as on the Trilogy disc, or the folder in the environment variable `RC2_DATA`):

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt
RC1_ELF=/path/to/EBOOT.elf .venv/bin/python build.py --export
```

That writes `build/EBOOT.elf` with all mods and, with `--export`, every mod's patch file to
`patches/`. `build.py --help` lists `--mods` (which mods go into the executable), the mods'
tuning options (Box Breaker radius, charge speeds) and `--install`, which copies the result
into RPCS3's game folder. Instead of the environment variable, the path can be put in a file
`rc1_elf.path` next to `build.py`.

A new mod is a new file (or folder) in `mods/`, added to the list in `mods/__init__.py`, which
also says what it has to contain. Mods do not call each other; where two of them need the same
game instruction, `build.py` and the patcher chain them.

## Limits

- Only this executable is supported. Other regions and versions of the game have their code
  at other addresses.
- The patch files are built with the default tuning; other values (radius, speeds) need a
  build from source.
- Clank's dash was tuned and play-tested on his two sections only as far as the author played
  them; a dash off a ledge keeps flying for up to 2.5 seconds before he falls.
- Clank does not rise higher while X is held, as Ratchet does in his long jump.
- Weapon levels: a kill counts for the weapon in Ratchet's hand at that moment, whatever
  caused it. The experience is kept in the save file in places the game does not use; a save
  made with the mod loads without it and the other way round.
- Co-op Clank: AI Clank's choice is kept in a save-file place the game does not use, like the
  weapon levels'. The damage table is the author's reading of each part of the game; bosses get
  no special case, so a late-game Clank takes a lot off them.

## Licence

The code in this repository (the patcher, `build.py`, `rc2data.py`, `smdata.py`, `mods/` and the tools) is
under the Apache License 2.0, see `LICENSE`. This repository contains no data of the games:
the patch files hold the mods' own code, and what the mods use of Ratchet & Clank 2 and Size
Matters is taken from the player's own copies when patching or building. Ratchet & Clank is a trademark of Sony Interactive
Entertainment; this project is not affiliated with Sony or Insomniac Games.
