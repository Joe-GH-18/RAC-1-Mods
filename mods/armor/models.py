"""Size Matters' own models for the powers (smdata.FX_MODELS, from the player's disc image):

  SHARD1, SHARD2  the Crystallix crystals (Size Matters' CrystalGroundShard): the hyper-strike's
                  field of crystals; the Shock Crystal's formation, which stays until an enemy
                  comes into it and shatters it
  ICE             Size Matters' HyperboreanIce01 (its MobyIce): ice about a frozen enemy
                  (Hyperborean, Ice II), and the Ice II wall about Ratchet
  DECOY           the hologram Ratchet (RatchetDecoyInner/Outer, its ChameleonDecoy): no longer
                  shown (2026-11-06: one still pose trailing him, unlike the footage); Chameleon's
                  silhouettes are glows at his joints now (ar_decoy)
  STORM           the Shock Crystal's violet crystal (CrystalGroundShard1 with StormCrystal.gim)
  ICE2            Size Matters' HyperboreanIce02: the Ice II wall's other pillar
  BUBBLE          Size Matters' NapalmBubble: Wildburst's bubble, swelling until it bursts
  BEACON          Size Matters' TripleWaveBeacon: the device the Triple Wave strike plants

Each is a model of RC1's simplest kind (no bones, smdata._fx_model; level 1's class 0x9c is laid
out so), copied with the armor into the memory taken from the main heap once per boot (B_MODELS),
fixed up by the game (MODEL_FIXUP) and its groups pointed at texture entries of the mod's own
(B_MTEX_ENTRIES, pixels in the graphics heap). A moby shows one by being created as a backpack
Clank (CARRIER, in every level, no update of its own; as Golden Clank's parts) and given the model;
the moby loop draws it (its skip bit cleared) and the mod places, turns (euler +0x48), scales
(+0x2c) and fades (+0x23) it every frame from a slot of FX_MOBS (MOB_*): it grows in over the
kind's first frames and shrinks (or fades, for the decoy) over its last, then it is deleted.
What each kind looks like is a row of TUNE_MODELS (writable, for tuning live): size, alpha, grow
and end frames, fade.
"""
import math
import struct

from ..game import *  # noqa: F401,F403

MODEL_KINDS = ("SHARD1", "SHARD2", "ICE", "DECOY", "STORM", "ICE2", "BUBBLE", "BEACON")
SHARD1, SHARD2, ICE, DECOY, STORM, ICE2, BUBBLE, BEACON = range(8)
CARRIER = 0x259                    # backpack Clank: in every level, no update of its own
MOBY_DELETE = 0xEFB38              # (r3 moby)
FRAME_POINTERS = 0xEF74C           # (r3 moby): +0x68/+0x6c from the animation fields +0x50..+0x53
CLASS_INFO = 0x71D1F0              # model +0x2c of the game's models
MOB_DRAW_DISTANCE = 0x2000
SKIP_UPDATE = 0x2                  # moby +0x34: left out of the moby loop's list
MOBY_EULER_Z = 0x48
MOBY_TILT = 0x44                   # euler y, the pitch: the game builds the rows as turn * y * x and a
                                   # moby's x is ahead, so a positive pitch leans its top out the way it is turned
MOBY_LIGHT = 0x38

# The slots (FX_MOBS in the powers' FX block, effects.py):
MOB_SLOTS, MOB_SIZE = 48, 0x40
MOB_MOBY, MOB_MODEL, MOB_LEFT, MOB_AGE, MOB_PLACE, MOB_YAW, MOB_SIZE_F, MOB_KIND, MOB_OWNER = (
    0x0, 0x4, 0x8, 0xC, 0x10, 0x1C, 0x20, 0x24, 0x28)
MOB_TILT, MOB_VEL = 0x2C, 0x30
MOB_ARMED = 0x3C                   # byte: a crystal can be run into (he has been clear of it since it grew)

# TUNE_MODELS: per kind {f32 size (moby scale at full size), u8 alpha (0x80 opaque), u8 frames to
# grow in, u8 frames to go, u8 1 = fade out instead of shrinking, u8 burst kind (sfx.KINDS, 0xff
# none), u8 burst count, u16 1 = the burst is flat (lies on the floor), u32 light (00BBGGRR, 0 = the level's)}
DECOY_LIGHT = 0x00B070FF           # pink-orange, as the sparkling decoy in Size Matters' footage
# Lights (seen in game 2026-11-06): with the level's own light the crystals were dark navy and the
# Shock Crystal near black; Size Matters' glow cyan-white and violet-white, its bubble lime
CRYSTAL_LIGHT, STORM_LIGHT, ICE_LIGHT, BUBBLE_LIGHT = 0x00FFFFE8, 0x00FF90F0, 0x00FFE0C0, 0x0040FFA0
# The Crystallix crystals shatter into blue flakes lying on the floor about him for a second (Size
# Matters' footage, 2026-11-07 look: no spray rising; FLAKES are flat, so the burst is ar_splats)
MODEL_LOOK = {SHARD1: (1.0, 0x80, 5, 2, 0, "FLAKES", 4, CRYSTAL_LIGHT), SHARD2: (1.0, 0x80, 5, 2, 0, "FLAKES", 4, CRYSTAL_LIGHT),
              ICE: (1.0, 0x70, 6, 2, 0, "MIST", 2, ICE_LIGHT), DECOY: (1.0, 0x30, 4, 18, 1, None, 0, DECOY_LIGHT),
              STORM: (1.0, 0x80, 10, 2, 0, "STORM_DEBRIS", 10, STORM_LIGHT), ICE2: (1.0, 0x70, 6, 2, 0, "MIST", 2, ICE_LIGHT),
              BUBBLE: (1.0, 0x68, 80, 1, 0, None, 0, BUBBLE_LIGHT), BEACON: (1.0, 0x80, 6, 10, 0, None, 0, 0)}
MODEL_ROW = 0x10

# What the powers make of them (sizes: moby scale; at 1 a crystal is 0.75 tall, an ice pillar 3.7,
# the bubble a dome of radius 1.06, the beacon 0.17, all in RC1 units):
# the Crystallix strike: SHARD_COUNT clusters close about him (SHARD_RADIUS, each a little nearer or
# further, SHARD_JITTER), leaning out by SHARD_TILT, sized SHARD_SIZE (times 0.7 .. 1.3), standing
# SHARD_FRAMES (each a little later than the one before), then they shatter into debris (Size
# Matters' footage: 6 to 8 cyan clusters about him, gone in a second in a spray of blue debris)
SHARD_COUNT, SHARD_RADIUS, SHARD_JITTER, SHARD_SIZE, SHARD_FRAMES, SHARD_STAGGER, SHARD_TILT = 8, 1.15, 0.5, 1.8, 80, 2, 0.45
# the Shock Crystal: one tall violet crystal (STORM) where the wrench comes down
FORMATION = (((0.0, 0.0), STORM, 2.4), ((0.18, 0.1), STORM, 1.3))
FORMATION_AHEAD = 1.4              # its centre ahead of him: where the wrench comes down
# ice about a frozen enemy: CAGE_COUNT pieces about it at CAGE_OUT times its radius, sized CAGE_SIZE
# times its radius (moby +0xc, the bounding sphere's, in 1/1024)
CAGE_COUNT, CAGE_OUT, CAGE_SIZE = 4, 0.35, 0.5
# the Ice II wall: WALL_COUNT pillars (ICE and ICE2 by turns) on a circle of WALL_RADIUS about him,
# WALL_SIZE (times 0.7 .. 1.3), WALL_FRAMES, then they shatter (the footage: a dense ring of tall
# pillars about him for some 3.5 s, then frost)
WALL_COUNT, WALL_RADIUS, WALL_SIZE, WALL_FRAMES = 16, 1.6, 0.6, 210
# the old decoy model's numbers (not shown any more; FX_TRAIL_N is the silhouettes' frame count now)
DECOY_LAG, DECOY_SIZE, DECOY_KEEP = 24, 1.0, 20
# Chameleon's silhouettes (ar_decoy): every GHOST_EVERY frames while he moves, the first GHOST_FIRST
# frames after he starts; GHOST_GLOWS glows a joint
GHOST_EVERY, GHOST_FIRST, GHOST_GLOWS = 66, 12, 2
TRAIL_LEN = 32                     # (a power of two)
TRAIL_CLEAR = 32 - TRAIL_LEN.bit_length() + 1   # clrlwi: the index modulo TRAIL_LEN
CAGE_DIR_STEP = 12 // CAGE_COUNT * 8            # (P_DIRS: 12 directions of 8 bytes)
# Wildburst's bubble and the Triple Wave beacon: their sizes
BUBBLE_SIZE, BEACON_SIZE = 0.8, 1.8
# the Shardblast: HAIL_COUNT shards fly out from his middle (HAIL_UP over his feet), HAIL_SPEED a
# frame for HAIL_FRAMES, lying flat (tilt HAIL_TILT) pointing their way, HAIL_SIZE
HAIL_COUNT, HAIL_SPEED, HAIL_FRAMES, HAIL_UP, HAIL_TILT, HAIL_SIZE, HAIL_START = 16, 0.16, 54, 0.7, 1.5708, 0.7, 0.5
HAIL_REACH, HAIL_DAMAGE = 0.9, 3.0
HAIL_TAG = 0x5A11
# Running into a standing crystal or ice piece (Crystallix, Shock Crystal, Ice II wall, ice about a
# frozen enemy) shatters it (the user, 2026-11-08: "all crystals should break when ratchet runs
# through them", the ice "the same way"): within TOUCH_BODY + its kind's TOUCH_WIDE x its size across
# and below TOUCH_TALL x its size (at size 1 a crystal is 0.22 wide and 0.75 tall, an ice pillar up
# to 0.89 wide and 3.7 tall); only once he has been clear of it, as they grow up about him. An Ice II
# pillar goes alone. The Shock Crystal does not break (the user: "only the shock crystal should not
# break, but has collision"): he is put back on its edge every frame (hero +0x80 and his moby's place);
# enemies still shatter it (zones_code).
TOUCH_BODY, TOUCH_LOW, TOUCH_MIN = 0.4, -1.0, 0.01
TOUCH_WIDE = {SHARD1: 0.22, SHARD2: 0.22, STORM: 0.22, ICE: 0.7, ICE2: 0.7}     # 0: not to be run into
TOUCH_TALL = {SHARD1: 0.75, SHARD2: 0.8, STORM: 0.75, ICE: 3.7, ICE2: 3.7}


def models_tune(kind_of, flat=()):
    """kind_of: sfx.KIND (name -> index); flat: the flat kinds' names (their burst lies on the floor)."""
    out = bytearray()
    for k in range(len(MODEL_KINDS)):
        size, alpha, grow, end, fade, burst, count, light = MODEL_LOOK[k]
        out += struct.pack(">fBBBBBBHI", size, alpha, grow, end, fade, kind_of[burst] if burst else 0xFF, count,
                           1 if burst in flat else 0, light)
    return bytes(out)


def models_pool():
    return dict(SHARD_RADIUS=SHARD_RADIUS, SHARD_JITTER=SHARD_JITTER, SHARD_SIZE=SHARD_SIZE,
                SHARD_SIZE_VAR=0.6, SHARD_SIZE_MIN=0.7, TWO_PI=2 * math.pi, INV_65536=1.0 / 65536,
                CAGE_OUT=CAGE_OUT, CAGE_SIZE=CAGE_SIZE, INV_1024=1.0 / 1024,
                WALL_RADIUS=WALL_RADIUS, WALL_SIZE=WALL_SIZE, DECOY_SIZE=DECOY_SIZE, HALF=0.5,
                SHARD_STEP=2 * math.pi / SHARD_COUNT, FORMATION_AHEAD=FORMATION_AHEAD, SHARD_TURN=0.5,
                WALL_STEP=2 * math.pi / WALL_COUNT, SHARD_TILT=SHARD_TILT, WALL_TILT=0.25,
                BUBBLE_SIZE=BUBBLE_SIZE, BEACON_SIZE=BEACON_SIZE, HAIL_STEP=2 * math.pi / HAIL_COUNT,
                HAIL_SPEED=HAIL_SPEED, HAIL_UP=HAIL_UP, HAIL_TILT=HAIL_TILT, HAIL_SIZE=HAIL_SIZE, HAIL_START=HAIL_START,
                HAIL_REACH=HAIL_REACH, HAIL_DAMAGE=HAIL_DAMAGE, TOUCH_BODY=TOUCH_BODY, TOUCH_LOW=TOUCH_LOW, TOUCH_MIN=TOUCH_MIN,
                TOUCH=tuple(v for k in range(len(MODEL_KINDS)) for v in (TOUCH_WIDE.get(k, 0.0), TOUCH_TALL.get(k, 0.0))), DECOY_SPREAD=0.35, DECOY_HIGH=1.3,
                FORMATION=tuple(v for (dx, dy), _k, s in FORMATION for v in (dx, dy, s)))


def install_models_code(groups):
    """armor_models_install (r30 the block, r27 the pixels; from armor_install): the models copied,
    fixed up and pointed at their textures. groups: per model, its groups' textures (indices into
    smdata.FX_MODEL_TEXTURES)."""
    out = ["""
armor_models_install:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    lis 3, {MTEX_AT_HI}             # the textures' pixels behind the effects'
    ori 3, 3, {MTEX_AT_LO}
    add 3, 27, 3
    lis 4, {FXM_PIXELS_HA}
    addi 4, 4, {FXM_PIXELS_LO}
    lis 5, {MPIX_BYTES_HI}
    ori 5, 5, {MPIX_BYTES_LO}
    bl {COPY}
    lis 3, {B_MODELS_HI}            # the models
    ori 3, 3, {B_MODELS_LO}
    add 3, 30, 3
    lis 4, {FXM_MODELS_HA}
    addi 4, 4, {FXM_MODELS_LO}
    lis 5, {MODELS_BYTES_HI}
    ori 5, 5, {MODELS_BYTES_LO}
    bl {COPY}"""]
    for k, textures in enumerate(groups):
        out.append(f"""
    lis 31, {{B_MODEL{k}_HI}}
    ori 31, 31, {{B_MODEL{k}_LO}}
    add 31, 30, 31                  # model {MODEL_KINDS[k]}
    mr 3, 31
    li 4, 0
    li 5, 0
    li 6, {CARRIER}
    bl {{MODEL_FIXUP}}
    lis 3, {CLASS_INFO >> 16}
    ori 3, 3, {CLASS_INFO & 0xFFFF}
    stw 3, 0x2c(31)
    lwz 3, 0(31)
    lwz 3, 8(3)                     # its groups""")
        for g, t in enumerate(textures):
            out.append(f"""
    lis 4, {{B_MTEX_ENTRIES_HI}}
    ori 4, 4, {{B_MTEX_ENTRIES_LO}} + {0x24 * t}
    add 4, 30, 4
    stw 4, {0x10 * g}(3)""")
    out.append("""
    ld 31, 0x70(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr
""")
    return "".join(out)


def models_code():
    """The slots' routines, run from armor_powers (r31 STATE, r30 set, r29 pool, r28 FX block, r27 hero)."""
    return """
# ar_rand -> f1 in [0, 1) (FX_RAND, a linear congruential generator); r3, r4
ar_rand:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    lwz 3, {FX_RAND}(28)
    lis 4, 0x41c6
    ori 4, 4, 0x4e6d
    mullw 3, 3, 4
    addi 3, 3, 12345
    stw 3, {FX_RAND}(28)
    srwi 3, 3, 16
    bl {INT_TO_FLOAT}
    lfs 0, {P_INV_65536}(29)
    fmuls 1, 1, 0
    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_model_add (r3 place vec4, r4 kind, r5 frames, r6 owner, f1 size, f2 yaw) -> r3 the slot, 0 = none
ar_model_add:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xb0(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    std 26, 0x80(1)
    std 25, 0x88(1)
    std 24, 0x90(1)
    stfd 31, 0x98(1)
    stfd 30, 0xa0(1)
    mr 26, 3
    mr 25, 4
    mr 24, 5
    std 6, 0xa8(1)
    fmr 31, 1
    fmr 30, 2
    addi 31, 28, {FX_MOBS}          # a free slot
    li 3, {MOB_SLOTS}
    mtctr 3
ama_find:
    lwz 3, {MOB_MOBY}(31)
    cmpwi 3, 0
    beq ama_free
    addi 31, 31, {MOB_SIZE}
    bdnz ama_find
    b ama_none
ama_free:
    lis 3, {CLASS_SLOT_MAP_HA}      # the carrier's model slot in this level
    addi 3, 3, {CLASS_SLOT_MAP_LO}
    lbz 3, {CARRIER}(3)
    cmplwi 3, {MODEL_SLOTS}
    bge ama_none
    slwi 3, 3, 2
    lis 4, {MODEL_TABLE_HA}
    addi 4, 4, {MODEL_TABLE_LO}
    lwzx 3, 4, 3
    cmpwi 3, 0
    beq ama_none
    li 3, {CARRIER}
    bl {SPAWN}
    mr. 30, 3
    beq ama_none
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    lwz 3, {A_BASE}(3)
    slwi 4, 25, 2
    lis 5, {POOL_HA}
    addi 5, 5, {POOL_LO}
    addi 5, 5, {P_MODEL_OFFSETS}
    lwzx 4, 5, 4
    add 3, 3, 4                     # the model
    stw 3, 0x24(30)
    stw 3, {MOB_MODEL}(31)
    stw 30, {MOB_MOBY}(31)
    li 3, 0xff                      # updated at any distance, drawn, and in the moby loop's list
    stb 3, 0x30(30)
    li 3, 1
    stb 3, 0x31(30)
    li 3, {MOB_DRAW_DISTANCE}
    sth 3, 0x32(30)
    lhz 3, 0x34(30)
    li 4, -{SKIP_UPDATE} - 1
    and 3, 3, 4
    sth 3, 0x34(30)
    li 3, 0
    stw 3, 0x50(30)                 # its one still frame
    stw 3, {MOB_AGE}(31)
    stw 24, {MOB_LEFT}(31)
    stb 25, {MOB_KIND}(31)
    ld 6, 0xa8(1)
    stw 6, {MOB_OWNER}(31)
    lwz 3, 0(26)
    stw 3, {MOB_PLACE}(31)
    lwz 3, 4(26)
    stw 3, {MOB_PLACE} + 4(31)
    lwz 3, 8(26)
    stw 3, {MOB_PLACE} + 8(31)
    stfs 30, {MOB_YAW}(31)
    stfs 31, {MOB_SIZE_F}(31)
    lfs 0, {P_ZERO}(29)             # no tilt, standing still (the caller may set them)
    stfs 0, {MOB_TILT}(31)
    stfs 0, {MOB_VEL}(31)
    stfs 0, {MOB_VEL} + 4(31)
    stfs 0, {MOB_VEL} + 8(31)
    li 3, 0
    stb 3, {MOB_ARMED}(31)
    stfs 0, 0x2c(30)                # nothing to see before its first placing
    mr 3, 30
    bl {FRAME_POINTERS}
    mr 3, 31
    b ama_out
ama_none:
    li 3, 0
ama_out:
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    ld 26, 0x80(1)
    ld 25, 0x88(1)
    ld 24, 0x90(1)
    lfd 31, 0x98(1)
    lfd 30, 0xa0(1)
    addi 1, 1, 0xb0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_models_end (r3 owner): its models go now (their last frames)
ar_models_end:
    addi 5, 28, {FX_MOBS}
    li 6, {MOB_SLOTS}
    mtctr 6
amn_next:
    lwz 6, {MOB_MOBY}(5)
    cmpwi 6, 0
    beq amn_more
    lwz 6, {MOB_OWNER}(5)
    cmplw 6, 3
    bne amn_more
    lbz 7, {MOB_KIND}(5)            # its kind's frames to go
    slwi 7, 7, 4
    lis 8, {TUNE_HA}
    addi 8, 8, {TUNE_LO} + {TUNE_MODELS} + 6
    lbzx 7, 8, 7
    lwz 6, {MOB_LEFT}(5)
    cmpw 6, 7
    ble amn_more
    stw 7, {MOB_LEFT}(5)
amn_more:
    addi 5, 5, {MOB_SIZE}
    bdnz amn_next
    blr

# ar_models: every frame, each slot placed, grown, shrunk or faded, and deleted at its end
ar_models:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xd0(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    std 26, 0x80(1)
    stfd 31, 0x88(1)
    stfd 30, 0x90(1)
    addi 31, 28, {FX_MOBS}
    li 26, {MOB_SLOTS}
amo_next:
    lwz 30, {MOB_MOBY}(31)
    cmpwi 30, 0
    beq amo_more
    lwz 3, 0x24(30)                 # still ours? (a level load frees them all; B_FX is cleared then)
    lwz 4, {MOB_MODEL}(31)
    cmplw 3, 4
    bne amo_drop
    lwz 3, {MOB_LEFT}(31)
    addi 3, 3, -1
    stw 3, {MOB_LEFT}(31)
    cmpwi 3, 0
    ble amo_delete
    lwz 4, {MOB_AGE}(31)
    addi 4, 4, 1
    stw 4, {MOB_AGE}(31)
    lbz 5, {MOB_KIND}(31)           # its look
    slwi 5, 5, 4
    lis 6, {TUNE_HA}
    addi 6, 6, {TUNE_LO} + {TUNE_MODELS}
    add 6, 6, 5                     # r6 = the row (kept in 0x98(1))
    std 6, 0x98(1)
    lfs 31, {P_ONE}(29)             # f31 = how much of it there is: min(1, age / grow, left / end)
    lbz 5, 5(6)
    cmpw 4, 5
    bge amo_grown
    mr 3, 4
    bl {INT_TO_FLOAT}
    fmr 30, 1
    ld 6, 0x98(1)
    lbz 3, 5(6)
    bl {INT_TO_FLOAT}
    fdivs 31, 30, 1
amo_grown:
    ld 6, 0x98(1)
    lwz 3, {MOB_LEFT}(31)
    lbz 5, 6(6)
    cmpw 3, 5
    bge amo_look
    bl {INT_TO_FLOAT}
    fmr 30, 1
    ld 6, 0x98(1)
    lbz 3, 6(6)
    bl {INT_TO_FLOAT}
    fdivs 1, 30, 1
    fcmpu 0, 1, 31
    bge amo_look
    fmr 31, 1
amo_look:
    ld 6, 0x98(1)
    lfs 0, 0(6)                     # size: the slot's times the kind's
    lfs 1, {MOB_SIZE_F}(31)
    fmuls 0, 0, 1
    lbz 3, 7(6)
    cmpwi 3, 0
    bne amo_fade
    fmuls 0, 0, 31                  # grows and shrinks
    lbz 3, 4(6)
    b amo_put
amo_fade:
    stfs 0, 0xa0(1)                 # fades
    lbz 3, 4(6)
    bl {INT_TO_FLOAT}
    fmuls 1, 1, 31
    fctiwz 1, 1
    stfd 1, 0xa8(1)
    lwz 3, 0xac(1)
    lfs 0, 0xa0(1)
amo_put:
    stb 3, 0x23(30)
    stfs 0, 0x2c(30)
    lfs 0, {MOB_PLACE}(31)          # on by its velocity
    lfs 1, {MOB_VEL}(31)
    fadds 0, 0, 1
    stfs 0, {MOB_PLACE}(31)
    lfs 0, {MOB_PLACE} + 4(31)
    lfs 1, {MOB_VEL} + 4(31)
    fadds 0, 0, 1
    stfs 0, {MOB_PLACE} + 4(31)
    lfs 0, {MOB_PLACE} + 8(31)
    lfs 1, {MOB_VEL} + 8(31)
    fadds 0, 0, 1
    stfs 0, {MOB_PLACE} + 8(31)
    lfs 0, {MOB_TILT}(31)
    stfs 0, {MOBY_TILT}(30)
    lwz 3, {MOB_PLACE}(31)
    stw 3, 0x10(30)
    lwz 3, {MOB_PLACE} + 4(31)
    stw 3, 0x14(30)
    lwz 3, {MOB_PLACE} + 8(31)
    stw 3, 0x18(30)
    lfs 0, {MOB_YAW}(31)
    stfs 0, {MOBY_EULER_Z}(30)
    b amo_more
amo_delete:
    lbz 5, {MOB_KIND}(31)           # a kind that shatters: its burst
    slwi 5, 5, 4
    lis 6, {TUNE_HA}
    addi 6, 6, {TUNE_LO} + {TUNE_MODELS}
    add 6, 6, 5
    lbz 4, 8(6)
    cmpwi 4, {NONE}
    beq amo_gone
    lhz 5, 10(6)                    # flat: bits lying on the floor about it (ar_splats)
    lbz 6, 9(6)
    cmpwi 5, 0
    bne amo_flakes
    addi 3, 31, {MOB_PLACE}
    lfs 1, {P_BURST_SPEED}(29)
    lfs 2, {P_BURST_UP}(29)
    bl ar_burst
    b amo_gone
amo_flakes:
    lfs 0, {MOB_PLACE}(31)          # on the ground under him (a flying shard's too)
    stfs 0, 0xa0(1)
    lfs 0, {MOB_PLACE} + 4(31)
    stfs 0, 0xa4(1)
    lfs 0, {FX_FOOT} + 8(28)
    stfs 0, 0xa8(1)
    stfs 0, 0xac(1)
    addi 3, 1, 0xa0
    li 5, 0
    lfs 1, {P_FLAKE_NEAR}(29)
    lfs 2, {P_FLAKE_FAR}(29)
    bl ar_splats
amo_gone:
    mr 3, 30
    bl {MOBY_DELETE}
amo_drop:
    li 3, 0
    stw 3, {MOB_MOBY}(31)
amo_more:
    addi 31, 31, {MOB_SIZE}
    addic. 26, 26, -1
    bne amo_next
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    ld 26, 0x80(1)
    lfd 31, 0x88(1)
    lfd 30, 0x90(1)
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr
"""


def models_powers_code():
    """The powers' models (from effects.py, in armor_powers: r31 STATE, r30 set, r29 pool, r28 FX
    block, r27 hero)."""
    formation = []
    for i, ((_dx, _dy), kind, _s) in enumerate(FORMATION):
        formation.append(f"""
    lfs 1, {{P_FORMATION}} + {12 * i}(29)
    lfs 0, 0(31)
    fadds 0, 0, 1
    stfs 0, 0x80(1)
    lfs 1, {{P_FORMATION}} + {12 * i + 4}(29)
    lfs 0, 4(31)
    fadds 0, 0, 1
    stfs 0, 0x84(1)
    lfs 0, 8(31)
    stfs 0, 0x88(1)
    bl ar_rand
    lfs 0, {{P_TWO_PI}}(29)
    fmuls 2, 1, 0
    lfs 1, {{P_FORMATION}} + {12 * i + 8}(29)
    addi 3, 1, 0x80
    li 4, {kind}
    mr 5, 26
    mr 6, 25
    bl ar_model_add""")
    return """
# ar_shard_field (r3 centre vec4): the Crystallix strike's crystals out of the ground about it
ar_shard_field:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xd0(1)
    std 31, 0x70(1)
    std 26, 0x78(1)
    stfd 31, 0xa0(1)
    stfd 30, 0xa8(1)
    stfd 29, 0xb0(1)
    mr 31, 3
    li 26, 0
asf_next:
    cmpwi 26, {SHARD_COUNT}
    bge asf_out
    mr 3, 26                        # its direction: its share of the circle and a little more
    bl {INT_TO_FLOAT}
    lfs 0, {P_SHARD_STEP}(29)
    fmuls 31, 1, 0
    bl ar_rand
    lfs 0, {P_SHARD_TURN}(29)
    fmadds 31, 1, 0, 31             # f31 = its angle
    bl ar_rand
    lfs 0, {P_HALF}(29)
    fsubs 1, 1, 0
    lfs 0, {P_SHARD_JITTER}(29)
    lfs 2, {P_SHARD_RADIUS}(29)
    fmadds 30, 1, 0, 2              # f30 = how far
    fmr 1, 31
    bl {COS}
    lfs 0, 0(31)
    fmadds 0, 1, 30, 0
    stfs 0, 0x80(1)
    fmr 1, 31
    bl {SIN}
    lfs 0, 4(31)
    fmadds 0, 1, 30, 0
    stfs 0, 0x84(1)
    lfs 0, 8(31)
    stfs 0, 0x88(1)
    bl ar_rand                      # its size
    lfs 0, {P_SHARD_SIZE_VAR}(29)
    lfs 2, {P_SHARD_SIZE_MIN}(29)
    fmadds 1, 1, 0, 2
    lfs 0, {P_SHARD_SIZE}(29)
    fmuls 29, 1, 0
    fmr 2, 31                       # turned the way it grew, so the tilt leans it out
    fmr 1, 29
    addi 3, 1, 0x80
    andi. 4, 26, 1
    addi 4, 4, {SHARD1}
    mulli 5, 26, {SHARD_STAGGER}
    addi 5, 5, {SHARD_FRAMES}
    li 6, 0
    bl ar_model_add
    cmpwi 3, 0
    beq asf_more
    lfs 0, {P_SHARD_TILT}(29)       # leaning out
    stfs 0, {MOB_TILT}(3)
asf_more:
    addi 26, 26, 1
    b asf_next
asf_out:
    ld 31, 0x70(1)
    ld 26, 0x78(1)
    lfd 31, 0xa0(1)
    lfd 30, 0xa8(1)
    lfd 29, 0xb0(1)
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_formation (r3 centre vec4, r4 owner, r5 frames): the Shock Crystal's crystals
ar_formation:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xb0(1)
    std 31, 0x70(1)
    std 26, 0x78(1)
    std 25, 0x90(1)
    mr 31, 3
    mr 25, 4
    mr 26, 5""" + "".join(formation) + """
    ld 31, 0x70(1)
    ld 26, 0x78(1)
    ld 25, 0x90(1)
    addi 1, 1, 0xb0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_ice_cage (r3 a frozen moby, r4 frames): ice about it, as big as it is
ar_ice_cage:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xd0(1)
    std 31, 0x70(1)
    std 26, 0x78(1)
    std 25, 0x90(1)
    stfd 31, 0xa0(1)
    stfd 30, 0xa8(1)
    mr 31, 3
    mr 25, 4
    lfs 0, 0xc(31)                  # its radius (the bounding sphere's, in 1/1024)
    lfs 1, {P_INV_1024}(29)
    fmuls 31, 0, 1                  # f31 = its radius
    li 26, 0
aic_next:
    cmpwi 26, {CAGE_COUNT}
    bge aic_out
    mulli 3, 26, {CAGE_DIR_STEP}
    addi 3, 3, {P_DIRS}
    lfsx 1, 29, 3
    addi 3, 3, 4
    lfsx 2, 29, 3
    lfs 0, {P_CAGE_OUT}(29)
    fmuls 0, 0, 31
    lfs 3, 0x10(31)
    fmadds 3, 1, 0, 3
    stfs 3, 0x80(1)
    lfs 3, 0x14(31)
    fmadds 3, 2, 0, 3
    stfs 3, 0x84(1)
    lfs 3, 0x18(31)
    stfs 3, 0x88(1)
    bl ar_rand
    lfs 0, {P_TWO_PI}(29)
    fmuls 30, 1, 0
    bl ar_rand
    lfs 0, {P_SHARD_SIZE_VAR}(29)
    lfs 2, {P_SHARD_SIZE_MIN}(29)
    fmadds 1, 1, 0, 2
    lfs 0, {P_CAGE_SIZE}(29)
    fmuls 1, 1, 0
    fmuls 1, 1, 31
    fmr 2, 30
    addi 3, 1, 0x80
    andi. 4, 26, 1                  # ICE and ICE2 by turns
    li 4, {ICE}
    beq aic_kind
    li 4, {ICE2}
aic_kind:
    mr 5, 25
    mr 6, 31
    bl ar_model_add
    addi 26, 26, 1
    b aic_next
aic_out:
    ld 31, 0x70(1)
    ld 26, 0x78(1)
    ld 25, 0x90(1)
    lfd 31, 0xa0(1)
    lfd 30, 0xa8(1)
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_ice_wall (r3 owner): the Ice II wall, a dense ring of ice pillars about Ratchet (ICE and ICE2 by
# turns), each turned at random and leaning a little
ar_ice_wall:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xd0(1)
    std 26, 0x78(1)
    std 25, 0x90(1)
    stfd 31, 0xa0(1)
    stfd 30, 0xa8(1)
    mr 25, 3
    li 26, 0
aiw_next:
    cmpwi 26, {WALL_COUNT}
    bge aiw_out
    mr 3, 26                        # its angle
    bl {INT_TO_FLOAT}
    lfs 0, {P_WALL_STEP}(29)
    fmuls 31, 1, 0
    fmr 1, 31
    bl {COS}
    lfs 0, {P_WALL_RADIUS}(29)
    lfs 3, 0x80(27)
    fmadds 3, 1, 0, 3
    stfs 3, 0x80(1)
    fmr 1, 31
    bl {SIN}
    lfs 0, {P_WALL_RADIUS}(29)
    lfs 3, 0x84(27)
    fmadds 3, 1, 0, 3
    stfs 3, 0x84(1)
    lfs 3, {FX_FOOT} + 8(28)        # on the ground under him
    stfs 3, 0x88(1)
    bl ar_rand                      # turned at random
    lfs 0, {P_TWO_PI}(29)
    fmuls 31, 1, 0
    bl ar_rand
    lfs 0, {P_SHARD_SIZE_VAR}(29)
    lfs 2, {P_SHARD_SIZE_MIN}(29)
    fmadds 1, 1, 0, 2
    lfs 0, {P_WALL_SIZE}(29)
    fmuls 1, 1, 0
    fmr 2, 31
    addi 3, 1, 0x80
    andi. 4, 26, 1
    li 4, {ICE}
    beq aiw_kind
    li 4, {ICE2}
aiw_kind:
    li 5, {WALL_FRAMES}
    mr 6, 25
    bl ar_model_add
    cmpwi 3, 0
    beq aiw_more
    std 3, 0x70(1)
    bl ar_rand                      # a little lean, either way
    lfs 0, {P_HALF}(29)
    fsubs 1, 1, 0
    lfs 0, {P_WALL_TILT}(29)
    fmuls 1, 1, 0
    ld 3, 0x70(1)
    stfs 1, {MOB_TILT}(3)
aiw_more:
    addi 26, 26, 1
    b aiw_next
aiw_out:
    ld 26, 0x78(1)
    ld 25, 0x90(1)
    lfd 31, 0xa0(1)
    lfd 30, 0xa8(1)
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_model_one (r3 place vec4, r4 kind, r5 frames, r6 owner, f1 size): one model there, turned at random
ar_model_one:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xb0(1)
    std 3, 0x70(1)
    std 4, 0x78(1)
    std 5, 0x80(1)
    std 6, 0x88(1)
    stfd 1, 0x90(1)
    bl ar_rand
    lfs 0, {P_TWO_PI}(29)
    fmuls 2, 1, 0
    lfd 1, 0x90(1)
    ld 3, 0x70(1)
    ld 4, 0x78(1)
    ld 5, 0x80(1)
    ld 6, 0x88(1)
    bl ar_model_add
    addi 1, 1, 0xb0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_hail: the Shardblast, HAIL_COUNT crystal shards flying out from his middle, flat, each pointing its way
ar_hail:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xd0(1)
    std 26, 0x78(1)
    stfd 31, 0xa0(1)
    stfd 30, 0xa8(1)
    stfd 29, 0xb0(1)
    li 26, 0
ahl_next:
    cmpwi 26, {HAIL_COUNT}
    bge ahl_out
    mr 3, 26
    bl {INT_TO_FLOAT}
    lfs 0, {P_HAIL_STEP}(29)
    fmuls 31, 1, 0                  # f31 = its angle
    fmr 1, 31
    bl {COS}
    fmr 30, 1                       # f30 = cos
    fmr 1, 31
    bl {SIN}
    fmr 29, 1                       # f29 = sin
    lfs 0, {P_HAIL_START}(29)
    lfs 3, 0x80(27)
    fmadds 3, 30, 0, 3
    stfs 3, 0x80(1)
    lfs 3, 0x84(27)
    fmadds 3, 29, 0, 3
    stfs 3, 0x84(1)
    lfs 3, {FX_FOOT} + 8(28)        # over the ground under him
    lfs 0, {P_HAIL_UP}(29)
    fadds 3, 3, 0
    stfs 3, 0x88(1)
    addi 3, 1, 0x80
    andi. 4, 26, 1
    addi 4, 4, {SHARD1}
    li 5, {HAIL_FRAMES}
    li 6, {HAIL_TAG}
    lfs 1, {P_HAIL_SIZE}(29)
    fmr 2, 31
    bl ar_model_add
    cmpwi 3, 0
    beq ahl_more
    lfs 0, {P_HAIL_TILT}(29)
    stfs 0, {MOB_TILT}(3)
    lfs 0, {P_HAIL_SPEED}(29)
    fmuls 1, 30, 0
    stfs 1, {MOB_VEL}(3)
    fmuls 1, 29, 0
    stfs 1, {MOB_VEL} + 4(3)
ahl_more:
    addi 26, 26, 1
    b ahl_next
ahl_out:
    ld 26, 0x78(1)
    lfd 31, 0xa0(1)
    lfd 30, 0xa8(1)
    lfd 29, 0xb0(1)
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_crystal_touch (every frame): a standing crystal or ice he runs into shatters; the Shock Crystal blocks him (TOUCH_*)
ar_crystal_touch:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 31, 0x70(1)
    std 26, 0x78(1)
    std 25, 0x80(1)
    addi 31, 28, {FX_MOBS}
    li 26, {MOB_SLOTS}
act_next:
    lwz 3, {MOB_MOBY}(31)
    cmpwi 3, 0
    beq act_more
    lbz 3, {MOB_KIND}(31)           # r25 = its kind's (width, height) per size
    slwi 3, 3, 3
    addi 25, 29, {P_TOUCH}
    add 25, 25, 3
    lfs 0, 0(25)
    lfs 1, {P_ZERO}(29)
    fcmpu 0, 0, 1
    beq act_more                    # a kind not to be run into
    lwz 3, {MOB_OWNER}(31)
    cmpwi 3, {HAIL_TAG}
    beq act_more                    # Shardblast's flying shards: their own hits (ar_hail_tick)
    lwz 3, {MOB_LEFT}(31)
    cmpwi 3, 3
    ble act_more                    # shattering already
    lfs 0, 0x80(27)                 # f0 = his distance across, squared
    lfs 1, {MOB_PLACE}(31)
    fsubs 0, 0, 1
    lfs 1, 0x84(27)
    lfs 2, {MOB_PLACE} + 4(31)
    fsubs 1, 1, 2
    fmuls 0, 0, 0
    fmadds 0, 1, 1, 0
    lfs 2, {MOB_SIZE_F}(31)         # f2 = its size
    lfs 3, 0(25)
    lfs 4, {P_TOUCH_BODY}(29)
    fmadds 3, 2, 3, 4
    fmuls 3, 3, 3
    fcmpu 0, 0, 3
    bge act_clear
    lfs 0, 0x88(27)                 # over it (a jump) or under it: clear
    lfs 1, {MOB_PLACE} + 8(31)
    fsubs 0, 0, 1
    lfs 3, 4(25)
    fmuls 3, 2, 3
    fcmpu 0, 0, 3
    bge act_clear
    lfs 3, {P_TOUCH_LOW}(29)
    fcmpu 0, 0, 3
    ble act_clear
    lbz 3, {MOB_ARMED}(31)
    cmpwi 3, 0
    beq act_more                    # in it since it grew about him
    lbz 3, {MOB_KIND}(31)
    cmpwi 3, {STORM}
    beq act_block
    li 3, 3                         # it shatters (its burst at the end, as at its natural end)
    stw 3, {MOB_LEFT}(31)
    b act_more
act_block:                          # the Shock Crystal stands: he goes back out to its edge
    lfs 0, 0x80(27)
    lfs 1, {MOB_PLACE}(31)
    fsubs 5, 0, 1                   # f5, f6 = from its centre to him
    lfs 0, 0x84(27)
    lfs 1, {MOB_PLACE} + 4(31)
    fsubs 6, 0, 1
    fmuls 0, 5, 5
    fmadds 0, 6, 6, 0
    fsqrts 0, 0
    lfs 1, {P_TOUCH_MIN}(29)
    fcmpu 0, 0, 1
    blt act_more                    # right at its centre: no way out to choose
    lfs 3, 0(25)                    # its reach / his distance
    lfs 4, {P_TOUCH_BODY}(29)
    fmadds 3, 2, 3, 4
    fdivs 3, 3, 0
    lfs 1, {MOB_PLACE}(31)
    fmadds 5, 5, 3, 1
    lfs 1, {MOB_PLACE} + 4(31)
    fmadds 6, 6, 3, 1
    stfs 5, 0x80(27)
    stfs 6, 0x84(27)
    lwz 3, 0x2080(27)               # his moby too: it is drawn this frame
    cmpwi 3, 0
    beq act_more
    stfs 5, 0x10(3)
    stfs 6, 0x14(3)
    b act_more
act_clear:
    li 3, 1
    stb 3, {MOB_ARMED}(31)
act_more:
    addi 31, 31, {MOB_SIZE}
    addic. 26, 26, -1
    bne act_next
    ld 31, 0x70(1)
    ld 26, 0x78(1)
    ld 25, 0x80(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_hail_tick (every frame): a flying shard that meets an enemy hurts it and shatters
ar_hail_tick:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 31, 0x70(1)
    std 26, 0x78(1)
    addi 31, 28, {FX_MOBS}
    li 26, {MOB_SLOTS}
aht_next:
    lwz 3, {MOB_MOBY}(31)
    cmpwi 3, 0
    beq aht_more
    lwz 3, {MOB_OWNER}(31)
    cmpwi 3, {HAIL_TAG}
    bne aht_more
    lwz 3, {MOB_LEFT}(31)
    cmpwi 3, 3
    ble aht_more                    # shattering already
    lfs 0, {MOB_VEL}(31)
    lfs 1, {P_ZERO}(29)
    fcmpu 0, 0, 1
    bne aht_check
    lfs 0, {MOB_VEL} + 4(31)
    fcmpu 0, 0, 1
    beq aht_more                    # stopped (it hit)
aht_check:
    addi 3, 31, {MOB_PLACE}
    lfs 1, {P_HAIL_REACH}(29)
    lfs 2, {P_ZERO}(29)
    li 4, 0
    li 5, 0
    li 6, 1
    bl ar_area
    cmpwi 3, 0
    beq aht_more
    addi 3, 31, {MOB_PLACE}
    lfs 1, {P_HAIL_REACH}(29)
    lfs 2, {P_HAIL_DAMAGE}(29)
    li 4, 0
    li 5, 0
    li 6, 0
    bl ar_area
    lfs 0, {P_ZERO}(29)             # it stops and shatters
    stfs 0, {MOB_VEL}(31)
    stfs 0, {MOB_VEL} + 4(31)
    li 3, 3
    stw 3, {MOB_LEFT}(31)
aht_more:
    addi 31, 31, {MOB_SIZE}
    addic. 26, 26, -1
    bne aht_next
    ld 31, 0x70(1)
    ld 26, 0x78(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_decoy_sparks (every frame): the decoy sparkles (pink sparks over its body)
ar_decoy_sparks:
    lwz 3, {FX_DECOY}(28)
    cmpwi 3, 0
    beqlr
    lwz 4, {MOB_MOBY}(3)
    cmpwi 4, 0
    beqlr
    lwz 4, {MOB_OWNER}(3)
    cmpwi 4, {DECOY_TAG}
    bnelr
    lwz 4, {FX_TICK}(28)
    andi. 4, 4, 1
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 31, 0x70(1)
    mr 31, 3
    bl ar_rand                      # somewhere on him: up to DECOY_HIGH up, DECOY_SPREAD about
    lfs 0, {P_DECOY_HIGH}(29)
    fmuls 1, 1, 0
    lfs 0, {MOB_PLACE} + 8(31)
    fadds 0, 0, 1
    stfs 0, 0x88(1)
    bl ar_rand
    lfs 0, {P_HALF}(29)
    fsubs 1, 1, 0
    lfs 0, {P_DECOY_SPREAD}(29)
    lfs 2, {MOB_PLACE}(31)
    fmadds 0, 1, 0, 2
    stfs 0, 0x80(1)
    bl ar_rand
    lfs 0, {P_HALF}(29)
    fsubs 1, 1, 0
    lfs 0, {P_DECOY_SPREAD}(29)
    lfs 2, {MOB_PLACE} + 4(31)
    fmadds 0, 1, 0, 2
    stfs 0, 0x84(1)
    addi 3, 1, 0x80
    li 4, {KIND_DECOY_SPARK}
    li 6, 1
    lfs 1, {P_PUFF_SPREAD}(29)
    bl ar_puffs
    ld 31, 0x70(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_decoy (every frame): Chameleon moving: every GHOST_EVERY frames (the first GHOST_FIRST frames
# after he starts) a sparkling silhouette of him, glows at each joint of his model's joint list
# (JOINT_POSITION, his pose of that moment), standing where he was while he runs on and fading in
# about half a second. Size Matters' footage (2026-11-06, read again at 8 fps): pink-orange
# sparkling copies of him appear about every 1.1 s while he moves and fade within ~0.5 s; the
# earlier version (its decoy model, one still pose, trailing him) was wrong.
ar_decoy:
    cmpwi 30, {CHAMELEON}
    bnelr
    lwz 3, {FX_DODGE}(28)           # set while he moves (effects.py)
    cmpwi 3, 0
    bne adc_moving
    li 3, {GHOST_EVERY} - {GHOST_FIRST}
    stw 3, {FX_TRAIL_N}(28)
    blr
adc_moving:
    lwz 3, {FX_TRAIL_N}(28)
    addi 3, 3, 1
    stw 3, {FX_TRAIL_N}(28)
    cmpwi 3, {GHOST_EVERY}
    bltlr
    li 3, 0
    stw 3, {FX_TRAIL_N}(28)
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xb0(1)
    std 31, 0x70(1)
    std 26, 0x78(1)
    lwz 31, 0x2080(27)              # his moby; r26 = the joint
    cmpwi 31, 0
    beq adc_out
    li 26, 0
adc_joint:
    lwz 3, 0x24(31)                 # as many as his joint list has (31 in every level)
    lwz 3, 0x1c(3)
    lwz 3, 0(3)
    cmpw 26, 3
    bge adc_out
    mr 3, 31
    mr 4, 26
    addi 5, 1, 0x80
    bl {JOINT_POSITION}
    addi 3, 1, 0x80
    li 4, {KIND_GHOST}
    li 6, {GHOST_GLOWS}
    lfs 1, {P_PUFF_SPREAD}(29)
    bl ar_puffs
    addi 3, 1, 0x80                 # and a hot spark
    li 4, {KIND_GHOST_HOT}
    li 6, 1
    lfs 1, {P_PUFF_SPREAD}(29)
    bl ar_puffs
    addi 26, 26, 1
    b adc_joint
adc_out:
    ld 31, 0x70(1)
    ld 26, 0x78(1)
    addi 1, 1, 0xb0
    ld 0, 0x10(1)
    mtlr 0
    blr
"""


DECOY_TAG = 0xDEC
