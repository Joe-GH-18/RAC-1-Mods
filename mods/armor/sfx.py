"""The armor's effects drawn with Size Matters' own effect textures (smdata.FX_TEXTURES, from GLOBAL.WAD
SFX\\TEXTURES of the player's disc image), instead of RC1's plain puff.

Particles (RC1): 0x1000 of 0x40 bytes at [PARTICLES], the next one to be handed out at
[PARTICLE_NEXT] (the allocator 0x11e580 takes that index). +0 type (the puffs of PUFF 0x123390 are
0xb), +1 how it is drawn (0: a quad facing the camera), +2 its texture slot, +3 a render state,
+4 colour (AABBGGRR), +0xc size, +0x10 place. The drawing loop (0x11ef18) turns +2 into a texture
index with 0x6d70c (index = [0xa52b38] + slot) at its two draw paths (PTEX_SITES) and takes the
entry at level texture table + 0x24 * index. armor_ptex answers that call for the slots from
PTEX_FIRST on: the mod's texture entries (behind the armor's in B_ENTRIES, pixels in the graphics
heap) copied to a place a whole number of entries from the level's table (B_PTEX, worked out again
whenever the table moves) and the index of that place. So a puff of the game's (ar_emit: PUFF, then
the new particle's +2 set) shows a Size Matters texture.

Flat effects (footprints, rings on the ground, the sludge puddle): RC1's particles all face the
camera. Behind the quad's four corners (FLAT_HOOK, r22 the particle, r24 its four vertices of 0x18
bytes: x, y, z, then u, v and colour; corners (u, v) (1, 0), (1, 1), (0, 1), (0, 0)) armor_flat lays
a particle with a flat texture slot on the ground instead: about its place, along the two half
axes kept for it in B_FLAT (by its index, FLAT_SLOTS of them: forward x, y, right x, y, scale,
growth a frame), which ar_flat writes when it makes one.

What each effect looks like is a row of the TUNE table (writable data, for tuning in a running game
with tools/peek.py): texture, render state, frames, colours, rise a frame, size, flat size and
growth, spread. Colours are RC1's AABBGGRR with 0x80 as full (the HUD quads' grey is 0x808080).
"""
import struct

import smdata
from ..game import *  # noqa: F401,F403
from .models import models_tune

FX_COUNT = len(smdata.FX_TEXTURES)
FX_FLAT = smdata.FX_FLAT
FLAT_FIRST = FX_COUNT - FX_FLAT
TEX = {name: i + 1 for i, (name, _f, _c) in enumerate(smdata.FX_TEXTURES)}   # 0 = the game's own puff
PTEX_FIRST = 0xC0                  # particle texture slots of the mod's: PTEX_FIRST + FX_TEXTURES index
PTEX_SITES = (0x11F234, 0x11F5B8)  # bl TEX_LOOKUP in the particle drawing's two paths
TEX_LOOKUP = 0x6D70C               # (r3 slot) -> r3 texture index; leaf, r4
FLAT_HOOK, FLAT_HOOK_WORD = 0x11F520, 0x33D80060   # addic r30, r24, 0x60: behind a camera quad's corners
PARTICLES, PARTICLE_NEXT = 0xA51FC0, 0xA51FC4
PUFF_TYPE = 0xB
FLAT_SLOTS, FLAT_SIZE = 0x1000, 0x20   # one per particle: with 512 two live flats could share axes (a stretched puddle)
JOINT_POSITION = 0xF1114           # (r3 moby, r4 joint, r5 vec4 out)
HERO_STATE_TYPE = 0x208C           # 4 a jump, 5 a hover, 0x12 water (mods/goldenclank.py); state 6 falling
# Ratchet's joints (his model's joint list, model +0x1c) at the armor's pieces: the joint whose
# chain ends at the piece's bone (helmet 7, chest 5, left hand 74, right hand 54, feet 98 / 92)
SLOT_JOINTS = (0x15, 0x4, 0xE, 0x0, 0x16, 0x17)

# Effects: name -> (texture, frames, colour, colour at the end, rise, size, flat size, flat growth,
# spread). size: what the puff grows to (PUFF's f1, particle +0xc; the crates' and the game's 400000,
# 0 = that); flat size: half the side (a ring's times its radius). frames at most MAX_FRAMES: the
# 300-frame puddle's colour ran past its ends in game (2026-11-06: yellow, then orange; 250 kept green).
# Colours scale the texture's per channel (0x80 = as drawn, up to 0xff brightens): the goo is tinted
# lime (Size Matters' footage) from sludge_splats' yellow-green; GLOW (halo02, white) takes any tint.
W, CLEAR = 0x60808080, 0x00404040
KINDS = dict(
    # the powers' (effects.py)
    FIRE=("FLAME", 26, 0x70808080, 0x00202040, 0.03, 220000.0, 0, 0, 1.0),
    ICE=("SHARD", 30, 0x70806848, 0x00804020, 0.01, 200000.0, 0, 0, 1.0),
    SLUDGE=("GOO", 32, 0x70086828, 0x00204020, 0.004, 200000.0, 0, 0, 1.0),
    CRYSTAL=("CRYSTAL", 30, 0x70808080, 0x00804060, 0.01, 200000.0, 0, 0, 1.0),
    MEGA=("MEGA", 24, 0x70808080, 0x00102040, 0.02, 300000.0, 0, 0, 1.0),
    MEGA_BLAST=("MEGA", 50, 0x80808080, 0x00102040, 0.03, 1300000.0, 0, 0, 2.0),
    FIREBALL=("BLAZE", 24, 0x80A0A0A0, 0x00102040, 0.01, 480000.0, 0, 0, 0.6),
    ELECTRIC=("BOLT", 22, 0x80808080, 0x00804020, 0.006, 300000.0, 0, 0, 1.0),
    BURNING_SLUDGE=("FLING", 34, 0x80608080, 0x00102040, 0.02, 300000.0, 0, 0, 1.0),
    SHOCK_CRYSTAL=("SPARK", 14, 0x78807060, 0x00804020, 0.0, 180000.0, 0, 0, 1.0),
    SMOKE=("SMOKE", 44, 0x30606060, 0x00202020, 0.025, 380000.0, 0, 0, 1.0),
    SNOW=("SNOW", 40, 0x60807870, 0x00806040, -0.004, 120000.0, 0, 0, 1.0),
    GAS=("GAS", 50, 0x50808080, 0x00204020, 0.008, 320000.0, 0, 0, 1.0),
    # on the armor, every few frames (AMBIENT)
    ARMOR_FLAME=("FLAME", 20, 0x80808080, 0x00102040, 0.022, 165000.0, 0, 0, 0.6),
    ARMOR_EMBER=("SPARK", 22, 0x60204080, 0x00001040, 0.035, 45000.0, 0, 0, 0.8),
    ARMOR_BOLT=("ESBOLT", 7, 0x80808080, 0x00804020, 0.0, 210000.0, 0, 0, 0.5),
    ARMOR_ARC=("BOLT", 5, 0x80808080, 0x00804020, 0.0, 160000.0, 0, 0, 0.5),
    ARMOR_DRIP=("FLING", 26, 0x8020FF70, 0x00204020, -0.022, 120000.0, 0, 0, 0.4),
    ARMOR_FROST=("SNOW", 34, 0x80C0B0A0, 0x00806040, -0.006, 140000.0, 0, 0, 0.6),
    ARMOR_GLINT=("GLOW", 14, 0x80FFE0A0, 0x00804060, 0.0, 130000.0, 0, 0, 0.5),
    ARMOR_MEGA=("MEGA", 16, 0x60808080, 0x00102040, 0.012, 100000.0, 0, 0, 0.5),
    # Wildfire's (and Fire-Bomb's) wrench: in Size Matters' footage a big flame burns on its head all
    # the time, about as big as his head
    WRENCH_FLAME=("FLAME", 24, 0x80A0A0A0, 0x00102040, 0.028, 280000.0, 0, 0, 0.2),
    PRINT_FLAME=("FLAME", 22, 0x80808080, 0x00102040, 0.02, 120000.0, 0, 0, 0.3),
    # from Size Matters' showcase footage (2026-11-05): snowflake glints on Hyperborean's wrench, the
    # sludge's green sheen, Chameleon's magenta rim and pink sparkling decoy, the strikes' flashes,
    # Electroshock's purple wave, crystal debris (blue; violet for the Shock Crystal), the Shock
    # Crystal's purple smoke, the Ice II wall's frost, Wildburst's flung goo, Fire-Bomb's flame arc
    ARMOR_SPARKLE=("SNOW", 12, 0x80808080, 0x00806060, 0.0, 75000.0, 0, 0, 0.5),
    ARMOR_GOO_GLOW=("GAS", 18, 0x4820C060, 0x00204020, 0.004, 150000.0, 0, 0, 0.6),
    ARMOR_RIM=("GLOW", 12, 0x70FF20E0, 0x00401040, 0.0, 160000.0, 0, 0, 0.6),
    # Chameleon's silhouettes: glows standing at his joints (spread is the puff's random velocity:
    # kept low, or they fly apart instead of keeping his shape)
    GHOST=("GLOW", 32, 0x80A070FF, 0x00402080, 0.0, 160000.0, 0, 0, 0.1),
    GHOST_HOT=("SPARK", 26, 0x8040C0FF, 0x00102040, 0.004, 70000.0, 0, 0, 0.3),
    DECOY_SPARK=("GLOW", 18, 0x80A060FF, 0x00201040, 0.006, 80000.0, 0, 0, 0.5),
    FLASH=("GLOW", 30, 0x80FF20FF, 0x50FF20E0, 0.0, 700000.0, 0, 0, 0.3),
    # Electroshock's wave: a low curtain (electroshock_wave, its white edge on the ground) racing
    # out in a ring (ar_wave: upright segments of the flat kind; Size Matters' footage 3:08)
    WAVE_ELEC=("CURTAIN", 40, 0x80A080A0, 0x00804080, 0.0, 0.0, 0.0, 0.0, 0.0),
    # the Triple Wave beacon's flare: a small pink-white glow on the ground (footage 5:58)
    BEACON_FLARE=("GLOW", 24, 0x80FF60FF, 0x00802080, 0.0, 300000.0, 0, 0, 0.0),
    DEBRIS=("CRYSTAL", 45, 0x80FFFFFF, 0x00804020, 0.02, 220000.0, 0, 0, 0.7),
    STORM_DEBRIS=("GLOW", 44, 0x80FF40C0, 0x00401040, 0.02, 200000.0, 0, 0, 0.9),
    PURPLE_SMOKE=("PURPLE", 50, 0x60808080, 0x00402040, 0.008, 320000.0, 0, 0, 0.6),
    MIST=("SMOKE", 40, 0x50807878, 0x00403C3C, 0.003, 420000.0, 0, 0, 0.8),
    GOO_BLOB=("FLING", 26, 0x8020FF70, 0x00204020, -0.018, 150000.0, 0, 0, 0.3),
    FLAME_ARC=("BLAZE", 20, 0x80A0A0A0, 0x00102040, 0.01, 420000.0, 0, 0, 0.25),
    # (debris, seen 2026-11-06: crystal_debris as drawn and IceShard were next to invisible, and
    # falling they went into the ground: bright, big, flying up; the Shock Crystal's as violet glows)
    # flat
    PRINT_FIRE=("WILDFIRE_PRINT", 150, 0x60183c80, 0x00000820, 0.0, 0.0, 0.16, 0.0, 0.0),
    PRINT_SLUDGE=("SLUDGE_PRINT", 200, 0x70107850, 0x00404040, 0.0, 0.0, 0.16, 0.0, 0.0),
    PRINT_MEGA=("MEGA_PRINT", 200, 0x70808080, 0x00404040, 0.0, 0.0, 0.16, 0.0, 0.0),
    PUDDLE=("PUDDLE", 250, 0x78086828, 0x30086828, 0.0, 0.0, 0.9, 0.0, 0.0),
    RING_FIRE=("FIRE_RING", 30, 0x80808080, 0x00102040, 0.0, 0.0, 0.25, 0.03, 0.0),
    RING_MEGA=("RING", 30, 0x80204080, 0x00001040, 0.0, 0.0, 0.25, 0.03, 0.0),
    RING_ELECTRIC=("RIPPLE", 44, 0x80FF40C0, 0x00802060, 0.0, 0.0, 0.25, 0.025, 0.0),
    RING_ICE=("RIPPLE", 34, 0x80807860, 0x00806040, 0.0, 0.0, 0.25, 0.025, 0.0),
    RING_CRYSTAL=("RING", 34, 0x80806878, 0x00804060, 0.0, 0.0, 0.25, 0.025, 0.0),
    RING_SLUDGE=("RING", 34, 0x80208040, 0x00004010, 0.0, 0.0, 0.25, 0.025, 0.0),
    # the Triple Wave beacon's waves, rings on the ground racing out (half side 0.35 x (1 + 0.3 a frame))
    WAVE_ELECTRIC=("RIPPLE", 36, 0x80803080, 0x00401040, 0.0, 0.0, 0.35, 0.3, 0.0),
    # the beacon's own: a thin magenta ring on the floor racing out (footage: every wave the same)
    WAVE_BEACON=("RING", 40, 0x80C030C0, 0x00601060, 0.0, 0.0, 0.35, 0.22, 0.0),
    # Crystallix's debris: blue flakes on the floor about where a crystal stood (ar_splats)
    FLAKES=("FLAKES", 80, 0x80FFC0A0, 0x00804020, 0.0, 0.0, 0.2, 0.0, 0.0),
    WAVE_FIRE=("FIRE_RING", 36, 0x80808080, 0x00102040, 0.0, 0.0, 0.35, 0.3, 0.0),
    WAVE_SLUDGE=("RING", 36, 0x80208040, 0x00004010, 0.0, 0.0, 0.35, 0.3, 0.0),
    SPLAT=("PUDDLE", 250, 0x78086828, 0x00042810, 0.0, 0.0, 0.22, 0.0, 0.0),   # a small splat of goo
)
MAX_FRAMES = 250
assert all(row[1] <= MAX_FRAMES for row in KINDS.values())
KIND = {name: i for i, name in enumerate(KINDS)}
KIND_DECOY_SPARK, KIND_FLASH, KIND_FLAME_ARC = KIND["DECOY_SPARK"], KIND["FLASH"], KIND["FLAME_ARC"]
KIND_GHOST, KIND_GHOST_HOT = KIND["GHOST"], KIND["GHOST_HOT"]
# The ring on the ground under a burst of a power's colour (ar_ring)
RING_OF = dict(FIRE="RING_FIRE", ICE="RING_ICE", SLUDGE="RING_SLUDGE", CRYSTAL="RING_CRYSTAL", MEGA="RING_MEGA",
               ELECTRIC="RING_ELECTRIC", BURNING_SLUDGE="RING_FIRE", SHOCK_CRYSTAL="RING_ELECTRIC")
# On the armor: per set (A_EQUIP's numbers: mods/armor SETS, Wildfire, Crystal, Electroshock, Sludge,
# Megabomb, Hyperborean, Chameleon) the effect at a worn piece's joint and every how many frames;
# feet: the footprint the boots leave (None: none) and whether it burns a while.
# Only while a whole set is worn (A_SET, one of Size Matters' 13: the seven sets and the six
# combinations), as in Size Matters, where the effects are a full set's; a single piece or pieces that make no
# set show nothing (the user, 2026-11-05: "individual parts for example the fire armor dont have
# flames, only the full set"). In a combination each piece shows its own set's.
# Size Matters' footage: Sludge pieces have a green sheen and their gloves drip goo that lands as
# splats on the floor (DROPS: gloves only); Chameleon pieces glow magenta at the edges while he moves.
AMBIENT = {1: ("ARMOR_FLAME", 3), 2: ("ARMOR_GLINT", 8), 3: ("ARMOR_BOLT", 5), 4: ("ARMOR_GOO_GLOW", 6),
           5: ("ARMOR_MEGA", 10), 6: ("ARMOR_FROST", 6), 7: ("ARMOR_RIM", 4)}
EMBERS = {1: ("ARMOR_EMBER", 9), 3: ("ARMOR_ARC", 7), 4: ("ARMOR_DRIP", 9)}    # a second effect for some sets
DROPS = {4: ("SPLAT", 50)}
DROP_SLOTS = (2, 3)
MOVING_ONLY = 7                    # Chameleon's pieces: only while he moves
PRINTS = {1: "PRINT_FIRE", 4: "PRINT_SLUDGE", 5: "PRINT_MEGA"}
BURNING_PRINTS = {1}
# The wrench (hero + 0x1090 while it is the moby in his hand, class 0x47), per set worn (A_SET:
# powers.SET_TABLE's order, 1 Wildfire .. 13 Stalker): the effect at its head (aam_wrench: its
# grip, then as far again past its bounding sphere's centre; WRENCH_JOINT is unused, the wrench's
# joints all lie at the grip) and every how many frames. As in Size Matters the wrench takes on its
# set's element: it glows hot with Wildfire and Fire-Bomb, is coated in goo with Sludge, in crystal
# with Crystallix, in frost with Hyperborean, and sparks with Electroshock and Shock Crystal
# (Crystallix pieces charged by Electroshock). WRENCH_ALPHA: Stalker's wrench is
# "ethereal" (moby +0x23, 0x80 opaque; 0: left as it is).
WRENCH = {1: ("WRENCH_FLAME", 2), 2: ("ARMOR_DRIP", 10), 3: ("ARMOR_GLINT", 9), 4: ("ARMOR_BOLT", 6),
          6: ("ARMOR_SPARKLE", 5), 8: ("WRENCH_FLAME", 2), 9: ("ARMOR_BOLT", 8), 11: ("ARMOR_DRIP", 10),
          12: ("ARMOR_SPARKLE", 6), 14: ("ARMOR_GLINT", 9)}
WRENCH_SETS = 15                   # A_SET 0 .. 14 (14: Shardblast)
WRENCH_ALPHA = {13: 0x30}
WRENCH_JOINT = 1
WRENCH_CLASS = 0x47
PRINT_BURN = 70                    # frames a burning print gives off flames
PRINT_FLAME_EVERY = 6
TUNE_ROW = 0x20
NONE = 0xFF


def tune_data():
    """The TUNE table: a row per KINDS, then the AMBIENT table (per set 0..7: kind, every, second
    kind, every, footprint kind, burns), then the footprints' numbers."""
    out = bytearray()
    for name, (tex, frames, c1, c2, rise, size, flat, grow, spread) in KINDS.items():
        out += struct.pack(">BBHII5f", TEX[tex], 0, frames, c1, c2, rise, size, flat, grow, spread)
    assert len(out) == TUNE_ROW * len(KINDS)
    for s in range(8):
        k, every = AMBIENT.get(s, (None, 0))
        k2, every2 = EMBERS.get(s, (None, 0))
        p = PRINTS.get(s)
        d, every_d = DROPS.get(s, (None, 0))
        out += bytes((KIND[k] if k else NONE, every, KIND[k2] if k2 else NONE, every2,
                      KIND[p] if p else NONE, 1 if s in BURNING_PRINTS else 0, KIND[d] if d else NONE, every_d))
    out += struct.pack(">5f", 0.32, 0.36 ** 2, 0.025, 0.02, 0.06)   # foot low, stride squared, print up, moving, flame spread
    out += bytes(-len(out) % 4)
    out += bytes(SLOT_JOINTS) + bytes(2)
    rings = [KIND[RING_OF[name]] if name in RING_OF else NONE for name in KINDS]
    out += bytes(rings) + bytes(-len(rings) % 4)
    assert len(out) == TUNE_WRENCH
    for s in range(WRENCH_SETS):                 # the wrench's effect per set worn (A_SET 0..14)
        k, every = WRENCH.get(s, (None, 0))
        out += bytes((KIND[k] if k else NONE, every, WRENCH_JOINT, WRENCH_ALPHA.get(s, 0)))
    assert len(out) == TUNE_MODELS
    out += models_tune(KIND, {n for n, row in KINDS.items() if TEX[row[0]] > FLAT_FIRST})   # the powers' models' looks (models.py)
    return bytes(out)


TUNE_AMBIENT = TUNE_ROW * len(KINDS)
TUNE_FOOT_LOW, TUNE_STRIDE2, TUNE_PRINT_UP = TUNE_AMBIENT + 64, TUNE_AMBIENT + 68, TUNE_AMBIENT + 72
TUNE_MOVING, TUNE_FLAME_SPREAD = TUNE_AMBIENT + 76, TUNE_AMBIENT + 80
TUNE_JOINTS = TUNE_AMBIENT + 84
TUNE_RINGS = TUNE_JOINTS + 8
TUNE_WRENCH = TUNE_RINGS + len(KINDS) + (-len(KINDS) % 4)
TUNE_MODELS = TUNE_WRENCH + WRENCH_SETS * 4


def kind(r, name):
    return f"\n    li {r}, {KIND[name]}"


def sfx_code():
    out = ["""
# armor_ptex: in place of bl TEX_LOOKUP in the particle drawing (r3 slot -> r3 texture index); the
#   mod's slots lead to its entries, copied a whole number of entries from the level's table
armor_ptex:
    addi 4, 3, -{PTEX_FIRST}
    cmplwi 4, {FX_COUNT}
    blt apx_ours
    b {TEX_LOOKUP}
apx_ours:
    lis 5, {STATE_HA}
    addi 5, 5, {STATE_LO}
    lwz 5, {A_BASE}(5)
    cmpwi 5, 0
    beq apx_none
    lis 6, {LEVEL_HA}
    lwz 6, {LEVEL_LO} + 0x1c(6)     # the level's texture table
    lwz 7, {B_PTEX_TABLE}(5)
    cmplw 6, 7
    beq apx_have
    stw 6, {B_PTEX_TABLE}(5)
    addi 7, 5, {B_PTEX}
    subf 7, 6, 7                    # how far the copies' room is from the table
    cmpwi 7, 0
    blt apx_below
    addi 7, 7, 0x23                 # above it: the first whole entry in the room
apx_below:
    li 8, 0x24
    divw 7, 7, 8                    # (below it, divw rounds towards the table: still in the room)
    stw 7, {B_PTEX_INDEX}(5)
    mulli 8, 7, 0x24
    add 8, 6, 8
    addi 9, 5, {B_FX_ENTRIES}
    li 10, {FX_COUNT} * 9
    mtctr 10
apx_copy:
    lwz 11, 0(9)
    stw 11, 0(8)
    addi 9, 9, 4
    addi 8, 8, 4
    bdnz apx_copy
apx_have:
    lwa 3, {B_PTEX_INDEX}(5)        # (signed: the 64-bit index arithmetic of the callers)
    add 3, 3, 4
    blr
apx_none:
    li 3, 0
    b {TEX_LOOKUP}

# armor_flat: in place of addic r30, r24, 0x60 behind a camera quad (r22 the particle, r24 its
#   corners): a particle with a flat slot laid on the ground (B_FLAT); keeps cr0
armor_flat:
    addic 30, 24, 0x60
    mfcr 12
    lbz 3, 2(22)
    addi 3, 3, -{PTEX_FIRST} - {FLAT_FIRST}
    cmplwi 3, {FX_FLAT}
    bge afl_out
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    lwz 4, {A_BASE}(4)
    cmpwi 4, 0
    beq afl_out
    lis 5, {PARTICLES_HA}
    lwz 5, {PARTICLES_LO}(5)
    subf 5, 5, 22
    srwi 5, 5, 6
    andi. 5, 5, {FLAT_SLOTS} - 1
    slwi 5, 5, 5
    add 5, 5, 4
    addis 5, 5, {B_FLAT_HI}         # its axes (B_FLAT: on a 64 KiB boundary)
    lfs 0, 0x10(5)
    lfs 1, 0x14(5)
    fadds 0, 0, 1                   # grown by a frame
    stfs 0, 0x10(5)
    lfs 1, 0(5)
    fmuls 1, 1, 0
    lfs 2, 4(5)
    fmuls 2, 2, 0
    lfs 3, 8(5)
    fmuls 3, 3, 0
    lfs 4, 0xc(5)
    fmuls 4, 4, 0
    lfs 0, 0x18(5)                  # forward's height (an upright one: the curtain; not grown)
    lfs 5, 0x10(22)
    lfs 6, 0x14(22)
    lfs 7, 0x18(22)
    fadds 8, 5, 3                   # (1, 0): right, forward
    fadds 8, 8, 1
    stfs 8, 0(24)
    fadds 8, 6, 4
    fadds 8, 8, 2
    stfs 8, 4(24)
    fadds 8, 7, 0
    stfs 8, 8(24)
    fadds 8, 5, 3                   # (1, 1): right, back
    fsubs 8, 8, 1
    stfs 8, 0x18(24)
    fadds 8, 6, 4
    fsubs 8, 8, 2
    stfs 8, 0x1c(24)
    fsubs 8, 7, 0
    stfs 8, 0x20(24)
    fsubs 8, 5, 3                   # (0, 1): left, back
    fsubs 8, 8, 1
    stfs 8, 0x30(24)
    fsubs 8, 6, 4
    fsubs 8, 8, 2
    stfs 8, 0x34(24)
    fsubs 8, 7, 0
    stfs 8, 0x38(24)
    fsubs 8, 5, 3                   # (0, 0): left, forward
    fadds 8, 8, 1
    stfs 8, 0x48(24)
    fsubs 8, 6, 4
    fadds 8, 8, 2
    stfs 8, 0x4c(24)
    fadds 8, 7, 0
    stfs 8, 0x50(24)
afl_out:
    mtcrf 0xff, 12
    blr

# ar_emit (r3 place vec4, r4 kind, r5 velocity vec4, f1 spread; r29 pool) -> r3 the particle or 0:
#   a puff of the game's (PUFF) with the kind's look
ar_emit:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xb0(1)
    std 31, 0x80(1)
    std 30, 0x88(1)
    std 26, 0x90(1)
    mr 31, 3
    lis 30, {TUNE_HA}
    addi 30, 30, {TUNE_LO}
    slwi 4, 4, 5
    add 30, 30, 4                   # r30 = its row
    lfs 0, 0x1c(30)
    fmuls 2, 1, 0                   # the spread
    lis 26, {PARTICLE_NEXT_HA}
    lwz 26, {PARTICLE_NEXT_LO}(26)  # the particle it will get
    mr 3, 31
    mr 4, 5
    lwz 5, 4(30)
    lwz 6, 8(30)
    li 7, 0
    lhz 8, 2(30)
    addi 9, 8, 5
    li 10, 0
    li 0, 2                         # +0x3a: as a puff's own children, so it makes none (the game's
    std 0, 0x70(1)                  #   puff update 0x123768 sends 5 plain-texture puffs off a puff
    li 0, 0                         #   of generation 0 or 1: grey fog about the effects)
    std 0, 0x78(1)
    lfs 1, 0x10(30)                 # the size it grows to (PUFF's f1; 0: the game's 400000)
    lfs 0, {P_ZERO}(29)
    fcmpu 0, 1, 0
    bne ae_sized
    lfs 1, {P_PUFF_FAR}(29)
ae_sized:
    bl {PUFF}
    lis 3, {PARTICLE_NEXT_HA}
    lwz 3, {PARTICLE_NEXT_LO}(3)
    cmpw 3, 26
    beq ae_none
    cmplwi 26, 0x1000
    bge ae_none
    lis 3, {PARTICLES_HA}
    lwz 3, {PARTICLES_LO}(3)
    slwi 4, 26, 6
    add 3, 3, 4
    lbz 4, 0(3)
    cmpwi 4, {PUFF_TYPE}
    bne ae_none
    lbz 4, 0(30)
    cmpwi 4, 0
    beq ae_state
    addi 4, 4, {PTEX_FIRST} - 1
    stb 4, 2(3)
ae_state:
    lbz 4, 1(30)
    cmpwi 4, 0
    beq ae_out
    stb 4, 3(3)
    b ae_out
ae_none:
    li 3, 0
ae_out:
    ld 31, 0x80(1)
    ld 30, 0x88(1)
    ld 26, 0x90(1)
    addi 1, 1, 0xb0
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_puffs:                           # (r3 place vec4, r4 kind, r6 count, f1 spread): a burst of the kind
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xd0(1)
    std 31, 0xa8(1)
    std 30, 0xb0(1)
    std 26, 0xb8(1)
    stfd 31, 0xc8(1)
    mr 31, 3
    mr 30, 6
    mr 26, 4
    fmr 31, 1
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    slwi 4, 4, 5
    add 5, 5, 4
    lfs 0, {P_ZERO}(29)
    stfs 0, 0x90(1)                 # no velocity of their own but the kind's rise
    stfs 0, 0x94(1)
    stfs 0, 0x9c(1)
    lfs 0, 0xc(5)
    stfs 0, 0x98(1)
arp_next:
    cmpwi 30, 0
    ble arp_out
    mr 3, 31
    mr 4, 26
    addi 5, 1, 0x90
    fmr 1, 31
    bl ar_emit
    addi 30, 30, -1
    b arp_next
arp_out:
    ld 31, 0xa8(1)
    ld 30, 0xb0(1)
    ld 26, 0xb8(1)
    lfd 31, 0xc8(1)
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_flat:                            # (r3 place vec4, r4 kind, f1 size, f2 forward x, f3 forward y, f4 1 or -1 mirrored)
    mflr 0                          #   one flat effect on the ground there
    std 0, 0x10(1)
    stdu 1, -0xe0(1)
    std 31, 0xa8(1)
    std 30, 0xb0(1)
    stfd 28, 0xb8(1)
    stfd 29, 0xc0(1)
    stfd 30, 0xc8(1)
    stfd 31, 0xd0(1)
    mr 30, 4
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    slwi 4, 4, 5
    add 31, 5, 4                    # r31 = its row
    lfs 0, 0x14(31)
    fmuls 31, 1, 0                  # f31 = half its side
    fmr 30, 2
    fmr 29, 3
    fmr 28, 4
    lfs 0, {P_ZERO}(29)
    stfs 0, 0x90(1)
    stfs 0, 0x94(1)
    stfs 0, 0x98(1)
    stfs 0, 0x9c(1)
    mr 4, 30
    addi 5, 1, 0x90
    fmr 1, 0
    bl ar_emit
    cmpwi 3, 0
    beq afa_out
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    lwz 4, {A_BASE}(4)
    lis 5, {PARTICLES_HA}
    lwz 5, {PARTICLES_LO}(5)
    subf 5, 5, 3
    srwi 5, 5, 6
    andi. 5, 5, {FLAT_SLOTS} - 1
    slwi 5, 5, 5
    add 5, 5, 4
    addis 5, 5, {B_FLAT_HI}
    fmuls 0, 30, 31                 # forward
    stfs 0, 0(5)
    fmuls 0, 29, 31
    stfs 0, 4(5)
    fmuls 1, 31, 28                 # right = (forward y, -forward x), mirrored for a left foot
    fmuls 0, 29, 1
    stfs 0, 8(5)
    fmuls 0, 30, 1
    fneg 0, 0
    stfs 0, 0xc(5)
    lfs 0, {P_ONE}(29)
    stfs 0, 0x10(5)
    lfs 0, 0x18(31)
    stfs 0, 0x14(5)
    lfs 0, {P_ZERO}(29)             # lying flat
    stfs 0, 0x18(5)
afa_out:
    ld 31, 0xa8(1)
    ld 30, 0xb0(1)
    lfd 28, 0xb8(1)
    lfd 29, 0xc0(1)
    lfd 30, 0xc8(1)
    lfd 31, 0xd0(1)
    addi 1, 1, 0xe0
    ld 0, 0x10(1)
    mtlr 0
    blr
"""]
    # ar_ambient: the worn pieces' own effects and the boots' footprints (from armor_powers:
    # r31 STATE, r29 pool, r28 FX block, r27 hero)
    out.append("""
ar_ambient:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xd0(1)
    std 26, 0x98(1)
    std 25, 0xa0(1)
    std 24, 0xa8(1)
    std 23, 0xb0(1)
    stfd 31, 0xb8(1)
    lwz 3, 0x2080(27)
    cmpwi 3, 0
    beq aam_out
    lis 23, {TUNE_HA}
    addi 23, 23, {TUNE_LO}          # r23 = the TUNE table
    bl aam_wrench
    lbz 3, {A_SET}(31)              # the rest only with a whole set on (one of the 13)
    cmpwi 3, 0
    beq aam_burn
    li 26, 0                        # r26 = the slot
aam_slot:
    addi 4, 31, {A_EQUIP}
    lbzx 25, 4, 26                  # r25 = its set
    cmplwi 25, 7
    bgt aam_next
    cmpwi 25, 0
    beq aam_next
    slwi 24, 25, 3
    add 24, 24, 23
    addi 24, 24, {TUNE_AMBIENT}     # r24 = the set's AMBIENT row
    cmpwi 25, {MOVING_ONLY}
    bne aam_shown
    lfs 1, {HERO_SPEED}(27)
    lfs 2, {P_CHAM_SPEED}(29)
    fcmpu 0, 1, 2
    ble aam_next
aam_shown:
    li 3, 0
    bl aam_one
    li 3, 2
    bl aam_one
    cmpwi 26, 2                     # the gloves: drops on the floor
    blt aam_next
    cmpwi 26, 3
    bgt aam_next
    bl aam_drop
aam_next:
    addi 26, 26, 1
    cmpwi 26, 6
    blt aam_slot
    li 26, 0                        # the feet: footprints
aam_foot:
    addi 4, 31, {A_EQUIP} + 4
    lbzx 25, 4, 26
    cmplwi 25, 7
    bgt aam_foot_next
    slwi 24, 25, 3
    add 24, 24, 23
    addi 24, 24, {TUNE_AMBIENT}
    lbz 3, 4(24)
    cmpwi 3, {NONE}
    beq aam_foot_next
    bl aam_print
aam_foot_next:
    addi 26, 26, 1
    cmpwi 26, 2
    blt aam_foot
aam_burn:
    bl aam_burning
aam_out:
    ld 26, 0x98(1)
    ld 25, 0xa0(1)
    ld 24, 0xa8(1)
    ld 23, 0xb0(1)
    lfd 31, 0xb8(1)
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr

aam_wrench:                         # the wrench's effect for the set worn (TUNE_WRENCH), Stalker's fading
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    lwz 3, {HERO_WRENCH}(27)
    cmpwi 3, 0
    beq aaw_out
    lhz 4, 0xa6(3)                  # only while it is the wrench in his hand
    cmpwi 4, {WRENCH_CLASS}
    bne aaw_out
    lbz 5, {A_SET}(31)
    cmplwi 5, {WRENCH_SETS} - 1
    ble aaw_row
    li 5, 0
aaw_row:
    slwi 5, 5, 2
    add 5, 5, 23
    addi 5, 5, {TUNE_WRENCH}        # r5 = its row: kind, every, joint, alpha
    lbz 6, 3(5)
    cmpwi 6, 0
    beq aaw_opaque
    stb 6, {MOBY_ALPHA}(3)
    li 7, 1
    stw 7, {FX_WRENCH_FADED}(28)
    b aaw_fx
aaw_opaque:
    lwz 7, {FX_WRENCH_FADED}(28)    # faded by us before: back to opaque once
    cmpwi 7, 0
    beq aaw_fx
    li 7, 0
    stw 7, {FX_WRENCH_FADED}(28)
    li 7, 0x80
    stb 7, {MOBY_ALPHA}(3)
aaw_fx:
    lbz 4, 0(5)
    cmpwi 4, {NONE}
    beq aaw_out
    lbz 6, 1(5)
    cmpwi 6, 0
    beq aaw_out
    lwz 7, {FX_TICK}(28)
    divwu 8, 7, 6
    mullw 8, 8, 6
    cmpw 8, 7
    bne aaw_out
    std 4, 0x70(1)
    lfs 4, {P_INV_1024}(29)         # its head: the grip (+0x10) and on past its bounding sphere's
    lfs 5, {P_WRENCH_HEAD}(29)      #   centre (+0, in 1/1024) as far again (the joints are all
    lfs 0, 0(3)                     #   at the grip; seen 2026-11-06)
    fmuls 0, 0, 4
    lfs 1, 0x10(3)
    fsubs 0, 0, 1
    fmadds 0, 0, 5, 1
    stfs 0, 0x78(1)
    lfs 0, 4(3)
    fmuls 0, 0, 4
    lfs 1, 0x14(3)
    fsubs 0, 0, 1
    fmadds 0, 0, 5, 1
    stfs 0, 0x7c(1)
    lfs 0, 8(3)
    fmuls 0, 0, 4
    lfs 1, 0x18(3)
    fsubs 0, 0, 1
    fmadds 0, 0, 5, 1
    stfs 0, 0x80(1)
    addi 3, 1, 0x78
    ld 4, 0x70(1)
    li 6, 1
    lfs 1, {P_PUFF_SPREAD}(29)
    bl ar_puffs
aaw_out:
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

aam_drop:                           # (r24 row, r26 slot): now and then a drop under the piece lies on the floor
    lbz 4, 6(24)
    cmpwi 4, {NONE}
    beqlr
    lbz 6, 7(24)
    cmpwi 6, 0
    beqlr
    lwz 7, {FX_TICK}(28)
    mulli 8, 26, 17
    add 7, 7, 8
    divwu 8, 7, 6
    mullw 8, 8, 6
    cmpw 8, 7
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 4, 0x70(1)
    lwz 3, 0x2080(27)
    addi 5, 23, {TUNE_JOINTS}
    lbzx 4, 5, 26
    addi 5, 1, 0x80
    bl {JOINT_POSITION}
    lfs 1, 0x88(27)                 # on the floor under it
    lfs 2, {TUNE_PRINT_UP}(23)
    fadds 1, 1, 2
    stfs 1, 0x88(1)
    addi 3, 1, 0x80
    ld 4, 0x70(1)
    lfs 1, {P_ONE}(29)
    lfs 2, {FX_FACE}(28)
    lfs 3, {FX_FACE} + 4(28)
    lfs 4, {P_ONE}(29)
    bl ar_flat
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

aam_one:                            # (r3 0 or 2: which of the row's two effects; r24 row, r26 slot)
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    add 5, 24, 3
    lbz 4, 0(5)                     # kind
    cmpwi 4, {NONE}
    beq aao_out
    lbz 6, 1(5)                     # every
    cmpwi 6, 0
    beq aao_out
    lwz 7, {FX_TICK}(28)
    mulli 8, 26, 3                  # each slot at its own frame
    add 7, 7, 8
    divwu 8, 7, 6
    mullw 8, 8, 6
    cmpw 8, 7
    bne aao_out
    std 4, 0x70(1)
    lwz 3, 0x2080(27)
    addi 5, 23, {TUNE_JOINTS}
    lbzx 4, 5, 26
    addi 5, 1, 0x78
    bl {JOINT_POSITION}
    addi 3, 1, 0x78
    ld 4, 0x70(1)
    li 6, 1
    lfs 1, {P_PUFF_SPREAD}(29)
    bl ar_puffs
aao_out:
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

aam_print:                          # (r26 0 left / 1 right foot, r24 its set's row): a footprint when it comes down
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xb0(1)
    lwz 3, {HERO_STATE_TYPE}(27)    # on the ground (not jumping, hovering, swimming, falling), moving
    cmpwi 3, 4
    beq aap_out
    cmpwi 3, 5
    beq aap_out
    cmpwi 3, 0x12
    beq aap_out
    lwz 3, 0x2084(27)
    cmpwi 3, 6
    beq aap_out
    lfs 1, {HERO_SPEED}(27)
    lfs 2, {TUNE_MOVING}(23)
    fcmpu 0, 1, 2
    ble aap_out
    lwz 3, 0x2080(27)
    addi 5, 23, {TUNE_JOINTS} + 4
    lbzx 4, 5, 26
    addi 5, 1, 0x80
    bl {JOINT_POSITION}
    lfs 1, 0x88(1)                  # the foot low
    lfs 2, 0x88(27)
    fsubs 1, 1, 2
    lfs 2, {TUNE_FOOT_LOW}(23)
    fcmpu 0, 1, 2
    bge aap_out
    slwi 5, 26, 4
    addi 5, 5, {FX_FEET}
    add 5, 5, 28                    # r5 = the foot's last print
    lwz 6, 8(5)
    cmpwi 6, 0
    beq aap_put
    lfs 1, 0x80(1)                  # a stride from it
    lfs 2, 0(5)
    fsubs 1, 1, 2
    lfs 2, 0x84(1)
    lfs 3, 4(5)
    fsubs 2, 2, 3
    fmuls 1, 1, 1
    fmadds 1, 2, 2, 1
    lfs 2, {TUNE_STRIDE2}(23)
    fcmpu 0, 1, 2
    blt aap_out
aap_put:
    lfs 1, 0x80(1)
    stfs 1, 0(5)
    lfs 1, 0x84(1)
    stfs 1, 4(5)
    li 6, 1
    stw 6, 8(5)
    lfs 1, 0x88(27)                 # on the ground under it
    lfs 2, {TUNE_PRINT_UP}(23)
    fadds 1, 1, 2
    stfs 1, 0x88(1)
    addi 3, 1, 0x80
    lbz 4, 4(24)
    lfs 1, {P_ONE}(29)
    lfs 2, {FX_FACE}(28)
    lfs 3, {FX_FACE} + 4(28)
    lfs 4, {P_ONE}(29)
    cmpwi 26, 0
    bne aap_side
    fneg 4, 4
aap_side:
    bl ar_flat
    lbz 3, 5(24)                    # a burning one: kept a while for its flames
    cmpwi 3, 0
    beq aap_out
    addi 3, 1, 0x80
    li 4, {PRINT_BURN}
    bl ar_burn_spot
aap_out:
    addi 1, 1, 0xb0
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_burn_spot:                       # (r3 place vec4, r4 frames): flames there a while (FX_PRINTS); leaf
    addi 5, 28, {FX_PRINTS}
    li 6, {PRINT_SLOTS}
abs_find:
    lwz 7, 0xc(5)
    cmpwi 7, 0
    ble abs_keep
    addi 5, 5, 0x10
    addic. 6, 6, -1
    bne abs_find
    blr
abs_keep:
    lwz 7, 0(3)
    stw 7, 0(5)
    lwz 7, 4(3)
    stw 7, 4(5)
    lwz 7, 8(3)
    stw 7, 8(5)
    stw 4, 0xc(5)
    blr

# ar_burst (r3 place vec4, r4 kind, r6 count, f1 speed out, f2 speed up): a burst of the kind flying
#   out every way (crystals shattering, goo flung)
ar_burst:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xe0(1)
    std 31, 0xa8(1)
    std 30, 0xb0(1)
    std 26, 0xb8(1)
    stfd 31, 0xc0(1)
    stfd 30, 0xc8(1)
    stfd 29, 0xd0(1)
    mr 31, 3
    mr 30, 6
    mr 26, 4
    fmr 31, 1
    fmr 30, 2
abu_next:
    cmpwi 30, 0
    ble abu_out
    bl ar_rand
    lfs 0, {P_TWO_PI}(29)
    fmuls 29, 1, 0                  # f29 = its way
    bl ar_rand                      # how fast: half to all of it
    lfs 0, {P_HALF}(29)
    fmuls 1, 1, 0
    fadds 1, 1, 0
    fmuls 0, 1, 31
    stfs 0, 0x98(1)
    fmuls 0, 1, 30                  # up, plus the kind's rise
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    slwi 4, 26, 5
    add 5, 5, 4
    lfs 1, 0xc(5)
    fadds 0, 0, 1
    stfs 0, 0x98 + 8(1)
    lfs 0, {P_ZERO}(29)
    stfs 0, 0x98 + 12(1)
    fmr 1, 29
    bl {COS}
    lfs 0, 0x98(1)
    fmuls 0, 0, 1
    stfs 0, 0x90(1)
    fmr 1, 29
    bl {SIN}
    lfs 0, 0x98(1)
    fmuls 0, 0, 1
    stfs 0, 0x94(1)
    lfs 0, 0x98 + 8(1)
    stfs 0, 0x98(1)
    lfs 0, {P_ZERO}(29)
    stfs 0, 0x9c(1)
    mr 3, 31
    mr 4, 26
    addi 5, 1, 0x90
    lfs 1, {P_PUFF_SPREAD}(29)
    bl ar_emit
    addi 30, 30, -1
    b abu_next
abu_out:
    ld 31, 0xa8(1)
    ld 30, 0xb0(1)
    ld 26, 0xb8(1)
    lfd 31, 0xc0(1)
    lfd 30, 0xc8(1)
    lfd 29, 0xd0(1)
    addi 1, 1, 0xe0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_wave (r3 centre vec4, r4 kind, r6 count, f1 from radius, f2 speed out): a wave of the kind racing
#   out on a circle (Electroshock's)
ar_wave:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xe0(1)
    std 31, 0xa8(1)
    std 30, 0xb0(1)
    std 26, 0xb8(1)
    std 25, 0xd8(1)
    stfd 31, 0xc0(1)
    stfd 30, 0xc8(1)
    stfd 29, 0xd0(1)
    mr 31, 3
    mr 25, 6
    mr 26, 4
    fmr 31, 1
    fmr 30, 2
    li 30, 0
awv_next:
    cmpw 30, 25
    bge awv_out
    mr 3, 30                        # its way: its share of the circle
    bl {INT_TO_FLOAT}
    fmr 29, 1
    mr 3, 25
    bl {INT_TO_FLOAT}
    fdivs 29, 29, 1
    lfs 0, {P_TWO_PI}(29)
    fmuls 29, 29, 0
    fmr 1, 29
    bl {COS}
    lfs 0, 0(31)
    fmadds 0, 1, 31, 0
    stfs 0, 0x80(1)
    fmuls 0, 1, 30
    stfs 0, 0x90(1)
    fmr 1, 29
    bl {SIN}
    lfs 0, 4(31)
    fmadds 0, 1, 31, 0
    stfs 0, 0x84(1)
    fmuls 0, 1, 30
    stfs 0, 0x94(1)
    lfs 0, 8(31)
    stfs 0, 0x88(1)
    stfs 0, 0x8c(1)
    lfs 0, {P_ZERO}(29)
    stfs 0, 0x98(1)
    stfs 0, 0x9c(1)
    lis 5, {TUNE_HA}                # a flat kind (the curtain): standing, half its height up
    addi 5, 5, {TUNE_LO}
    slwi 4, 26, 5
    lbzx 5, 5, 4
    cmplwi 5, {FLAT_FIRST} + 1
    blt awv_emit
    lfs 0, {P_CURTAIN_H}(29)
    lfs 1, 0x88(1)
    fadds 1, 1, 0
    stfs 1, 0x88(1)
awv_emit:
    addi 3, 1, 0x80
    mr 4, 26
    addi 5, 1, 0x90
    lfs 1, {P_ZERO}(29)
    bl ar_emit
    cmpwi 3, 0
    beq awv_more
    lbz 4, 2(3)
    addi 4, 4, -{PTEX_FIRST} - {FLAT_FIRST}
    cmplwi 4, {FX_FLAT}
    bge awv_more
    stw 3, 0xa0(1)                  # its axes: right along the circle, as wide as its share of it
    mr 3, 25                        #   (and some overlap), growing as the circle does; forward
    bl {INT_TO_FLOAT}               #   straight down (the texture's top row, the white edge, on
    lfs 0, {P_CURTAIN_W}(29)        #   the ground), not grown
    fdivs 0, 0, 1
    fmuls 0, 0, 31
    stfs 0, 0x9c(1)                 # half its width: pi r / n
    fmr 1, 29
    bl {SIN}
    lfs 0, 0x9c(1)
    fmuls 1, 1, 0
    fneg 1, 1
    stfs 1, 0x90(1)
    fmr 1, 29
    bl {COS}
    lfs 0, 0x9c(1)
    fmuls 1, 1, 0
    stfs 1, 0x94(1)
    lwz 3, 0xa0(1)
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    lwz 4, {A_BASE}(4)
    lis 5, {PARTICLES_HA}
    lwz 5, {PARTICLES_LO}(5)
    subf 5, 5, 3
    srwi 5, 5, 6
    andi. 5, 5, {FLAT_SLOTS} - 1
    slwi 5, 5, 5
    add 5, 5, 4
    addis 5, 5, {B_FLAT_HI}
    lfs 0, {P_ZERO}(29)
    stfs 0, 0(5)
    stfs 0, 4(5)
    lfs 0, 0x90(1)
    stfs 0, 8(5)
    lfs 0, 0x94(1)
    stfs 0, 0xc(5)
    lfs 0, {P_ONE}(29)
    stfs 0, 0x10(5)
    fdivs 0, 30, 31                 # grown as the circle: speed / radius a frame
    stfs 0, 0x14(5)
    lfs 0, {P_CURTAIN_H}(29)
    fneg 0, 0
    stfs 0, 0x18(5)
awv_more:
    addi 30, 30, 1
    b awv_next
awv_out:
    ld 31, 0xa8(1)
    ld 30, 0xb0(1)
    ld 26, 0xb8(1)
    ld 25, 0xd8(1)
    lfd 31, 0xc0(1)
    lfd 30, 0xc8(1)
    lfd 29, 0xd0(1)
    addi 1, 1, 0xe0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_splats (r3 centre vec4, r4 flat kind, r6 count, f1 nearest, f2 furthest, r5 frames to burn, 0 none):
#   splats on the ground about it at random, burning a while if asked (Wildburst's burning sludge)
ar_splats:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xe0(1)
    std 31, 0xa8(1)
    std 30, 0xb0(1)
    std 26, 0xb8(1)
    std 25, 0xd8(1)
    stfd 31, 0xc0(1)
    stfd 30, 0xc8(1)
    stfd 29, 0xd0(1)
    mr 31, 3
    mr 30, 6
    mr 26, 4
    mr 25, 5
    fmr 31, 1
    fsubs 30, 2, 1                  # f30 = the spread of distances
asp_next:
    cmpwi 30, 0
    ble asp_out
    bl ar_rand
    lfs 0, {P_TWO_PI}(29)
    fmuls 29, 1, 0                  # f29 = its way
    bl ar_rand
    fmadds 0, 1, 30, 31
    stfs 0, 0x98(1)                 # how far
    fmr 1, 29
    bl {COS}
    lfs 0, 0x98(1)
    lfs 2, 0(31)
    fmadds 0, 1, 0, 2
    stfs 0, 0x80(1)
    fmr 1, 29
    bl {SIN}
    lfs 0, 0x98(1)
    lfs 2, 4(31)
    fmadds 0, 1, 0, 2
    stfs 0, 0x84(1)
    lfs 0, 8(31)
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lfs 1, {TUNE_PRINT_UP}(5)
    fadds 0, 0, 1
    stfs 0, 0x88(1)
    stfs 0, 0x8c(1)
    bl ar_rand                      # a size of its own
    lfs 0, {P_SHARD_SIZE_VAR}(29)
    lfs 2, {P_SHARD_SIZE_MIN}(29)
    fmadds 1, 1, 0, 2
    stfs 1, 0x9c(1)
    fmr 1, 29                       # turned its way
    bl {COS}
    stfs 1, 0x98(1)
    fmr 1, 29
    bl {SIN}
    fmr 3, 1
    lfs 2, 0x98(1)
    lfs 1, 0x9c(1)
    lfs 4, {P_ONE}(29)
    addi 3, 1, 0x80
    mr 4, 26
    bl ar_flat
    cmpwi 25, 0
    beq asp_more
    addi 3, 1, 0x80
    mr 4, 25
    bl ar_burn_spot
asp_more:
    addi 30, 30, -1
    b asp_next
asp_out:
    ld 31, 0xa8(1)
    ld 30, 0xb0(1)
    ld 26, 0xb8(1)
    ld 25, 0xd8(1)
    lfd 31, 0xc0(1)
    lfd 30, 0xc8(1)
    lfd 29, 0xd0(1)
    addi 1, 1, 0xe0
    ld 0, 0x10(1)
    mtlr 0
    blr

aam_burning:                        # the burning prints' flames
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    std 26, 0x70(1)
    std 25, 0x78(1)
    addi 26, 28, {FX_PRINTS}
    li 25, {PRINT_SLOTS}
aab_next:
    lwz 4, 0xc(26)
    cmpwi 4, 0
    ble aab_more
    addi 4, 4, -1
    stw 4, 0xc(26)
    li 5, {PRINT_FLAME_EVERY}
    divwu 6, 4, 5
    mullw 6, 6, 5
    cmpw 6, 4
    bne aab_more
    mr 3, 26""" + kind(4, "PRINT_FLAME") + """
    li 6, 1
    lfs 1, {TUNE_FLAME_SPREAD}(23)
    bl ar_puffs
aab_more:
    addi 26, 26, 0x10
    addic. 25, 25, -1
    bne aab_next
    ld 26, 0x70(1)
    ld 25, 0x78(1)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr
""")
    return "".join(out)


PRINT_SLOTS = 24
