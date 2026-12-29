"""What the armor does: Size Matters' protection, and its sets.

Size Matters' rules (read in its level code, LVL/LEVEL_01.REL +0x20cba4: 13 records {helmet,
body, gloves, boots, bonus}, set numbers 1..7 in its own order Wildfire, Sludge Mk. 9, Crystallix,
Electroshock, Mega-Bomb, Hyperborean, Chameleon): every piece protects by its set's share
(PIECE_SHARE), and the pieces that make one of the 13 sets add its bonus. These give exactly the
sets' protection the guides list (Wildfire 28%, Sludge 42%, Crystallix 56%, Electroshock 74%,
Mega-Bomb 84%, Hyperborean 92%, Chameleon 96%, Wildburst 36%, Fire-Bomb 84%, Triple Wave 64%,
Ice II 92%, Stalker 96%, Shock Crystal 64%). The six combination sets are pieces of different
sets; a seventh in the game's texts (Shardblast) is not in the table: the mod adds it as a 14th
(Mega-Bomb helmet, body, boots and Crystallix gloves, 84%).

RC1 takes health off only through 0x7f530 (r3 the health to lose, at most 1 a hit; it is
called from the hurt states), so the protection is kept as a share: each hit adds (1 - share) to
A_DMG_ACC and costs a point only when that reaches 1 (DAMAGE_HOOK; the hit's knockback and
animation are the game's). A_DR and A_SET (1..14 as SET_TABLE, 0 none) are worked out whenever
what is worn changes (armor_stats, from armor_apply).
"""
from ..game import *  # noqa: F401,F403

# Size Matters' set numbers -> the mod's (mods/armor SETS: Wildfire, Crystal, Electroshock, Sludge,
# Megabomb, Hyperborean, Chameleon; 1-based)
SM_TO_MOD = {1: 1, 2: 4, 3: 2, 4: 3, 5: 5, 6: 6, 7: 7}
PIECE_SHARE_SM = (0.05, 0.09, 0.12, 0.16, 0.21, 0.23, 0.24)   # by Size Matters' set number
SET_TABLE_SM = (           # helmet, body, gloves, boots (Size Matters' numbers), bonus, name
    (1, 1, 1, 1, 0.08, "Wildfire"), (2, 2, 2, 2, 0.06, "Sludge Mk. 9"), (3, 3, 3, 3, 0.08, "Crystallix"),
    (4, 4, 4, 4, 0.10, "Electroshock"), (5, 5, 5, 5, 0.0, "Mega-Bomb"), (6, 6, 6, 6, 0.0, "Hyperborean"),
    (7, 7, 7, 7, 0.0, "Chameleon"), (5, 5, 1, 5, 0.16, "Fire-Bomb"), (4, 3, 3, 4, 0.08, "Shock Crystal"),
    (2, 1, 1, 1, 0.12, "Wildburst"), (1, 4, 2, 4, 0.18, "Triple Wave"), (3, 6, 6, 6, 0.11, "Ice II"),
    (1, 7, 2, 7, 0.34, "Stalker"),
    # not in Size Matters' table: its texts describe it (Mega-Bomb energy with Crystallix seeds);
    # pieces as Fire-Bomb's with Crystallix gloves, protection as Fire-Bomb's (84%)
    (5, 5, 3, 5, 0.09, "Shardblast"))
PIECE_SHARE = tuple(PIECE_SHARE_SM[[sm for sm, mod in SM_TO_MOD.items() if mod == m][0] - 1] for m in range(1, 8))
SET_TABLE = tuple(tuple(SM_TO_MOD[x] for x in row[:4]) + row[4:] for row in SET_TABLE_SM)
DR_MAX = 0.96
STAT_SLOTS = (0, 1, 2, 4)  # helmet, body, left glove, left foot: Size Matters' four pieces

DAMAGE_HOOK = 0x7F530      # stdu r1, -0x70(r1): the top of "lose health" (r3)
DAMAGE_HOOK_WORD = 0xF821FF91
DAMAGE_BACK = DAMAGE_HOOK + 4
A_DR, A_SET, A_DMG_ACC = 0x3CC, 0x3D0, 0x3D4
A_TEST_HIT, A_TEST_STRIKE = 0x3D8, 0x3DC  # testing (tools/peek.py): a moby to have the set's on-hit power on, 1 = a hyper-strike now


def powers_pool():
    return dict(ZERO=0.0, ONE=1.0, DR_MAX=DR_MAX, PIECE_SHARE=PIECE_SHARE,
                SET_BONUS=tuple(row[4] for row in SET_TABLE))


def stats_code():
    out = ["""
armor_stats:                        # (r31 STATE) A_DR and A_SET from what is worn; leaf, r5-r8, f1, f2
    lis 5, {POOL_HA}
    addi 5, 5, {POOL_LO}
    lfs 1, {P_ZERO}(5)"""]
    for slot in STAT_SLOTS:
        out.append(f"""
    lbz 6, {{A_EQUIP}} + {slot}(31)
    addi 6, 6, -1
    cmplwi 6, 6
    bgt as_piece{slot}
    slwi 6, 6, 2
    addi 7, 5, {{P_PIECE_SHARE}}
    lfsx 2, 7, 6
    fadds 1, 1, 2
as_piece{slot}:""")
    out.append("""
    li 8, 0""")
    for k, row in enumerate(SET_TABLE):
        out.append(f"""
    lbz 6, {{A_EQUIP}}(31)
    cmpwi 6, {row[0]}
    bne as_set{k}
    lbz 6, {{A_EQUIP}} + 1(31)
    cmpwi 6, {row[1]}
    bne as_set{k}
    lbz 6, {{A_EQUIP}} + 2(31)
    cmpwi 6, {row[2]}
    bne as_set{k}
    lbz 6, {{A_EQUIP}} + 4(31)
    cmpwi 6, {row[3]}
    bne as_set{k}
    li 8, {k + 1}
    lfs 2, {{P_SET_BONUS}} + {4 * k}(5)
    fadds 1, 1, 2
    b as_found
as_set{k}:""")
    out.append("""
as_found:
    lfs 2, {P_DR_MAX}(5)
    fcmpu 0, 1, 2
    ble as_capped
    fmr 1, 2
as_capped:
    stfs 1, {A_DR}(31)
    stb 8, {A_SET}(31)
    blr

armor_damage:                       # jump hook at DAMAGE_HOOK (r3 the health to lose): the armor's share
    cmpwi 3, 0
    ble ad_go
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    lwz 5, {A_BASE}(4)
    cmpwi 5, 0
    beq ad_share
    addi 5, 5, {B_FX}               # r5 = the powers' FX block (effects.py)
    lis 7, {RING_INDEX_HA}          # the hit's source: the newest of the last 8 ring entries at Ratchet
    lwz 7, {RING_INDEX_LO}(7)
    lis 8, {HERO_HA}
    addi 8, 8, {HERO_LO}
    lwz 8, 0x2080(8)
    li 9, 8
    li 11, 0
ad_find:
    addi 7, 7, -1
    clrlwi 7, 7, 26
    slwi 10, 7, 6
    lis 12, {RING_HA}
    addi 12, 12, {RING_LO}
    add 10, 10, 12
    lwz 12, 0x34(10)
    cmplw 12, 8
    beq ad_found
    addic. 9, 9, -1
    bne ad_find
    b ad_kind
ad_found:
    lwz 11, 0x20(10)
ad_kind:
    li 12, -1                       # its model's kind (-1: none)
    cmpwi 11, 0
    beq ad_log
    lwz 10, 0x24(11)
    cmpwi 10, 0
    beq ad_log
    lha 12, 0x46(10)
ad_log:
    lwz 9, {FX_HITS_N}(5)           # testing: a log of the hits taken
    addi 10, 9, 1
    stw 10, {FX_HITS_N}(5)
    clrlwi 9, 9, 29
    slwi 9, 9, 3
    add 9, 9, 5
    stw 11, {FX_HITS}(9)
    stw 12, {FX_HITS} + 4(9)
    lbz 6, {A_SET}(4)
    cmpwi 6, {CHAMELEON}            # Chameleon moving: shots miss (an enemy's own body or a hazard does not)
    bne ad_mega
    lwz 9, {FX_DODGE}(5)
    cmpwi 9, 0
    beq ad_share
    cmpwi 12, {TARGET_KIND}
    beq ad_share
    cmpwi 12, {HAZARD_KIND}
    beq ad_share
    li 3, 0
    b ad_go
ad_mega:
    cmpwi 6, {MEGABOMB}             # Mega-Bomb (and Shardblast): every hit taken charges it (effects.py: the blast)
    beq ad_charge
    cmpwi 6, {SHARDBLAST}
    bne ad_share
ad_charge:
    lwz 6, {FX_CHARGE}(5)
    addi 6, 6, 1
    stw 6, {FX_CHARGE}(5)
ad_share:
    lis 5, {POOL_HA}
    addi 5, 5, {POOL_LO}
    lfs 1, {A_DR}(4)
    lfs 2, {P_ZERO}(5)
    fcmpu 0, 1, 2
    ble ad_go                       # no armor
    lfs 2, {P_ONE}(5)
    fsubs 1, 2, 1                   # what gets through
    lfs 0, {A_DMG_ACC}(4)
    fadds 0, 0, 1
    li 3, 0
    fcmpu 0, 0, 2
    blt ad_keep
    fsubs 0, 0, 2
    li 3, 1
ad_keep:
    stfs 0, {A_DMG_ACC}(4)
ad_go:
    stdu 1, -0x70(1)
    b {DAMAGE_BACK}
""")
    return "".join(out)
