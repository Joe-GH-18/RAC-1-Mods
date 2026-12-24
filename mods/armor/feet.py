"""Armor boots over the gear's boots: his feet stay.

While a boot moby is on his feet (hero +0x10e0: the Magneboots, the Grindboots, or the Charge Boots
of mods/chargeboots, which wear the Grindboots' item), RC1 shrinks his feet into the boots: every
frame 0x94470 asks two of the hero's joint controllers (0x721bd0 + 0xb0 each; +0xac the scale
wanted this frame, which the controller update 0x7f608 puts into its manipulator's scale +0x20..+0x28
and then sets back to 1) for 0.01, controller 4 (0x721e90, bone 100: the left foot below the
ankle) and controller 5 (0x721f40, bone 94: the right foot). The armor's boots are skinned to those
bones, so with the gear's boots on (and hidden, mods/armor gear_code) a worn armor boot shrank to
nothing with the foot (the user, 2026-11-05: "when chargeboots are on, his feet are invisible").
Now each of the two requests is left out while that foot wears an armor boot; his own toes under it
are hidden by the armor's cover anyway.
"""

FOOT_REQUESTS = ((0x9495C, 0x9083036C, "armor_foot_left", 4),    # stw r4, 0x36c(r3): controller 4 (left foot)
                 (0x94960, 0xD023041C, "armor_foot_right", 5))   # stfs f1, 0x41c(r3): controller 5 (right foot)


def feet_code():
    out = []
    for _site, _word, label, slot in FOOT_REQUESTS:
        store = "stw 4, 0x36c(3)" if slot == 4 else "stfs 1, 0x41c(3)"
        out.append(f"""
{label}:                     # replaces {store} in 0x94470: the shrink left out under an armor boot
    lis 5, {{STATE_HA}}
    addi 5, 5, {{STATE_LO}}
    lbz 6, {{A_EQUIP}} + {slot}(5)
    cmpwi 6, 0
    bnelr
    {store}
    blr
""")
    return "".join(out)
