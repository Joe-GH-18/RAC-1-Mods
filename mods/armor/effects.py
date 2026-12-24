"""The armor sets' powers (Size Matters' set descriptions, HUD/LOCALDAT.BIN), run every frame in play
by armor_powers from armor_frame.

What sets them off:
- the wrench's hits: the damage ring's entries since the last frame (RING, 64 of 0x40 bytes, +0x20
  source, +0x24 flags, +0x2c damage, +0x34 target; DEAL_DAMAGE 0x105c08 writes them, the index
  RING_INDEX wraps at 64) from Ratchet's moby or the wrench's own (hero + HERO_WRENCH, class 0x47:
  the source of a swing's hits) with the wrench flag, at an enemy (as mods/coop/combat.py: model
  +0x46 kind 5, state neither 0xfd nor 0xfe, an AI record);
- a swing starting (in SWING_STATE, each swing of a combo its own animation of Ratchet's moby,
  +0x53: 0x17, 0x18, 0x19; THROW_STATE is the wrench throw, the Comet-Strike, crouch + Square, 1.5 s;
  its hits come from Ratchet's moby or HERO_WRENCH's as well);
- the hyper-strike's wrench coming down (state 0x14, the frame +0xaa8 passing STRIKE_AT);
- hits taken (armor_damage in powers.py: Mega-Bomb's charge, Chameleon's dodge).

The powers (what each does, after Size Matters' own descriptions of the sets):
- Wildfire: a wrench hit sets the enemy burning.
- Sludge Mk. 9: a hit during the Comet-Strike (the wrench throw) leaves a goo puddle zone there.
- Crystallix: the Hyper Strike raises crystals that hurt the enemies near him.
- Electroshock: the Hyper Strike sends out a wide electric wave.
- Mega-Bomb: hits taken charge it; charged, it glows, and the next swing lets go a big explosion.
- Hyperborean: a wrench hit freezes the enemy for a while (no update, no animation).
- Chameleon: while he moves he fades (moby +0x23, the draw alpha, 0x80 opaque) and shots (hits
  whose source is not an enemy's own body) miss him.
- Fire-Bomb: every third swing of a combo sends out a fireball that blows up on what it meets.
- Shock Crystal: the Hyper Strike leaves a crystal zone that zaps and shatters at the first enemy
  in it.
- Wildburst: the Hyper Strike blows up a bubble of sludge that bursts and burns what is near.
- Triple Wave: the Hyper Strike sends out a wave of electricity, fire and sludge.
- Ice II: the Hyper Strike raises ice, every enemy about him frozen.
- Stalker: the wrench's damage to enemies is 0 (armor_deal, a jump hook on DEAL_DAMAGE), a long
  strong burn instead.
- Shardblast: shards flying out all round him when the Mega-Bomb charge is let go: described in
  Size Matters' texts but not in its set table (LEVEL_01.REL 0x20cba4), so not obtainable there;
  here it is Mega-Bomb helmet, body and boots with Crystallix gloves (as Fire-Bomb is Mega-Bomb
  with Wildfire gloves; my choice), charged as Mega-Bomb, and a swing lets HAIL_COUNT shards fly
  (models.py ar_hail).
Size Matters' own numbers are in its code (not read): these are RC1 numbers chosen to fit (RC1's
enemies have about 1 to 10 health; the wrench deals about 1).

How they look follows a showcase video of all the sets in Size Matters (2026-11-05, frames read
one by one):
- Wildfire: flames on the pieces, enemies struck burn; the armor sets fire to what touches it
  (CONTACT_R about him, every CONTACT_EVERY frames).
- Sludge Mk. 9: the Hyper Strike leaves a big goo puddle about him with splats around it, lasting
  some seconds; the gloves drip goo onto the floor; the thrown wrench leaves goo where it flies
  (THROW_GOO_EVERY) and where it hits.
- Crystallix: the Hyper Strike raises some 8 cyan crystal clusters close about him, leaning out, gone
  in a second in a spray of blue debris.
- Electroshock: a magenta-white flash where the wrench lands, then a purple wall of the
  electroshock_wave texture racing out along the ground.
- Chameleon: moving, he turns into a dark silhouette glowing magenta at the edges (not transparent),
  and a pink-orange sparkling hologram of him trails behind.
- Fire-Bomb: the combo's third swing leaves a huge arc of flame, then the fireball.
- Shock Crystal: one tall violet crystal with dark purple smoke at its foot where the wrench lands,
  standing a long time; more strikes, more crystals; it shatters into violet shards.
- Wildburst: goo splats about him, a glowing green bubble (NapalmBubble) swelling for about 1.5 s,
  then it bursts, flinging goo, and small fires burn on the splats.
- Triple Wave: a small beacon (TripleWaveBeacon) planted where the wrench lands, a pink flash, then
  rings racing out from it (here: electric, fire, sludge by turns, every BEACON_EVERY frames).
- Ice II: a dense ring of tall ice pillars about him for some 3.5 s, then frost (and here: what
  comes into the ring freezes).
- Hyperborean: snowflake glints on the wrench.

The visuals are the game's puffs (PUFF) with Size Matters' own effect textures and the kinds of
sfx.py (what each looks like is its TUNE row); rings also lie on the ground as a flat ring.
"""
import math

from ..game import *  # noqa: F401,F403
from .models import FORMATION_AHEAD
from .sfx import KIND
from .models import TRAIL_LEN, MOB_SLOTS, MOB_SIZE, BUBBLE, BEACON, BUBBLE_SIZE, BEACON_SIZE

# Set numbers as powers.SET_TABLE (1-based):
WILDFIRE, SLUDGE, CRYSTALLIX, ELECTROSHOCK, MEGABOMB, HYPERBOREAN, CHAMELEON = 1, 2, 3, 4, 5, 6, 7
FIREBOMB, SHOCKCRYSTAL, WILDBURST, TRIPLEWAVE, ICE2, STALKER, SHARDBLAST = 8, 9, 10, 11, 12, 13, 14
SWING_STATE, THROW_STATE = 0x13, 0x15     # traced: Square on the ground; the Comet-Strike (R1 crouch + Square)
COMBO_THIRD = 0x19                        # a combo stays in SWING_STATE, its swings animations 0x17, 0x18, 0x19 (logged)
STRIKE_STATE, STRIKE_AT = 0x14, 25.7      # the hyper-strike's wrench comes down (mods/boxbreaker.py)
HERO_ANIM_FRAME = 0xAA8
HERO_WRENCH = 0x1090                      # hero: the wrench's moby (class 0x47), the source of its hits
HERO_YAW, HERO_SPEED = 0x98, 0x194        # (+0x100 is the movement of the frame, not a facing)
COS, SIN = 0x5E8078, 0x5E8128             # (f1 radians) -> f1
MOBY_ALPHA = 0x23
WRENCH_FLAG = 0x10000
EFFECT_FLAGS = 0x10000                    # the damage the powers deal: as the wrench's
WRENCH_FLAG_HI, EFFECT_FLAGS_HI = WRENCH_FLAG >> 16, EFFECT_FLAGS >> 16
RING, RING_INDEX, RING_SIZE = 0xA14C00, 0xA10954, 64
AI_RECORD = 0xFCCCC
TARGET_KIND, HAZARD_KIND = 5, 11          # model +0x46: an enemy; the floor's electric hazard (class 0x194)
PUFF = 0x123390

# The FX block (B_FX in the mod's heap block), cleared at every level load (armor_level).
FX_RING_DONE, FX_PREV_STATE, FX_PREV_FRAME, FX_CHARGE = 0x0, 0x4, 0x8, 0xC
FX_TICK, FX_ALPHA = 0x18, 0x1C
FX_NOP = 0x20                             # a descriptor of a routine that does nothing (frozen mobys)
FX_DODGE = 0x28                           # Chameleon: shots miss (set by the powers, read by armor_damage)
FX_PREV_ANIM = 0x2C
FX_DEALING = 0x30                         # the powers' own damage is being dealt (armor_deal lets it through)
DEAL_HOOK, DEAL_HOOK_WORD = 0x105C08, 0xF821FFC1   # DEAL_DAMAGE's stdu r1, -0x40(r1)
DEAL_BACK = DEAL_HOOK + 4
FX_BURN, BURN_SLOTS, BURN_SIZE = 0x40, 12, 0x10      # (moby, frames left, kind, class)
FX_FROZE, FROZE_SLOTS, FROZE_SIZE = 0x100, 12, 0x10  # (moby, frames left, update descriptor, +0x34 as it was)
FX_FOOT = 0x1C0                           # the ground under him (x, y, ground z, ground z), each frame: the hyper-strike's
                                          # wrench comes down while he is still in the air, and crystals, ice, zones put
                                          # at his z floated there (the user, 2026-11-07); the ground is hero +0x2d8 when
                                          # the floor probe found one (+0x2dc its distance, 32 without), else his z
GROUND_PROBE_MISS = 31.0
# (0x1d0..0x280 free: the zones moved behind the models' slots)
FX_BALL, BALL_SLOTS, BALL_SIZE = 0x280, 3, 0x20      # (place vec3, -, velocity vec3, frames left)
FX_LOG, FX_LOG_N, FX_LOG_LAST = 0x2E0, 0x320, 0x324  # testing: 16 words tick << 16 | state << 8 | animation
FX_HITS, FX_HITS_N = 0x330, 0x370                    # testing: 8 hits taken (source, its model kind)
# (0x380..0x400 free: the burning spots moved behind the zones)
FX_FEET = 0x400                                      # each foot's last print (x, y, made)
FX_FACE = 0x420                                      # where he faces (cos, sin of hero +0x98, 0, 0), each frame
FX_WRENCH_FADED = 0x430                              # Stalker faded the wrench (sfx.py aam_wrench)
FX_RAND, FX_DECOY, FX_TRAIL_N = 0x434, 0x438, 0x43C  # models.py: its random numbers, the decoy's slot, his trail's count
FX_TRAIL = 0x440                                     # his places and facings, TRAIL_LEN of (x, y, z, yaw)
FX_MOBS = FX_TRAIL + 0x10 * TRAIL_LEN                # the models' slots (models.py)
ZONE_SLOTS, ZONE_SIZE = 16, 0x20
FX_ZONE = FX_MOBS + MOB_SLOTS * MOB_SIZE             # zones: (centre vec4, frames left, kind, count, -)
FX_PRINTS = FX_ZONE + ZONE_SLOTS * ZONE_SIZE         # burning spots (x, y, z, frames left) x PRINT_SLOTS (sfx.py)
FX_ARC = FX_PRINTS + 24 * 0x10                       # Fire-Bomb: frames of flame arc left
FX_THROW = FX_ARC + 4                                # Sludge: frames into the wrench throw
FX_SIZE = FX_ARC + 0x10
FX_WORDS = FX_SIZE // 4

BURN_FIRE, BURN_STALKER, BURN_POISON = 1, 2, 3
BURN = {BURN_FIRE: (150, 30, 0.5), BURN_STALKER: (300, 20, 1.0), BURN_POISON: (150, 30, 0.5)}   # frames, a tick every, damage a tick
BURN_LOOK = {BURN_FIRE: "FIRE", BURN_STALKER: "SLUDGE", BURN_POISON: "SLUDGE"}
FREEZE_FRAMES = (180, 300)                # by a wrench hit (Hyperborean), by the Ice II strike
# Zones (FX_ZONE): kind -> frames, radius, damage, every (0: no damage over time), burn kind,
# freeze, puff kind and every (None: none); what each does when made and when over is in _zone_*.
ZONE_SLUDGE, ZONE_CRYSTAL, ZONE_GOO, ZONE_BUBBLE, ZONE_BEACON, ZONE_ICEWALL = 1, 2, 3, 4, 5, 6
ZONE = {ZONE_SLUDGE: (360, 1.8, 0.5, 30, 0, 0, "GAS", 5),
        ZONE_CRYSTAL: (900, 2.5, 1.5, 15, 0, 0, "PURPLE_SMOKE", 14),
        ZONE_GOO: (240, 0.9, 0.5, 30, 0, 0, "GAS", 9),
        ZONE_BUBBLE: (84, 3.0, 3.0, 0, 0, 0, None, 0),
        ZONE_BEACON: (600, 4.5, 1.5, 0, 0, 0, None, 0),
        ZONE_ICEWALL: (210, 2.3, 0.0, 10, 0, 1, None, 0)}
BEACON_EVERY = 45                          # the beacon's waves: electric, fire, sludge by turns
# (Size Matters' footage: every wave the same thin magenta ring on the floor, no puffs; the burn
# kinds still go by turns, as the description has it)
BEACON_WAVES = ((0, "WAVE_BEACON", None), (BURN_FIRE, "WAVE_BEACON", None), (BURN_POISON, "WAVE_BEACON", None))
THROW_GOO_EVERY = 14                       # Sludge: goo where the thrown wrench is, every so many frames
CONTACT_R, CONTACT_EVERY = 1.1, 12         # Wildfire: what is this near him catches fire
FLASH_COUNT = 8                            # the strikes' flash: glows FLASH_STEP apart, up from where it lands
ARC_FRAMES = 12                            # Fire-Bomb: the third swing's flame arc
MEGA_CHARGE, MEGA_BLAST, MEGA_AHEAD = 3, (5.0, 6.0), 1.2   # hits taken to glow; radius, damage; ahead of him
BALL = dict(speed=0.45, frames=60, up=1.0, ahead=1.0, reach=1.5, radius=4.0, damage=5.0)
GLOW_STEP, GLOW_BASE = 5, 20                # Mega-Bomb charged: his light + 20 .. 95 red, half that green
CHAM_SPEED, CHAM_ALPHA, CHAM_STEP = 0.02, 0x58, 8   # moving faster than this, he fades to this, by this a frame
CHAM_LIGHT = 0x00180A14                    # and darkens to this light (00BBGGRR): a dark silhouette (armor_hud)
PUFF_FAR = 400000.0

COLOURS = dict(FIRE=(0x302080FF, 0x2040C0FF), ICE=(0x30FFE0A0, 0x30FFF0D0), SLUDGE=(0x3020C040, 0x2030E060),
               CRYSTAL=(0x30FFC0E0, 0x30E080C0), MEGA=(0x302040FF, 0x302080FF), ELECTRIC=(0x40FFE080, 0x30FFB040),
               BURNING_SLUDGE=(0x3020C040, 0x302080FF), SHOCK_CRYSTAL=(0x40FFF0A0, 0x30FFC0E0))
# The hyper-strike, per set: the damage where the wrench lands (radius, damage, burn kind, freeze;
# radius 0: none), rings on the ground (radius share, kind), the zone it leaves and how far ahead
# of him (0: at him), and the routines of more (_STRIKE_MORE).
STRIKES = {
    SLUDGE: (1.8, 1.0, 0, 0, (), ZONE_SLUDGE, 0.0),
    CRYSTALLIX: (3.0, 3.0, 0, 0, ((0.8, "CRYSTAL"),), 0, 0.0),
    ELECTROSHOCK: (7.0, 4.0, 0, 0, (), 0, 0.0),
    SHOCKCRYSTAL: (2.0, 2.0, 0, 0, (), ZONE_CRYSTAL, FORMATION_AHEAD),
    WILDBURST: (0.0, 0.0, 0, 0, (), ZONE_BUBBLE, 0.9),
    TRIPLEWAVE: (0.0, 0.0, 0, 0, (), ZONE_BEACON, 1.5),
    ICE2: (2.3, 1.0, 0, 1, ((0.8, "ICE"),), ZONE_ICEWALL, 0.0),
}


def fx_pool():
    p = dict(STRIKE_AT=STRIKE_AT, PUFF_FAR=PUFF_FAR, PUFF_SPREAD=0.08, BLAST_SPREAD=0.2, RING_SPEED=0.12,
             MEGA_R=MEGA_BLAST[0], MEGA_D=MEGA_BLAST[1], MEGA_AHEAD=MEGA_AHEAD, 
             CHAM_SPEED=CHAM_SPEED, BALL_SPEED=BALL["speed"], BALL_UP=BALL["up"], BALL_AHEAD=BALL["ahead"],
             BALL_REACH=BALL["reach"], BALL_R=BALL["radius"], BALL_D=BALL["damage"])
    for k, (frames, every, dmg) in BURN.items():
        p[f"BURN_D{k}"] = dmg
    for k, (frames, r, dmg, every, _b, _f, _p, _e) in ZONE.items():
        p[f"ZONE_R{k}"] = r
        p[f"ZONE_D{k}"] = dmg
    for s, (r, d, _b, _f, rings, _z, ahead) in STRIKES.items():
        p[f"STRIKE_R{s}"] = r
        p[f"STRIKE_D{s}"] = d
        p[f"STRIKE_AHEAD{s}"] = ahead
        for i, (share, _c) in enumerate(rings):
            p[f"STRIKE_RING{s}_{i}"] = r * share
    p.update(GROUND_MISS=GROUND_PROBE_MISS, CURTAIN_W=math.pi * 1.25, CURTAIN_H=0.32, FLAKE_NEAR=0.05, FLAKE_FAR=0.9,
             CONTACT_R=CONTACT_R, BURST_SPEED=0.06, BURST_UP=0.05, WAVE_FROM=0.4, WAVE_SPEED=0.28,
             FLASH_STEP=0.45, SPLAT_NEAR=1.2, SPLAT_FAR=2.4, POP_NEAR=0.5, POP_FAR=2.6, GOO_SPEED=0.09,
             GOO_UP=0.08, PUDDLE_R=1.5, WRENCH_HEAD=2.0)
    p["DIRS"] = tuple(v for i in range(12) for v in (math.cos(2 * math.pi * i / 12), math.sin(2 * math.pi * i / 12)))
    return p


def _colours(r4, r5, name):
    """The effect kind (sfx.KINDS) of a power's colour name into r4 (r5 is left alone)."""
    return f"""
    li {r4}, {KIND[name]}"""


def _strikes():
    out = []
    for s, (r, d, burn, freeze, rings, zone, ahead) in STRIKES.items():
        out.append(f"""
    cmpwi 30, {s}
    bne afs_{s}""")
        if r:
            out.append(f"""
    addi 3, 28, {FX_FOOT}
    lfs 1, {{P_STRIKE_R{s}}}(29)
    lfs 2, {{P_STRIKE_D{s}}}(29)
    li 4, {burn}
    li 5, {freeze}
    li 6, 0
    bl ar_area""")
        for i, (_share, colour) in enumerate(rings):
            out.append(f"""
    addi 3, 28, {FX_FOOT}
    lfs 1, {{P_STRIKE_RING{s}_{i}}}(29){_colours(4, 5, colour)}
    bl ar_ring""")
        if zone:                                # what it leaves (zones_code: what each makes)
            out.append(f"""
    addi 3, 1, 0x70
    lfs 1, {{P_STRIKE_AHEAD{s}}}(29)
    bl ar_ahead
    addi 3, 1, 0x70
    li 4, {zone}
    bl ar_zone_add""")
        if s == CRYSTALLIX:                     # Size Matters' crystals out of the ground about him (models.py)
            out.append("""
    addi 3, 28, {FX_FOOT}
    bl ar_shard_field""")
        if s == ELECTROSHOCK:                   # a flash where it lands, the purple wave racing out
            out.append(f"""
    addi 3, 28, {FX_FOOT}
    bl ar_flash
    addi 3, 28, {FX_FOOT}{_colours(4, 5, "WAVE_ELEC")}
    li 6, 36
    lfs 1, {{P_WAVE_FROM}}(29)
    lfs 2, {{P_WAVE_SPEED}}(29)
    bl ar_wave""")
        out.append(f"""
    b afs_out
afs_{s}:""")
    return "".join(out)


def fx_code():
    return f"""
# armor_powers (every frame in play, from armor_frame): r31 = STATE, r30 = the set, r29 = pool,
# r28 = FX block, r27 = hero
armor_powers:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xd0(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    std 29, 0x80(1)
    std 28, 0x88(1)
    std 27, 0x90(1)
    std 26, 0x98(1)
    std 25, 0xa0(1)
    std 24, 0xa8(1)
    lis 31, {{STATE_HA}}
    addi 31, 31, {{STATE_LO}}
    lwz 28, {{A_BASE}}(31)
    cmpwi 28, 0
    beq ap_done
    addi 28, 28, {{B_FX}}
    lis 29, {{POOL_HA}}
    addi 29, 29, {{POOL_LO}}
    lis 27, {{HERO_HA}}
    addi 27, 27, {{HERO_LO}}
    lwz 3, 0x2080(27)               # Ratchet in play
    cmpwi 3, 0
    beq ap_done
    lbz 30, {{A_SET}}(31)
    lfs 1, {{HERO_YAW}}(27)         # where he faces, for the powers that go ahead of him
    bl {{COS}}
    stfs 1, {{FX_FACE}}(28)
    lfs 1, {{HERO_YAW}}(27)
    bl {{SIN}}
    stfs 1, {{FX_FACE}} + 4(28)
    lfs 0, {{P_ZERO}}(29)
    stfs 0, {{FX_FACE}} + 8(28)
    stfs 0, {{FX_FACE}} + 12(28)
    lfs 0, 0x80(27)                 # the ground under him (FX_FOOT)
    stfs 0, {{FX_FOOT}}(28)
    lfs 0, 0x84(27)
    stfs 0, {{FX_FOOT}} + 4(28)
    lfs 0, 0x88(27)
    lfs 1, 0x2dc(27)                # the floor probe's distance (32: none found)
    lfs 2, {{P_GROUND_MISS}}(29)
    fcmpu 0, 1, 2
    bge ap_foot
    lfs 1, 0x2d8(27)                # the ground's height, if under him
    fcmpu 0, 1, 0
    bgt ap_foot
    fmr 0, 1
ap_foot:
    stfs 0, {{FX_FOOT}} + 8(28)
    stfs 0, {{FX_FOOT}} + 12(28)
    lwz 3, {{FX_TICK}}(28)
    addi 3, 3, 1
    stw 3, {{FX_TICK}}(28)
    lwz 3, {{A_TEST_HIT}}(31)       # testing: the on-hit power on a moby
    cmpwi 3, 0
    beq ap_events
    li 4, 0
    stw 4, {{A_TEST_HIT}}(31)
    bl ar_on_hit
ap_events:
    bl ar_events                    # a swing starting (before ar_strike keeps the state)
    bl ar_scan                      # the wrench's hits since the last frame
    bl ar_strike                    # the hyper-strike
    bl ar_mega_glow
    bl ar_chameleon
    bl ar_decoy                     # Chameleon's hologram (models.py)
    bl ar_tick                      # burning, frozen, zones, fireballs
    bl ar_zones                     # the zones (zones_code)
    bl ar_contact                   # Wildfire: what touches him burns
    bl ar_throw                     # Sludge: the thrown wrench's goo
    bl ar_flame_arc                 # Fire-Bomb: the third swing's flame
    bl ar_hail_tick                 # Shardblast: the flying shards (models.py)
    bl ar_crystal_touch             # crystals he runs into shatter (models.py)
    bl ar_decoy_sparks              # Chameleon: the decoy sparkles (models.py)
    bl ar_models                    # the powers' models (models.py)
    bl ar_ambient                   # the worn pieces' own effects, footprints (sfx.py)
    lis 3, {{RING_INDEX_HA}}        # what the powers dealt themselves is not looked at again
    lwz 3, {{RING_INDEX_LO}}(3)
    stw 3, {{FX_RING_DONE}}(28)
ap_done:
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    ld 29, 0x80(1)
    ld 28, 0x88(1)
    ld 27, 0x90(1)
    ld 26, 0x98(1)
    ld 25, 0xa0(1)
    ld 24, 0xa8(1)
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_enemy:                           # (r3 moby) -> r3 not 0 when it is an enemy (as mods/coop/combat.py)
    cmpwi 3, 0
    beqlr
    lwz 9, 0x24(3)
    cmpwi 9, 0
    beq are_no
    lha 9, 0x46(9)
    cmpwi 9, {{TARGET_KIND}}
    bne are_no
    lbz 9, 0x20(3)
    cmpwi 9, 0xfd
    beq are_no
    cmpwi 9, 0xfe
    beq are_no
    b {{AI_RECORD}}
are_no:
    li 3, 0
    blr

ar_hit:                             # (r3 target, f1 damage): damage from Ratchet, as the wrench's
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    lfs 0, {{FX_FACE}}(28)      # the hit's direction: his facing
    stfs 0, 0x70(1)
    lfs 0, {{FX_FACE}} + 4(28)
    stfs 0, 0x74(1)
    lfs 0, {{FX_FACE}} + 8(28)
    stfs 0, 0x78(1)
    stfs 0, 0x7c(1)
    lwz 4, 0x2080(27)
    lis 5, {{EFFECT_FLAGS_HI}}
    addi 7, 3, 0x10
    addi 8, 1, 0x70
    li 0, 1
    stw 0, {{FX_DEALING}}(28)
    bl {{DEAL_DAMAGE}}
    li 0, 0
    stw 0, {{FX_DEALING}}(28)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_ahead:                           # (r3 out vec4, f1 how far): Ratchet's place that far ahead of him
    lfs 0, 0x80(27)
    lfs 2, {{FX_FACE}}(28)
    fmadds 0, 2, 1, 0
    stfs 0, 0(3)
    lfs 0, 0x84(27)
    lfs 2, {{FX_FACE}} + 4(28)
    fmadds 0, 2, 1, 0
    stfs 0, 4(3)
    lfs 0, {{FX_FOOT}} + 8(28)       # on the ground under him
    stfs 0, 8(3)
    stfs 0, 0xc(3)
    blr

ar_ring:                            # (r3 centre vec4, f1 radius, r4 kind): a ring on the ground and puffs on a circle about it
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xd0(1)
    std 31, 0xa8(1)
    std 30, 0xb0(1)
    std 26, 0xb8(1)
    stfd 31, 0xc8(1)
    mr 31, 3
    mr 26, 4
    fmr 31, 1
    lis 5, {{TUNE_HA}}
    addi 5, 5, {{TUNE_LO}} + {{TUNE_RINGS}}
    lbzx 4, 5, 26                   # its ring's kind
    cmpwi 4, {{NONE}}
    beq arr_puffs
    mr 3, 31
    fmr 1, 31
    lfs 2, {{P_ONE}}(29)
    lfs 3, {{P_ZERO}}(29)
    lfs 4, {{P_ONE}}(29)
    bl ar_flat
arr_puffs:
    li 30, 0
arr_next:
    cmpwi 30, 12
    bge arr_out
    slwi 3, 30, 3
    addi 3, 3, {{P_DIRS}}
    lfsx 1, 29, 3                   # cos
    addi 3, 3, 4
    lfsx 2, 29, 3                   # sin
    lfs 0, 0(31)
    fmadds 0, 1, 31, 0
    stfs 0, 0x80(1)
    lfs 0, 4(31)
    fmadds 0, 2, 31, 0
    stfs 0, 0x84(1)
    lfs 0, 8(31)
    stfs 0, 0x88(1)
    stfs 0, 0x8c(1)
    addi 3, 1, 0x80
    mr 4, 26
    li 6, 1
    lfs 1, {{P_PUFF_SPREAD}}(29)
    bl ar_puffs
    addi 30, 30, 1
    b arr_next
arr_out:
    ld 31, 0xa8(1)
    ld 30, 0xb0(1)
    ld 26, 0xb8(1)
    lfd 31, 0xc8(1)
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_area:                            # (r3 centre vec4, f1 radius, f2 damage, r4 burn kind, r5 freeze, r6 1 = only count)
    mflr 0                          #   -> r3 the enemies in the sphere
    std 0, 0x10(1)
    stdu 1, -0xe0(1)
    std 31, 0xa8(1)
    std 30, 0xb0(1)
    std 26, 0xb8(1)
    std 25, 0xc0(1)
    stfd 31, 0xc8(1)
    std 24, 0xd0(1)
    std 23, 0xd8(1)
    mr 26, 4
    mr 25, 5
    mr 23, 6
    fmr 31, 2
    li 24, 0
    li 5, 0
    lwz 6, 0x2080(27)
    li 7, 0
    bl {{COLLECT}}
    mr 30, 3                        # count
    lis 31, {{RESULTS_HA}}
    addi 31, 31, {{RESULTS_LO}}
ara_next:
    cmpwi 30, 0
    ble ara_out
    lwz 3, 0(31)
    bl ar_enemy
    cmpwi 3, 0
    beq ara_skip
    addi 24, 24, 1
    cmpwi 23, 0
    bne ara_skip
    lfs 0, {{P_ZERO}}(29)           # no damage: no hit (burning or freezing only)
    fcmpu 0, 31, 0
    beq ara_nohit
    lwz 3, 0(31)
    fmr 1, 31
    bl ar_hit
ara_nohit:
    cmpwi 26, 0
    beq ara_freeze
    lwz 3, 0(31)
    mr 4, 26
    bl ar_burn_add
ara_freeze:
    cmpwi 25, 0
    beq ara_skip
    lwz 3, 0(31)
    li 4, {FREEZE_FRAMES[1]}
    bl ar_freeze_add
    cmpwi 3, 0                      # newly frozen: ice about it (models.py)
    beq ara_skip
    lwz 3, 0(31)
    li 4, {FREEZE_FRAMES[1]}
    bl ar_ice_cage
ara_skip:
    addi 31, 31, 4
    addi 30, 30, -1
    b ara_next
ara_out:
    mr 3, 24
    ld 31, 0xa8(1)
    ld 30, 0xb0(1)
    ld 26, 0xb8(1)
    ld 25, 0xc0(1)
    lfd 31, 0xc8(1)
    ld 24, 0xd0(1)
    ld 23, 0xd8(1)
    addi 1, 1, 0xe0
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_burn_add:                        # (r3 moby, r4 kind): it burns (again from the start)
    addi 5, 28, {{FX_BURN}}
    li 6, {BURN_SLOTS}
    li 7, 0                         # a free slot, if it is not burning yet
arb_find:
    lwz 8, 0(5)
    cmplw 8, 3
    beq arb_put
    cmpwi 8, 0
    bne arb_more
    cmpwi 7, 0
    bne arb_more
    mr 7, 5
arb_more:
    addi 5, 5, {BURN_SIZE}
    addic. 6, 6, -1
    bne arb_find
    mr 5, 7
    cmpwi 5, 0
    beqlr
arb_put:
    stw 3, 0(5)
    li 8, {BURN[BURN_FIRE][0]}
    cmpwi 4, {BURN_STALKER}
    bne arb_frames
    li 8, {BURN[BURN_STALKER][0]}
arb_frames:
    stw 8, 4(5)
    stw 4, 8(5)
    lhz 8, 0xa6(3)
    stw 8, 0xc(5)
    blr

ar_freeze_add:                      # (r3 moby, r4 frames): it stands frozen (no update, no animation)
    mflr 0
    bl arf_here                     # the descriptor of a routine doing nothing
arf_here:
    mflr 9
    mtlr 0
    addi 9, 9, ar_nop - arf_here
    stw 9, {{FX_NOP}}(28)
    lis 9, {{TOC_HA}}
    addi 9, 9, {{TOC_LO}}
    stw 9, {{FX_NOP}} + 4(28)
    addi 10, 28, {{FX_NOP}}
    lwz 9, 0x74(3)
    cmplw 9, 10
    bne arf_new
    li 3, 0                         # frozen already
    blr
arf_new:
    addi 5, 28, {{FX_FROZE}}
    li 6, {FROZE_SLOTS}
arf_find:
    lwz 8, 0(5)
    cmpwi 8, 0
    beq arf_put
    addi 5, 5, {FROZE_SIZE}
    addic. 6, 6, -1
    bne arf_find
    li 3, 0
    blr
arf_put:
    stw 3, 0(5)
    stw 4, 4(5)
    stw 9, 8(5)                     # its update
    lhz 9, 0x34(3)
    stw 9, 0xc(5)
    ori 9, 9, 0x40                  # the moby loop's own "no animation" (0xfc2c4)
    sth 9, 0x34(3)
    stw 10, 0x74(3)
    li 3, 1                         # newly frozen
    blr
ar_nop:
    blr

ar_scan:                            # the damage ring's entries since the last frame: the wrench's hits
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    std 31, 0x70(1)
    std 26, 0x78(1)
    lwz 26, {{FX_RING_DONE}}(28)
ars_next:
    lis 3, {{RING_INDEX_HA}}
    lwz 3, {{RING_INDEX_LO}}(3)
    cmpw 26, 3
    beq ars_out
    clrlwi 4, 26, 26                # mod 64
    slwi 4, 4, 6
    lis 31, {{RING_HA}}
    addi 31, 31, {{RING_LO}}
    add 31, 31, 4                   # r31 = the entry
    addi 26, 26, 1
    clrlwi 26, 26, 26               # (the ring's index wraps at 64)
    lwz 4, 0x20(31)                 # from Ratchet, or from his wrench (the moby at hero + HERO_WRENCH)
    lwz 5, 0x2080(27)
    cmplw 4, 5
    beq ars_ours
    lwz 5, {{HERO_WRENCH}}(27)
    cmplw 4, 5
    bne ars_next
ars_ours:
    lwz 4, 0x24(31)
    andis. 4, 4, {{WRENCH_FLAG_HI}}
    beq ars_next
    lwz 3, 0x34(31)
    bl ar_enemy
    cmpwi 3, 0
    beq ars_next
    lwz 3, 0x34(31)
    bl ar_on_hit
    b ars_next
ars_out:
    stw 26, {{FX_RING_DONE}}(28)
    ld 31, 0x70(1)
    ld 26, 0x78(1)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_on_hit:                          # (r3 an enemy the wrench hit): the set's power
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    std 31, 0x70(1)
    mr 31, 3
    cmpwi 30, {WILDFIRE}
    bne aoh_hyper
    li 4, {BURN_FIRE}
    bl ar_burn_add
    b aoh_out
aoh_hyper:
    cmpwi 30, {HYPERBOREAN}
    bne aoh_stalker
    li 4, {FREEZE_FRAMES[0]}
    bl ar_freeze_add
    cmpwi 3, 0                      # newly frozen: ice about it (models.py)
    beq aoh_ice_puffs
    mr 3, 31
    li 4, {FREEZE_FRAMES[0]}
    bl ar_ice_cage
aoh_ice_puffs:
    addi 3, 31, 0x10{_colours(4, 5, "ICE")}
    li 6, 8
    lfs 1, {{P_PUFF_SPREAD}}(29)
    bl ar_puffs
    b aoh_out
aoh_stalker:
    cmpwi 30, {STALKER}
    bne aoh_sludge
    li 4, {BURN_STALKER}
    bl ar_burn_add
    b aoh_out
aoh_sludge:
    cmpwi 30, {SLUDGE}
    bne aoh_out
    lwz 4, 0x2084(27)               # only the thrown wrench's
    cmpwi 4, {THROW_STATE}
    bne aoh_out
    addi 3, 31, 0x10
    li 4, {ZONE_SLUDGE}
    bl ar_zone_add
aoh_out:
    ld 31, 0x70(1)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_events:                          # a swing starting: Mega-Bomb's blast, Fire-Bomb's fireball
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    lwz 3, 0x2084(27)               # the state
    lwz 4, 0x2080(27)
    lbz 5, 0x53(4)                  # testing: a log of the state and animation as they change
    slwi 6, 3, 8
    or 6, 6, 5
    lwz 7, {{FX_LOG_LAST}}(28)
    cmpw 6, 7
    beq aev_logged
    stw 6, {{FX_LOG_LAST}}(28)
    lwz 7, {{FX_LOG_N}}(28)
    addi 8, 7, 1
    stw 8, {{FX_LOG_N}}(28)
    clrlwi 7, 7, 28
    slwi 7, 7, 2
    add 7, 7, 28
    lwz 8, {{FX_TICK}}(28)
    slwi 8, 8, 16
    or 6, 6, 8
    stw 6, {{FX_LOG}}(7)
aev_logged:
    lwz 6, {{FX_PREV_ANIM}}(28)
    stw 5, {{FX_PREV_ANIM}}(28)
    lwz 4, {{FX_PREV_STATE}}(28)
    cmpwi 3, {SWING_STATE}
    bne aev_other
    cmpw 3, 4                       # a swing: the state entered, or the next animation of a combo
    bne aev_swing
    cmpw 5, 6
    beq aev_out
aev_swing:
    cmpwi 30, {FIREBOMB}            # Fire-Bomb: the combo's third swing throws the fireball
    bne aev_mega
    cmpwi 5, {COMBO_THIRD}
    bne aev_out
    li 4, {ARC_FRAMES}
    stw 4, {{FX_ARC}}(28)
    bl ar_ball_add
    b aev_out
aev_other:
    cmpw 3, 4
    beq aev_out
    cmpwi 3, {STRIKE_STATE}
    beq aev_mega
    cmpwi 3, {THROW_STATE}
    bne aev_out
aev_mega:
    cmpwi 30, {SHARDBLAST}          # Mega-Bomb (and Shardblast) glowing: the swing lets it go
    beq aev_charged
    cmpwi 30, {MEGABOMB}
    bne aev_out
aev_charged:
    lwz 4, {{FX_CHARGE}}(28)
    cmpwi 4, {MEGA_CHARGE}
    blt aev_out
    li 4, 0
    stw 4, {{FX_CHARGE}}(28)
    cmpwi 30, {SHARDBLAST}
    bne aev_blast
    bl ar_hail                      # Shardblast: the hail of shards (models.py)
    addi 3, 1, 0x80
    lfs 1, {{P_ZERO}}(29)
    bl ar_ahead
    lfs 0, 0x88(1)
    lfs 1, {{P_BALL_UP}}(29)
    fadds 0, 0, 1
    stfs 0, 0x88(1)
    addi 3, 1, 0x80
    bl ar_flash
    addi 3, 1, 0x80{_colours(4, 5, "DEBRIS")}
    li 6, 14
    lfs 1, {{P_GOO_SPEED}}(29)
    lfs 2, {{P_BURST_UP}}(29)
    bl ar_burst
    addi 3, 28, {{FX_FOOT}}
    lfs 1, {{P_MEGA_R}}(29){_colours(4, 5, "CRYSTAL")}
    bl ar_ring
    b aev_out
aev_blast:
    addi 3, 1, 0x80
    lfs 1, {{P_MEGA_AHEAD}}(29)
    bl ar_ahead
    addi 3, 1, 0x80
    lfs 1, {{P_MEGA_R}}(29)
    lfs 2, {{P_MEGA_D}}(29)
    li 4, 0
    li 5, 0
    li 6, 0
    bl ar_area
    addi 3, 1, 0x80
    lfs 1, {{P_MEGA_R}}(29){_colours(4, 5, "MEGA")}
    bl ar_ring
    addi 3, 1, 0x80{_colours(4, 5, "MEGA")}
    li 6, 10
    lfs 1, {{P_BLAST_SPREAD}}(29)
    bl ar_puffs
    addi 3, 1, 0x80{_colours(4, 5, "MEGA_BLAST")}
    li 6, 6
    lfs 1, {{P_BLAST_SPREAD}}(29)
    bl ar_puffs
    addi 3, 1, 0x80{_colours(4, 5, "SMOKE")}
    li 6, 4
    lfs 1, {{P_BLAST_SPREAD}}(29)
    bl ar_puffs
aev_out:
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_ball_add:                        # Fire-Bomb's fireball: from ahead of him, flying where he faces
    addi 5, 28, {{FX_BALL}}
    li 6, {BALL_SLOTS}
arba_find:
    lwz 8, 0x1c(5)
    cmpwi 8, 0
    ble arba_put
    addi 5, 5, {BALL_SIZE}
    addic. 6, 6, -1
    bne arba_find
    blr
arba_put:
    lfs 1, {{P_BALL_AHEAD}}(29)
    lfs 2, {{P_BALL_SPEED}}(29)
    lfs 0, 0x80(27)
    lfs 3, {{FX_FACE}}(28)
    fmadds 0, 3, 1, 0
    stfs 0, 0(5)
    fmuls 3, 3, 2
    stfs 3, 0x10(5)
    lfs 0, 0x84(27)
    lfs 3, {{FX_FACE}} + 4(28)
    fmadds 0, 3, 1, 0
    stfs 0, 4(5)
    fmuls 3, 3, 2
    stfs 3, 0x14(5)
    lfs 0, 0x88(27)
    lfs 3, {{P_BALL_UP}}(29)
    fadds 0, 0, 3
    stfs 0, 8(5)
    stfs 0, 0xc(5)
    lfs 0, {{P_ZERO}}(29)
    stfs 0, 0x18(5)
    li 8, {BALL["frames"]}
    stw 8, 0x1c(5)
    blr

ar_strike:                          # the hyper-strike: as the wrench comes down (its frame passes STRIKE_AT)
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    lwz 3, 0x2084(27)
    lwz 4, {{FX_PREV_STATE}}(28)
    stw 3, {{FX_PREV_STATE}}(28)
    lfs 1, {{HERO_ANIM_FRAME}}(27)
    lfs 2, {{FX_PREV_FRAME}}(28)
    stfs 1, {{FX_PREV_FRAME}}(28)
    lwz 5, {{A_TEST_STRIKE}}(31)    # testing: a strike now
    cmpwi 5, 0
    beq afs_check
    li 5, 0
    stw 5, {{A_TEST_STRIKE}}(31)
    b afs_now
afs_check:
    cmpwi 3, {STRIKE_STATE}
    bne afs_out
    lfs 0, {{P_STRIKE_AT}}(29)
    fcmpu 0, 1, 0                   # now at or past it
    blt afs_out
    cmpwi 4, {STRIKE_STATE}
    bne afs_now                     # (the first frame of the state counts as before it)
    fcmpu 0, 2, 0
    bge afs_out
afs_now:{_strikes()}
afs_out:
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_mega_glow:                       # Mega-Bomb (or Shardblast) charged: red puffs about Ratchet
    cmpwi 30, {MEGABOMB}
    beq amg_go
    cmpwi 30, {SHARDBLAST}
    bnelr
amg_go:
    lwz 3, {{FX_CHARGE}}(28)
    cmpwi 3, {MEGA_CHARGE}
    bltlr
    lwz 3, {{FX_TICK}}(28)
    andi. 3, 3, 3
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    addi 3, 1, 0x80
    lfs 1, {{P_ZERO}}(29)
    bl ar_ahead
    lfs 0, 0x88(1)                  # about his middle
    lfs 1, {{P_BALL_UP}}(29)
    fadds 0, 0, 1
    stfs 0, 0x88(1)
    addi 3, 1, 0x80{_colours(4, 5, "MEGA")}
    li 6, 1
    lfs 1, {{P_BLAST_SPREAD}}(29)
    bl ar_puffs
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

ar_chameleon:                       # Chameleon moving: he fades and shots miss; else back to as he was
    lwz 3, 0x2080(27)
    li 4, 0x80                      # the alpha to go to
    li 5, 0
    cmpwi 30, {CHAMELEON}
    bne ach_ease
    lfs 1, {{HERO_SPEED}}(27)
    lfs 2, {{P_CHAM_SPEED}}(29)
    fcmpu 0, 1, 2
    ble ach_ease
    li 4, {CHAM_ALPHA}
    li 5, 1
ach_ease:
    stw 5, {{FX_DODGE}}(28)
    lwz 6, {{FX_ALPHA}}(28)
    cmpwi 6, 0
    bne ach_have
    li 6, 0x80                      # (a new level: opaque)
ach_have:
    cmpw 6, 4
    bne ach_move
    cmpwi 4, 0x80
    stw 6, {{FX_ALPHA}}(28)
    beqlr                           # opaque and staying so: the game's own alpha is left alone
    b ach_put
ach_move:
    blt ach_up
    addi 6, 6, -{CHAM_STEP}
    cmpw 6, 4
    bge ach_put
    mr 6, 4
    b ach_put
ach_up:
    addi 6, 6, {CHAM_STEP}
    cmpw 6, 4
    ble ach_put
    mr 6, 4
ach_put:
    stw 6, {{FX_ALPHA}}(28)
    stb 6, {{MOBY_ALPHA}}(3)
    lwz 3, {{HERO_WRENCH}}(27)      # and the wrench
    cmpwi 3, 0
    beqlr
    stb 6, {{MOBY_ALPHA}}(3)
    blr

ar_tick:                            # burning, frozen, zones and fireballs, a frame on
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 31, 0x70(1)
    std 26, 0x78(1)
    std 25, 0x80(1)
    addi 31, 28, {{FX_BURN}}
    li 26, {BURN_SLOTS}
art_burn:
    lwz 3, 0(31)
    cmpwi 3, 0
    beq art_burn_next
    lhz 4, 0xa6(3)                  # still the moby it was, and alive
    lwz 5, 0xc(31)
    cmpw 4, 5
    bne art_burn_off
    bl ar_enemy
    cmpwi 3, 0
    beq art_burn_off
    lwz 4, 4(31)
    addic. 4, 4, -1
    stw 4, 4(31)
    ble art_burn_off
    andi. 5, 4, 3                   # flames every 4 frames
    bne art_burn_hit
    lwz 3, 0(31)
    addi 3, 3, 0x10{_colours(4, 5, "FIRE")}
    lwz 6, 8(31)
    cmpwi 6, {BURN_FIRE}
    beq art_flame
    li 4, {KIND["SLUDGE"]}                    # Stalker's and the poison: sludge
art_flame:
    li 6, 1
    lfs 1, {{P_PUFF_SPREAD}}(29)
    bl ar_puffs
art_burn_hit:
    lwz 4, 4(31)
    lwz 6, 8(31)
    li 5, {BURN[BURN_FIRE][1]}
    cmpwi 6, {BURN_STALKER}
    bne art_burn_every
    li 5, {BURN[BURN_STALKER][1]}
art_burn_every:
    divw 7, 4, 5
    mullw 7, 7, 5
    cmpw 7, 4
    bne art_burn_next
    lwz 3, 0(31)
    lfs 1, {{P_BURN_D{BURN_FIRE}}}(29)
    cmpwi 6, {BURN_STALKER}
    bne art_burn_dmg
    lfs 1, {{P_BURN_D{BURN_STALKER}}}(29)
art_burn_dmg:
    bl ar_hit
    b art_burn_next
art_burn_off:
    li 4, 0
    stw 4, 0(31)
art_burn_next:
    addi 31, 31, {BURN_SIZE}
    addic. 26, 26, -1
    bne art_burn
    addi 31, 28, {{FX_FROZE}}
    li 26, {FROZE_SLOTS}
art_froze:
    lwz 3, 0(31)
    cmpwi 3, 0
    beq art_froze_next
    bl ar_enemy                     # killed while frozen: its ice goes (models.py)
    cmpwi 3, 0
    bne art_froze_alive
    lwz 3, 0(31)
    bl ar_models_end
art_froze_alive:
    lwz 3, 0(31)
    lwz 4, 4(31)
    addic. 4, 4, -1
    stw 4, 4(31)
    andi. 5, 4, 7
    bne art_froze_time
    addi 3, 3, 0x10                 # frost{_colours(4, 5, "SNOW")}
    li 6, 1
    lfs 1, {{P_PUFF_SPREAD}}(29)
    bl ar_puffs
art_froze_time:
    lwz 4, 4(31)
    cmpwi 4, 0
    bgt art_froze_next
    lwz 3, 0(31)                    # thaw, if it is still the moby we froze
    addi 5, 28, {{FX_NOP}}
    lwz 6, 0x74(3)
    cmplw 6, 5
    bne art_froze_off
    lwz 6, 8(31)
    stw 6, 0x74(3)
    lhz 6, 0x34(3)
    lwz 7, 0xc(31)
    andi. 7, 7, 0x40
    rlwinm 6, 6, 0, 26, 24          # clear 0x40, then put back what it was
    or 6, 6, 7
    sth 6, 0x34(3)
art_froze_off:
    li 4, 0
    stw 4, 0(31)
art_froze_next:
    addi 31, 31, {FROZE_SIZE}
    addic. 26, 26, -1
    bne art_froze
    addi 31, 28, {{FX_BALL}}
    li 26, {BALL_SLOTS}
art_ball:
    lwz 4, 0x1c(31)
    cmpwi 4, 0
    ble art_ball_next
    addi 4, 4, -1
    stw 4, 0x1c(31)
    lfs 0, 0(31)                    # on along its way
    lfs 1, 0x10(31)
    fadds 0, 0, 1
    stfs 0, 0(31)
    lfs 0, 4(31)
    lfs 1, 0x14(31)
    fadds 0, 0, 1
    stfs 0, 4(31)
    mr 3, 31{_colours(4, 5, "FIREBALL")}
    li 6, 2
    lfs 1, {{P_PUFF_SPREAD}}(29)
    bl ar_puffs
    lwz 4, 0x1c(31)
    cmpwi 4, 0
    ble art_ball_blast              # at the end of its way
    mr 3, 31
    lfs 1, {{P_BALL_REACH}}(29)
    li 6, 1
    bl ar_area
    cmpwi 3, 0
    beq art_ball_next
art_ball_blast:
    li 4, 0
    stw 4, 0x1c(31)
    mr 3, 31
    lfs 1, {{P_BALL_R}}(29)
    lfs 2, {{P_BALL_D}}(29)
    li 4, {BURN_FIRE}
    li 5, 0
    li 6, 0
    bl ar_area
    mr 3, 31
    lfs 1, {{P_BALL_R}}(29){_colours(4, 5, "FIRE")}
    bl ar_ring
    mr 3, 31{_colours(4, 5, "FIRE")}
    li 6, 10
    lfs 1, {{P_BLAST_SPREAD}}(29)
    bl ar_puffs
    mr 3, 31{_colours(4, 5, "SMOKE")}
    li 6, 4
    lfs 1, {{P_BLAST_SPREAD}}(29)
    bl ar_puffs
art_ball_next:
    addi 31, 31, {BALL_SIZE}
    addic. 26, 26, -1
    bne art_ball
    ld 31, 0x70(1)
    ld 26, 0x78(1)
    ld 25, 0x80(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

armor_deal:                         # jump hook at DEAL_HOOK (r3 target, r4 source, r5 flags, f1 damage):
    andis. 0, 5, {{WRENCH_FLAG_HI}} #   Stalker's wrench passes through enemies
    beq ad2_go
    lis 9, {{STATE_HA}}
    addi 9, 9, {{STATE_LO}}
    lbz 10, {{A_SET}}(9)
    cmpwi 10, {STALKER}
    bne ad2_go
    lwz 10, {{A_BASE}}(9)
    cmpwi 10, 0
    beq ad2_go
    addi 10, 10, {{B_FX}}
    lwz 10, {{FX_DEALING}}(10)
    cmpwi 10, 0
    bne ad2_go                      # the powers' own
    lis 10, {{HERO_HA}}
    addi 10, 10, {{HERO_LO}}
    lwz 11, 0x2080(10)
    cmplw 4, 11
    beq ad2_ours
    lwz 11, {{HERO_WRENCH}}(10)
    cmplw 4, 11
    bne ad2_go
ad2_ours:
    lwz 11, 0x24(3)                 # at an enemy (crates still break)
    cmpwi 11, 0
    beq ad2_go
    lha 11, 0x46(11)
    cmpwi 11, {{TARGET_KIND}}
    bne ad2_go
    lis 11, {{POOL_HA}}
    addi 11, 11, {{POOL_LO}}
    lfs 1, {{P_ZERO}}(11)
ad2_go:
    stdu 1, -0x40(1)
    b {{DEAL_BACK}}
"""


def zones_code():
    """The zones (FX_ZONE): made by ar_zone_add, a frame on in ar_zones; and the smaller powers' routines
    (from armor_powers: r31 STATE, r30 set, r29 pool, r28 FX block, r27 hero), and armor_hud."""
    add, tick = [], []
    for k, (frames, r, d, every, burn, freeze, puff, puff_every) in ZONE.items():
        add.append(f"""
    cmpwi 4, {k}
    bne aza_{k}""")
        if k == ZONE_SLUDGE:                    # the puddle and splats about it
            add.append(f"""
    mr 3, 31
    li 4, {KIND["PUDDLE"]}
    lfs 1, {{P_PUDDLE_R}}(29)
    lfs 2, {{P_ONE}}(29)
    lfs 3, {{P_ZERO}}(29)
    lfs 4, {{P_ONE}}(29)
    bl ar_flat
    mr 3, 31
    li 4, {KIND["SPLAT"]}
    li 6, 9
    lfs 1, {{P_SPLAT_NEAR}}(29)
    lfs 2, {{P_SPLAT_FAR}}(29)
    li 5, 0
    bl ar_splats""")
        elif k == ZONE_GOO:
            add.append(f"""
    mr 3, 31
    li 4, {KIND["PUDDLE"]}
    lfs 1, {{P_ZONE_R{k}}}(29)
    lfs 2, {{P_ONE}}(29)
    lfs 3, {{P_ZERO}}(29)
    lfs 4, {{P_ONE}}(29)
    bl ar_flat""")
        elif k == ZONE_CRYSTAL:                 # the violet crystal (models.py)
            add.append(f"""
    mr 3, 31
    mr 4, 31
    li 5, {frames}
    bl ar_formation
    mr 3, 31
    bl ar_flash""")
        elif k == ZONE_BUBBLE:                  # the bubble swelling (models.py), goo splats about it
            add.append(f"""
    mr 3, 31
    li 4, {BUBBLE}
    li 5, {frames + 2}
    mr 6, 31
    lfs 1, {{P_BUBBLE_SIZE}}(29)
    bl ar_model_one
    mr 3, 31
    li 4, {KIND["SPLAT"]}
    li 6, 7
    lfs 1, {{P_POP_NEAR}}(29)
    lfs 2, {{P_SPLAT_NEAR}}(29)
    li 5, 0
    bl ar_splats""")
        elif k == ZONE_BEACON:                  # the beacon, a flash, its first wave
            add.append(f"""
    mr 3, 31
    li 4, {BEACON}
    li 5, {frames}
    mr 6, 31
    lfs 1, {{P_BEACON_SIZE}}(29)
    bl ar_model_one
    mr 3, 31                        # a small flare on the ground (not the Electroshock pillar)
    li 4, {KIND["BEACON_FLARE"]}
    li 6, 2
    lfs 1, {{P_ZERO}}(29)
    bl ar_puffs
    mr 3, 31
    bl ar_beacon_wave""")
        elif k == ZONE_ICEWALL:                 # the wall of ice about him (models.py)
            add.append("""
    mr 3, 31
    bl ar_ice_wall""")
        add.append(f"""
    b aza_done
aza_{k}:""")
        # a frame on
        tick.append(f"""
    cmpwi 25, {k}
    bne azt_{k}""")
        if puff:
            tick.append(f"""
    lwz 4, 0x10(31)
    li 5, {puff_every}
    divwu 6, 4, 5
    mullw 6, 6, 5
    cmpw 6, 4
    bne azt_{k}_puffed
    mr 3, 31
    li 4, {KIND[puff]}
    li 6, 1
    lfs 1, {{P_PUFF_SPREAD}}(29)
    bl ar_puffs
azt_{k}_puffed:""")
        if k == ZONE_BEACON:
            tick.append(f"""
    lwz 4, 0x10(31)
    li 5, {BEACON_EVERY}
    divwu 6, 4, 5
    mullw 6, 6, 5
    cmpw 6, 4
    bne azt_{k}_waved
    mr 3, 31
    bl ar_beacon_wave
azt_{k}_waved:""")
        if every:
            tick.append(f"""
    lwz 4, 0x10(31)
    li 5, {every}
    divwu 6, 4, 5
    mullw 6, 6, 5
    cmpw 6, 4
    bne azt_{k}_hit
    mr 3, 31
    lfs 1, {{P_ZONE_R{k}}}(29)
    lfs 2, {{P_ZONE_D{k}}}(29)
    li 4, {burn}
    li 5, {freeze}
    li 6, 0
    bl ar_area""")
            if k == ZONE_CRYSTAL:               # fragile: an enemy coming into it shatters it
                tick.append(f"""
    cmpwi 3, 0
    beq azt_{k}_hit
    li 4, 0
    stw 4, 0x10(31)
    mr 3, 31
    bl ar_models_end
    mr 3, 31
    bl ar_flash
    mr 3, 31
    li 4, {KIND["PURPLE_SMOKE"]}
    li 6, 4
    lfs 1, {{P_BURST_SPEED}}(29)
    lfs 2, {{P_ZERO}}(29)
    bl ar_burst
    b azt_next""")
            tick.append(f"""
azt_{k}_hit:""")
        tick.append(f"""
    lwz 4, 0x10(31)
    cmpwi 4, 0
    bgt azt_next""")
        if k == ZONE_BUBBLE:                    # it bursts: burning sludge about it
            tick.append(f"""
    mr 3, 31
    lfs 1, {{P_ZONE_R{k}}}(29)
    lfs 2, {{P_ZONE_D{k}}}(29)
    li 4, {BURN_FIRE}
    li 5, 0
    li 6, 0
    bl ar_area
    mr 3, 31
    bl ar_models_end
    mr 3, 31
    li 4, {KIND["GOO_BLOB"]}
    li 6, 16
    lfs 1, {{P_GOO_SPEED}}(29)
    lfs 2, {{P_GOO_UP}}(29)
    bl ar_burst
    mr 3, 31
    li 4, {KIND["SPLAT"]}
    li 6, 12
    lfs 1, {{P_POP_NEAR}}(29)
    lfs 2, {{P_POP_FAR}}(29)
    li 5, {BURN[BURN_FIRE][0]}
    bl ar_splats
    mr 3, 31
    li 4, {KIND["PUDDLE"]}
    lfs 1, {{P_ONE}}(29)
    lfs 2, {{P_ONE}}(29)
    lfs 3, {{P_ZERO}}(29)
    lfs 4, {{P_ONE}}(29)
    bl ar_flat
    mr 3, 31
    li 4, {KIND["FIRE"]}
    li 6, 6
    lfs 1, {{P_BLAST_SPREAD}}(29)
    bl ar_puffs""")
        else:
            tick.append("""
    mr 3, 31
    bl ar_models_end""")
        tick.append(f"""
    b azt_next
azt_{k}:""")
    waves = []
    for i, (burn, ring, look) in enumerate(BEACON_WAVES):
        waves.append(f"""
    cmpwi 4, {i}
    bne abw_{i}
    mr 3, 31
    li 4, {KIND[ring]}
    lfs 1, {{P_ONE}}(29)
    lfs 2, {{P_ONE}}(29)
    lfs 3, {{P_ZERO}}(29)
    lfs 4, {{P_ONE}}(29)
    bl ar_flat
    mr 3, 31
    lfs 1, {{P_ZONE_R{ZONE_BEACON}}}(29)
    lfs 2, {{P_ZONE_D{ZONE_BEACON}}}(29)
    li 4, {burn}
    li 5, 0
    li 6, 0
    bl ar_area
    b abw_out
abw_{i}:""")
    return """
# ar_zone_add (r3 centre vec4, r4 kind) -> r3 the zone, 0 = none free: a zone there, and what it makes
ar_zone_add:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 31, 0x70(1)
    addi 5, 28, {FX_ZONE}
    li 6, {ZONE_SLOTS}
aza_find:
    lwz 8, 0x10(5)
    cmpwi 8, 0
    ble aza_put
    addi 5, 5, {ZONE_SIZE}
    addic. 6, 6, -1
    bne aza_find
    li 3, 0
    b aza_out
aza_put:
    mr 31, 5
    lwz 8, 0(3)
    stw 8, 0(31)
    lwz 8, 4(3)
    stw 8, 4(31)
    lwz 8, 8(3)
    stw 8, 8(31)
    lwz 8, 0xc(3)
    stw 8, 0xc(31)
    stw 4, 0x14(31)
    li 8, 0
    stw 8, 0x18(31)""" + "".join(
        f"""
    cmpwi 4, {k}
    bne azf_{k}
    li 8, {frames}
    b azf_put
azf_{k}:""" for k, (frames, *_rest) in ZONE.items()) + """
    li 8, 1
azf_put:
    stw 8, 0x10(31)""" + "".join(add) + """
aza_done:
    mr 3, 31
aza_out:
    ld 31, 0x70(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_zones (every frame): each zone a frame on: its puffs, its damage, and at its end what it does then
ar_zones:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 31, 0x70(1)
    std 26, 0x78(1)
    std 25, 0x80(1)
    addi 31, 28, {FX_ZONE}
    li 26, {ZONE_SLOTS}
azt_loop:
    lwz 4, 0x10(31)
    cmpwi 4, 0
    ble azt_next
    addi 4, 4, -1
    stw 4, 0x10(31)
    lwz 25, 0x14(31)                # its kind""" + "".join(tick) + """
azt_next:
    addi 31, 31, {ZONE_SIZE}
    addic. 26, 26, -1
    bne azt_loop
    ld 31, 0x70(1)
    ld 26, 0x78(1)
    ld 25, 0x80(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_beacon_wave (r3 the beacon's zone): its next wave (electric, fire, sludge by turns)
ar_beacon_wave:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 31, 0x70(1)
    mr 31, 3
    lwz 4, 0x18(31)
    addi 5, 4, 1
    cmpwi 5, 3
    blt abw_count
    li 5, 0
abw_count:
    stw 5, 0x18(31)""" + "".join(waves) + """
abw_out:
    ld 31, 0x70(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_flash (r3 place vec4): a bright flash standing up from there (the strikes' impact)
ar_flash:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 31, 0x70(1)
    std 26, 0x78(1)
    lwz 4, 0(3)
    stw 4, 0x80(1)
    lwz 4, 4(3)
    stw 4, 0x84(1)
    lwz 4, 8(3)
    stw 4, 0x88(1)
    li 26, {FLASH_COUNT}               # a column of glows: Size Matters' tall magenta-white pillar
afl2_next:
    addi 3, 1, 0x80
    li 4, {KIND_FLASH}
    li 6, 1
    lfs 1, {P_PUFF_SPREAD}(29)
    bl ar_puffs
    lfs 0, 0x88(1)
    lfs 1, {P_FLASH_STEP}(29)
    fadds 0, 0, 1
    stfs 0, 0x88(1)
    addic. 26, 26, -1
    bne afl2_next
    ld 31, 0x70(1)
    ld 26, 0x78(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_contact: Wildfire, what touches him catches fire
ar_contact:
    cmpwi 30, {WILDFIRE}
    bnelr
    lwz 3, {FX_TICK}(28)
    li 4, {CONTACT_EVERY}
    divwu 5, 3, 4
    mullw 5, 5, 4
    cmpw 5, 3
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    addi 3, 27, 0x80
    lfs 1, {P_CONTACT_R}(29)
    lfs 2, {P_ZERO}(29)
    li 4, {BURN_FIRE}
    li 5, 0
    li 6, 0
    bl ar_area
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# ar_throw: Sludge, the thrown wrench leaves goo where it flies
ar_throw:
    cmpwi 30, {SLUDGE}
    bne ath_reset
    lwz 3, 0x2084(27)
    cmpwi 3, {THROW_STATE}
    bne ath_reset
    lwz 3, {FX_THROW}(28)
    addi 3, 3, 1
    stw 3, {FX_THROW}(28)
    li 4, {THROW_GOO_EVERY}
    divwu 5, 3, 4
    mullw 5, 5, 4
    cmpw 5, 3
    bnelr
    lwz 3, {HERO_WRENCH}(27)
    cmpwi 3, 0
    beqlr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    lwz 4, 0x10(3)                  # under the wrench, on his ground
    stw 4, 0x70(1)
    lwz 4, 0x14(3)
    stw 4, 0x74(1)
    lwz 4, {FX_FOOT} + 8(28)
    stw 4, 0x78(1)
    stw 4, 0x7c(1)
    addi 3, 1, 0x70
    li 4, {ZONE_GOO}
    bl ar_zone_add
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr
ath_reset:
    li 3, 0
    stw 3, {FX_THROW}(28)
    blr

# ar_flame_arc: Fire-Bomb's third swing, a big flame along the wrench's way
ar_flame_arc:
    lwz 3, {FX_ARC}(28)
    cmpwi 3, 0
    blelr
    addi 3, 3, -1
    stw 3, {FX_ARC}(28)
    lwz 3, {HERO_WRENCH}(27)
    cmpwi 3, 0
    beqlr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    li 4, {WRENCH_JOINT}
    addi 5, 1, 0x70
    bl {JOINT_POSITION}
    addi 3, 1, 0x70
    li 4, {KIND_FLAME_ARC}
    li 6, 2
    lfs 1, {P_PUFF_SPREAD}(29)
    bl ar_puffs
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

# armor_hud (chained at HUD_HOOK, the end of a frame's update: a moby's light set there is the one it is
# drawn with; r30/r31 are the HUD's): the models' lights (the decoy's pink), Chameleon moving: a dark
# silhouette; Mega-Bomb (Shardblast) charged, "when the armour is glowing": his light pulses towards orange
armor_hud:
    lis 11, {STATE_HA}
    addi 11, 11, {STATE_LO}
    lwz 4, {A_BASE}(11)
    cmpwi 4, 0
    beq armor_hud_next
    addi 4, 4, {B_FX}
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lwz 6, 0x2080(6)
    cmpwi 6, 0
    beq armor_hud_next
    addi 7, 4, {FX_MOBS}
    li 8, {MOB_SLOTS}
ahm_loop:
    lwz 9, {MOB_MOBY}(7)
    cmpwi 9, 0
    beq ahm_more
    lbz 10, {MOB_KIND}(7)
    slwi 10, 10, 4
    lis 3, {TUNE_HA}
    addi 3, 3, {TUNE_LO} + {TUNE_MODELS} + 12
    lwzx 10, 3, 10
    cmpwi 10, 0
    beq ahm_more
    stw 10, {MOBY_LIGHT}(9)
ahm_more:
    addi 7, 7, {MOB_SIZE}
    addic. 8, 8, -1
    bne ahm_loop
    lbz 3, {A_SET}(11)
    cmpwi 3, {CHAMELEON}
    bne ahu_mega
    lwz 5, {FX_ALPHA}(4)            # fading (moving): dark
    cmpwi 5, 0
    beq armor_hud_next
    cmpwi 5, 0x80
    bge armor_hud_next
    lis 7, {CHAM_LIGHT_HI}
    ori 7, 7, {CHAM_LIGHT_LO}
    stw 7, {MOBY_LIGHT}(6)
    b armor_hud_next
ahu_mega:
    cmpwi 3, {MEGABOMB}
    beq ahu_glow
    cmpwi 3, {SHARDBLAST}
    bne armor_hud_next
ahu_glow:
    lwz 5, {FX_CHARGE}(4)
    cmpwi 5, {MEGA_CHARGE}
    blt armor_hud_next
    lwz 5, {FX_TICK}(4)             # a triangle wave over 32 frames
    clrlwi 5, 5, 27
    cmpwi 5, 16
    blt ahu_up
    subfic 5, 5, 31
ahu_up:
    mulli 5, 5, {GLOW_STEP}
    addi 5, 5, {GLOW_BASE}          # r5 = how much
    lwz 7, {MOBY_LIGHT}(6)
    clrlwi 8, 7, 24                 # red
    add 8, 8, 5
    cmplwi 8, 255
    ble ahu_r
    li 8, 255
ahu_r:
    rlwinm 9, 7, 24, 24, 31         # green, half as much
    srwi 10, 5, 1
    add 9, 9, 10
    cmplwi 9, 255
    ble ahu_g
    li 9, 255
ahu_g:
    rlwinm 7, 7, 0, 0, 15           # blue and the rest as they are
    slwi 9, 9, 8
    or 7, 7, 9
    or 7, 7, 8
    stw 7, {MOBY_LIGHT}(6)
armor_hud_next:
    {CHAIN}
"""


CHAM_LIGHT_HI, CHAM_LIGHT_LO = CHAM_LIGHT >> 16, CHAM_LIGHT & 0xFFFF
