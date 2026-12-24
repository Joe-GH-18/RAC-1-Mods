"""Size Matters armor: the seven armor sets of Ratchet & Clank: Size Matters on RC1's Ratchet.

The armor comes from the player's own Size Matters disc image (PS2, SCES_550.19; smdata.py):
seven sets (Wildfire, Crystal, Electroshock, Sludge, Megabomb, Hyperborean, Chameleon) of six
pieces each (helmet, torso, left and right glove, left and right foot), any piece of any set in
each slot. Size Matters' Ratchet has RC1's own skeleton, so the pieces are converted onto RC1's
Ratchet with their own bone weights (smdata.armor_mesh) and drawn as part of his model: his
animations move them, nothing is attached or kept in step.

Ratchet's mesh (model 0, the same vertices and indices in all 19 levels; mesh +0 group count,
+8 groups {texture entry, first index, index count, flags}, +0x10/+0x14 vertex and index buffer
as offsets from the graphics I/O base, +0x18 vertex count, +0x1c the vertices of all groups but
the last) gets, once per boot, buffers of the mod's own in memory taken from the top of the main
heap (the Charge Boots' way, mods/chargeboots/boots.py):
  * vertices: his first 4417 (groups 0-3), all the armor's, his last 48 (group 4, drawn as one
    more group of texture 0), so the two counts keep their meaning
  * indices: his 20568 (those of group 4 moved behind the armor's vertices), then the armor's
and the textures (DXT5, 28: per set helmet, torso, glove, foot) go into the graphics heap behind
texture entries of the mod's own. Each level's loader fixes up his model (LOADER_FIXUP_HOOK);
right after that the mesh is pointed at those buffers and at a group table of the mod's own.
Whenever what is worn changes, armor_apply rebuilds it: his four groups, one group per piece
worn, his last group; and his own triangles under a worn piece are made empty in the index
buffer (COVER: per set and triangle the slots that hide it, made by the Size Matters tools of
this mod's research folder from the converted pieces: a triangle is hidden by a piece when the
piece's surface lies within 0.45 units along its normal, either way, and the feet's boots hide
his feet and toes, bones 95-97 and 101-103).

What is worn is the state block's +0x380 (mods/game.py), taken from the save (EQUIP_SAVE) at
each level load and written back whenever it changes. It is chosen on the pause menu's armor
page (menu.py, page.py); --armor puts something on for tests.
"""
import functools
import os
import struct

from ..game import *  # noqa: F401,F403
from ..rc2 import Extract
from .menu import *  # noqa: F401,F403
from .page import *  # noqa: F401,F403
from .powers import *  # noqa: F401,F403
from .effects import *  # noqa: F401,F403
from .sfx import *  # noqa: F401,F403
from .feet import *  # noqa: F401,F403
from .models import *  # noqa: F401,F403
import smdata

NAME = "armor"
TITLE = "Size Matters Armor"
ABOUT = ("The seven armor sets of Ratchet & Clank: Size Matters on Ratchet, any piece of any set "
         "(needs your Size Matters PS2 disc image).")

SETS = ("Wildfire", "Crystal", "Electroshock", "Sludge", "Megabomb", "Hyperborean", "Chameleon")
SLOTS = ("helmet", "torso", "left glove", "right glove", "left foot", "right foot")
TEXTURE_OF_SLOT = (0, 1, 2, 2, 3, 3)    # per set: helmet, torso, glove, foot (smdata.TEXTURES)
TEXTURES_PER_SET = 4

LOADER_FIXUP_HOOK = 0xDF6C4        # bl MODEL_FIXUP in the level's model loader 0xdf408 (r3 model, r6 class)
MODEL_FIXUP = 0xDBC38              # (r3 model, r4 = 0, r5, r6 class)
COPY = 0x50027C                    # (r3 dst, r4 src, r5 size)
MAIN_HEAP, GRAPHICS_HEAP = 0x90D7C8, 0x90D7EC   # bump allocators: +8 and +0xc the end
GCM_PTR = 0x8FA564                 # -> +0x4a8 the graphics I/O base, +0x4ac the graphics memory base

# Ratchet's mesh, as in all levels
RATCHET_VERTS, RATCHET_MAIN, RATCHET_GROUPS = 4465, 4417, 5
RATCHET_INDICES = 20568
RATCHET_TRIS = RATCHET_INDICES // 3
VERTEX = 0x28

# State block (mods/game.py)
A_EQUIP, A_APPLIED, A_VALID, A_INIT = 0x380, 0x388, 0x38E, 0x38F
A_BASE, A_GFX, A_MESH = 0x390, 0x394, 0x398
# What is worn is kept in the save: 6 bytes in the saved ammunition array (0x96c0ac + 4 * item),
# the Grindboots' int and half of the Hoverboard's (items 0x1d, 0x1e: never in his hand, no
# ammunition; a new game clears the array, so no armor then). The weapon levels and Golden Clank
# use items 0 to 7, the co-op mod the Magneboots' (0x1c).
EQUIP_SAVE = 0x96C0AC + 4 * 0x1D
A_HIDDEN_N, A_HIDDEN, HIDDEN_MAX = 0x39C, 0x3A0, 8   # the gear mobys the mod hid (count, then up to 8)

# Gear under the armor: RC1 puts head and foot items on as mobys of their own (the O2 Mask and
# Pilot's Helmet, classes 0x509/0x50a; the Magneboots 0xad, the Grindboots and Charge Boots 0xc3,
# two each), kept in the four equipment slot structs (hero +0x10b8, 0x50 each, their mobys at
# +0x28..+0x34). They poke through a helmet or boots, so they are hidden while the slot's armor is
# worn; they still do what they do. The game's hide bit (moby +0x34 bit 0x1) alone left them on
# screen (the user, 2026-11-04), so their draw distance (+0x32, u16) is set to 0 as well, the way
# mods/coop/body.py hides backpack Clank; the old one is kept in B_GEAR (a u16 per list place) and
# put back when they are shown again.
SLOT_MOBYS = 0x10B8 + 0x28
SLOT_STRIDE = 0x50
HIDE_BIT = 0x1
DRAW_DISTANCE = 0x32
HEAD_CLASSES = (0x509, 0x50A)

# Test input (for testing without anyone at the pad, and without a pad device the rest of the
# machine would see): every pad read (0x11e2d4, at its six calls PAD_READ_SITES) copies the first
# port with data to PAD; behind it, the buttons in A_TEST_HELD (PAD's bits) are added to the held
# words of PAD's three sets (+0xa0, +0xb0, +0xc0; the menus read the third), and for the next
# A_TEST_PRESS_N reads to their pressed words and to the newest entry of the press history
# (+0xe0, 30 words, the one before u16 +0x8e), which Ratchet's moves read. tools/armorpad.py drives it.
PAD_READ = 0x11E2D4
PAD_READ_SITES = (0x12284, 0x1313C, 0xE14A0, 0xE14BC, 0xE14F8, 0xE1528)
A_TEST_HELD, A_TEST_PRESS_N = 0x3C0, 0x3C4
FOOT_CLASSES = (0xAD, 0xC3)

# Texture entry: one of RC1's own 128x128 DXT5 entries (Ratchet's texture 422 in level 1), with
# +0 the pixels (from the graphics memory base), +4 the mip levels, +0xc 0x80000000 | (levels - 1)
# << 15, +0x18/+0x1a the size put in per texture.
ENTRY = bytes.fromhex("00000000 00088829 00010101 80038000 0000aae4 02063e80 00800080 00100000 00ff0000")
# The icons' entry: RC1's item icons' (64 x 64 DXT5, one level; mods/chargeboots/menu.py ICON_ENTRY).
ICON_ENTRY = bytes.fromhex("00000000 00018829 00010303 80000000 0000aae4 02063e80 00400040 00100000 00ff0000")
ICON_BYTES = 0x1000
TOC = 0x722328                     # the game's TOC, for the descriptors of the mod's own
COVER_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cover.bin")


def options(ap):
    ap.add_argument("--armor", default="none",
                    help="for testing: put this on at the first level load of a boot (into the save): a set's name for "
                         "all of it, six set numbers 0-7 separated by commas (helmet, torso, left glove, right glove, "
                         "left foot, right foot; 0 = none), or 'none' (default: none; the armor page chooses)")


def default_equip(args):
    value = args.armor.strip()
    if value.lower() == "none":
        return bytes(6)
    for i, name in enumerate(SETS):
        if value.lower() == name.lower():
            return bytes([i + 1] * 6)
    parts = [int(x) for x in value.split(",")]
    if len(parts) != 6 or not all(0 <= x <= len(SETS) for x in parts):
        raise SystemExit("--armor: a set's name, 'none', or six numbers 0-7")
    return bytes(parts)


@functools.lru_cache(None)
def extracts():
    first = RATCHET_MAIN
    return (Extract("armor_indices", first), Extract("armor_vertices", first), Extract("armor_textures"),
            Extract("armor_icons", first), Extract("armor_fx"), Extract("armor_fx_models"))


def _align(n, a=0x80):
    return n + (-n % a)


@functools.lru_cache(None)
def layout(vaddr):
    """The embedded data at vaddr and the template fields for it and for the heap block."""
    indices, vertices, textures, icons, fx, fxm = extracts()
    tex = textures.data
    count = len(SETS) * TEXTURES_PER_SET
    pixels_at = 12 * count
    pixels = len(tex) - pixels_at
    icons_at = _align(pixels, 0x80)              # the icons' pixels behind the textures' in the graphics heap
    fx_table = 8 * FX_COUNT + (-8 * FX_COUNT % 0x80)
    fx_at = _align(icons_at + len(icons), 0x80)  # then the effects' (sfx.py)
    entries = bytearray()
    for i in range(count):
        at, w, h, levels, _ = struct.unpack_from(">IHHHH", tex, 12 * i)
        e = bytearray(ENTRY)
        struct.pack_into(">I", e, 0, at)
        struct.pack_into(">H", e, 4, levels)
        struct.pack_into(">I", e, 0xC, 0x80000000 | (levels - 1) << 15)
        struct.pack_into(">HH", e, 0x18, w, h)
        entries += e
    icon_count = len(icons) // ICON_BYTES
    for i in range(icon_count):                  # then the icons' (as RC1's item icons, menu.ICON_ENTRY)
        e = bytearray(ICON_ENTRY)
        struct.pack_into(">I", e, 0, icons_at + ICON_BYTES * i)
        entries += e
    for i in range(FX_COUNT):                    # then the effects' (one level of DXT5 each)
        at, w, h = struct.unpack_from(">IHH", fx.data, 8 * i)
        e = bytearray(ICON_ENTRY)
        struct.pack_into(">I", e, 0, fx_at + at)
        struct.pack_into(">HH", e, 0x18, w, h)
        entries += e
    # then the powers' models' textures (models.py; smdata.armor_fx_models: a table of models
    # {offset, size}, of textures {offset, width, height, levels, 0}, padded to 0x80, the models, the pixels)
    model_count, mtex_count = len(smdata.FX_MODELS), len(smdata.FX_MODEL_TEXTURES)
    fxm_table = 8 * model_count + 12 * mtex_count
    fxm_table += -fxm_table % 0x80
    model_at = [struct.unpack_from(">II", fxm.data, 8 * k) for k in range(model_count)]
    models_bytes = max(at + size for at, size in model_at)
    models_bytes += -models_bytes % 0x80
    mtex_at = _align(fx_at + len(fx) - fx_table, 0x80)
    mpix_bytes = len(fxm) - fxm_table - models_bytes
    for i in range(mtex_count):
        at, w, h, levels, _ = struct.unpack_from(">IHHHH", fxm.data, 8 * model_count + 12 * i)
        e = bytearray(ENTRY)
        struct.pack_into(">I", e, 0, mtex_at + at)
        struct.pack_into(">H", e, 4, levels)
        struct.pack_into(">I", e, 0xC, 0x80000000 | (levels - 1) << 15)
        struct.pack_into(">HH", e, 0x18, w, h)
        entries += e
    with open(COVER_FILE, "rb") as f:
        cover = f.read()
    if len(cover) != len(SETS) * RATCHET_TRIS:
        raise SystemExit("mods/armor/cover.bin: unexpected size")
    pieces = len(SETS) * len(SLOTS)
    armor_verts = len(vertices) // VERTEX
    armor_index_bytes = len(indices) - 8 * pieces

    blob, at = [], {}

    def put(name, piece, size):
        pos = sum(len(p) for p in blob)
        pad = -pos % 0x80
        if pad:
            blob.append(bytes(pad))
        at[name] = vaddr + pos + pad
        blob.append(piece)

    put("ENTRIES", bytes(entries), len(entries))
    put("COVER", cover, len(cover))
    put("PIECES", indices, len(indices))
    put("VERTS", vertices, len(vertices))
    put("TEX", textures, len(textures))
    put("ICONS", icons, len(icons))
    put("FX_PIXELS", fx, len(fx))
    put("FXM", fxm, len(fxm))

    # the block in the main heap
    b = {}
    b["B_ENTRIES"] = 0                           # the textures' entries, then the icons'
    b["B_ICON_ENTRIES"] = 0x24 * count
    b["B_FX_ENTRIES"] = 0x24 * (count + icon_count)
    b["B_GROUPS"] = _align(len(entries), 0x100)
    b["B_LEVEL_GROUPS"] = b["B_GROUPS"] + 0x100
    b["B_SCRATCH"] = b["B_LEVEL_GROUPS"] + 0x80  # where an icon's entry is copied for ICON_DRAW (page.py)
    b["B_FX"] = b["B_SCRATCH"] + 0x80             # what the powers have going on (powers.py)
    b["B_GEAR"] = b["B_FX"] + FX_SIZE            # the hidden gear's draw distances (u16 each, as A_HIDDEN)
    b["B_PTEX_TABLE"] = b["B_GEAR"] + 0x20       # the level's texture table the copies were placed for (sfx.py)
    b["B_PTEX_INDEX"] = b["B_PTEX_TABLE"] + 4    # the index of the first copy
    b["B_PTEX"] = b["B_PTEX_TABLE"] + 0x10       # room for the effects' entries, a whole number of entries from that table
    b["B_MTEX_ENTRIES"] = 0x24 * (count + icon_count + FX_COUNT)
    b["B_ORIG"] = _align(b["B_PTEX"] + 0x24 * (FX_COUNT + 1), 0x20)
    b["B_IB"] = _align(b["B_ORIG"] + 2 * RATCHET_INDICES)
    b["B_IB_ARMOR"] = b["B_IB"] + 2 * RATCHET_INDICES
    b["B_VB"] = _align(b["B_IB_ARMOR"] + armor_index_bytes)
    b["B_VB_ARMOR"] = b["B_VB"] + VERTEX * RATCHET_MAIN
    b["B_VB_TAIL"] = b["B_VB_ARMOR"] + VERTEX * armor_verts
    b["B_MODELS"] = _align(b["B_VB_TAIL"] + VERTEX * (RATCHET_VERTS - RATCHET_MAIN))
    for k, (at_k, _size) in enumerate(model_at):
        b[f"B_MODEL{k}"] = b["B_MODELS"] + at_k
    # the flat effects' axes (sfx.py), one slot per particle: past the 16-bit offsets, on a 64 KiB
    # boundary so that one addis reaches them
    b["B_FLAT"] = _align(b["B_MODELS"] + models_bytes, 0x10000)
    end = b["B_FLAT"] + FLAT_SLOTS * FLAT_SIZE
    main_reserve = _align(end, 0x10000)
    gfx_reserve = _align(mtex_at + mpix_bytes, 0x10000)

    fields = {}
    for name, address in at.items():
        fields.update(pair(name, address))
    fields.update(pair("PIXELS", at["TEX"] + pixels_at))
    fields.update(pair("ARMOR_IDX", at["PIECES"] + 8 * pieces))
    for name, value in b.items():
        fields[name + "_HI"], fields[name + "_LO"] = value >> 16, value & 0xFFFF
        fields[name] = value
    for name, value in dict(PIXELS_SIZE=pixels, ARMOR_V_BYTES=VERTEX * armor_verts, ARMOR_I_BYTES=armor_index_bytes,
                            MAIN_V_BYTES=VERTEX * RATCHET_MAIN, R_INDEX_BYTES=2 * RATCHET_INDICES,
                            VCOUNT=RATCHET_VERTS + armor_verts, VMAIN=RATCHET_MAIN + armor_verts).items():
        fields[name + "_HI"], fields[name + "_LO"] = value >> 16, value & 0xFFFF
    fields.update(MAIN_RESERVE_HI=main_reserve >> 16, GFX_RESERVE_HI=gfx_reserve >> 16, ARMOR_VCOUNT=armor_verts,
                  TAIL_V_BYTES=VERTEX * (RATCHET_VERTS - RATCHET_MAIN), ENTRIES_SIZE=len(entries),
                  TEXTURE_COUNT=count + icon_count + FX_COUNT + mtex_count, ICONS_AT_HI=icons_at >> 16, ICONS_AT_LO=icons_at & 0xFFFF,
                  ICONS_SIZE_HI=len(icons) >> 16, ICONS_SIZE_LO=len(icons) & 0xFFFF,
                  FX_AT_HI=fx_at >> 16, FX_AT_LO=fx_at & 0xFFFF,
                  FXPIX_BYTES_HI=(len(fx) - fx_table) >> 16, FXPIX_BYTES_LO=(len(fx) - fx_table) & 0xFFFF)
    fields.update(pair("FX_PIX", at["FX_PIXELS"] + fx_table))
    fields.update(pair("FXM_MODELS", at["FXM"] + fxm_table))
    fields.update(pair("FXM_PIXELS", at["FXM"] + fxm_table + models_bytes))
    for name, value in dict(MTEX_AT=mtex_at, MPIX_BYTES=mpix_bytes, MODELS_BYTES=models_bytes).items():
        fields[name + "_HI"], fields[name + "_LO"] = value >> 16, value & 0xFFFF
    assert len(entries) <= 0x7FFF and b["B_ORIG"] < 0x8000 and b["B_FX"] + FX_SIZE <= 0x8000
    assert b["B_MTEX_ENTRIES"] + 0x24 * mtex_count <= 0xFFFF
    assert fields["VCOUNT_HI"] == 0 and armor_verts < 0x8000
    return blob, fields


MENU_PAGE_AT = 0x80                # in the "armor_menu" data: the page behind the button (menu.py, page.py)


@functools.lru_cache(None)
def menu_blob(vaddr):
    """The button, its record and name (menu.py), then the page (page.py) -> (bytes, {name: address})."""
    page, page_at = build_page(vaddr + MENU_PAGE_AT, vaddr + 0x68)
    button, button_at = menu_data(vaddr, page_at["PAGE"])
    assert len(button) <= MENU_PAGE_AT and button_at["NAME"] == vaddr + 0x68
    return button + bytes(MENU_PAGE_AT - len(button)) + page, {**button_at, **page_at}


def data(args):
    return [("rw2", "armor", lambda vaddr: layout(vaddr)[0]),
            ("rw", "armor_menu", lambda vaddr: menu_blob(vaddr)[0]),
            ("rw2", "armor_tune", lambda vaddr: tune_data()),
            ("rw2", "armor_boxes", lambda vaddr: boxes_data())]


def hooks(args):
    return [Hook(LOADER_FIXUP_HOOK, "armor_fixup", MODEL_FIXUP),
            *(Hook(site, "armor_pad", PAD_READ) for site in PAD_READ_SITES),
            *(Hook(site, "armor_frame", HERO_MAIN, chain=True) for site in FRAME_HOOKS),
            Hook(LINKS_HOOK, "armor_links", LINKS_HOOK_WORD),
            *(Hook(site, "armor_text", TEXT_LOOKUP) for site in TEXT_HOOKS),
            *(Hook(site, "armor_wtext", TEXT_LOOKUP) for site in TEXT_WIDGET_HOOKS),
            Hook(TEXT_WIDGET_CHAIN, "armor_wtext_chain", TEXT_LOOKUP, chain=True),
            Hook(GRID_ENTRY_HOOK, "armor_grid_entry", GRID_ENTRY_HOOK_WORD, chain=True),
            Hook(DAMAGE_HOOK, "armor_damage", DAMAGE_HOOK_WORD, jump=True),
            Hook(DEAL_HOOK, "armor_deal", DEAL_HOOK_WORD, jump=True),
            *(Hook(site, "armor_ptex", TEX_LOOKUP) for site in PTEX_SITES),
            Hook(FLAT_HOOK, "armor_flat", FLAT_HOOK_WORD),
            *(Hook(site, label, word) for site, word, label, _slot in FOOT_REQUESTS),
            Hook(HUD_HOOK, "armor_hud", HUD_HOOK_WORD, chain=True)]


def pool(args):
    offsets = layout_offsets()
    return dict(DEFAULT=default_equip(args) + bytes(2), **powers_pool(), **fx_pool(), **models_pool(),
                MODEL_OFFSETS=struct.pack(f">{len(offsets)}I", *offsets))


def layout_offsets():
    """Each power model's place in the main heap block (B_MODEL<k>), as layout() puts it."""
    _blob, fields = layout(0x1000000)
    return [fields[f"B_MODEL{k}"] for k in range(len(smdata.FX_MODELS))]


def fields(args, addr):
    out = dict(layout(addr["armor"])[1])
    for name, address in menu_blob(addr["armor_menu"])[1].items():
        out.update(pair(name, address))
    out.update(pair("TUNE", addr["armor_tune"]))
    out.update(pair("BOXES", addr["armor_boxes"]))
    return out


ARMOR = """
armor_pad:                          # replaces bl PAD_READ: the test input behind the read
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    bl {PAD_READ}
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    lwz 4, {A_TEST_HELD}(3)
    cmpwi 4, 0
    beq ap_out
    lis 5, {PAD_HA}
    addi 5, 5, {PAD_LO}
    andis. 6, 4, 1                  # 0x10000: the left stick pushed forward (PAD +0xc, y)
    beq ap_buttons
    lis 6, {POOL_HA}
    addi 6, 6, {POOL_LO}
    lfs 0, {P_ONE}(6)
    fneg 0, 0
    stfs 0, 0xc(5)
ap_buttons:
    clrlwi 4, 4, 16
    lwz 6, 0xa0(5)                  # PAD's three sets (held, pressed, released, previous)
    or 6, 6, 4
    stw 6, 0xa0(5)
    lwz 6, 0xb0(5)
    or 6, 6, 4
    stw 6, 0xb0(5)
    lwz 6, 0xc0(5)
    or 6, 6, 4
    stw 6, 0xc0(5)
    lwz 7, {A_TEST_PRESS_N}(3)
    cmpwi 7, 0
    ble ap_out
    addi 7, 7, -1
    stw 7, {A_TEST_PRESS_N}(3)
    lwz 6, 0xa4(5)
    or 6, 6, 4
    stw 6, 0xa4(5)
    lwz 6, 0xb4(5)
    or 6, 6, 4
    stw 6, 0xb4(5)
    lwz 6, 0xc4(5)
    or 6, 6, 4
    stw 6, 0xc4(5)
    lhz 6, 0x8e(5)                  # and the newest of the presses of the last frames (+0xe0; +0x8e is the
    cmplwi 6, 30                    # next one to be written, the moves' query 0x11dfe0 starts one before it)
    bge ap_out
    addi 6, 6, 29
    cmplwi 6, 30
    blt ap_slot
    addi 6, 6, -30
ap_slot:
    slwi 6, 6, 2
    add 6, 5, 6
    lwz 7, 0xe0(6)
    or 7, 7, 4
    stw 7, 0xe0(6)
ap_out:
    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
    blr

armor_fixup:                        # replaces bl MODEL_FIXUP in the level loader (r3 model, r6 class)
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    mr 31, 3
    mr 30, 6
    bl {MODEL_FIXUP}
    cmpwi 30, {MENU_FRAME_CLASS}    # the menu frames: the armor page's boxes (page.py)
    bne afx_ratchet
    mr 3, 31
    bl armor_boxes
    b afx_out
afx_ratchet:
    cmpwi 30, 0
    bne afx_out
    mr 3, 31
    bl armor_level
afx_out:
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

armor_level:                        # (r3 Ratchet's model, just fixed up)
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    std 29, 0x80(1)
    lis 31, {STATE_HA}
    addi 31, 31, {STATE_LO}
    bl al_here                      # the armor page's row descriptors (page.py): function, TOC
al_here:
    mflr 5                          # (r3 is still the model)
    addi 7, 5, armor_row_input - al_here
    lis 5, {TOC_HA}
    addi 5, 5, {TOC_LO}
    lis 6, {ROW_INPUT_DESC_HA}
    addi 6, 6, {ROW_INPUT_DESC_LO}
    stw 7, 0(6)
    stw 5, 4(6)
    li 4, 0
    stw 4, {A_MESH}(31)
    lwz 29, 0(3)                    # r29 = his mesh, if it is the one the mod knows
    lhz 4, 0x18(29)
    cmpwi 4, {RATCHET_VERTS}
    bne al_out
    lwz 4, 0(29)
    cmpwi 4, {RATCHET_GROUPS}
    bne al_out
    lwz 30, {A_BASE}(31)
    cmpwi 30, 0
    bne al_have
    mr 3, 29
    bl armor_install
    lwz 30, {A_BASE}(31)
al_have:
    addi 3, 30, {B_FX}              # the powers' block (effects.py): nothing goes on in a new level
    li 4, {FX_WORDS}
    mtctr 4
    li 4, 0
al_fx_clear:
    stw 4, 0(3)
    addi 3, 3, 4
    bdnz al_fx_clear
    lis 4, {RING_INDEX_HA}
    lwz 4, {RING_INDEX_LO}(4)
    stw 4, {B_FX} + {FX_RING_DONE}(30)
    addi 3, 30, {B_LEVEL_GROUPS}    # his groups as this level fixed them up (its texture entries)
    lwz 4, 8(29)
    li 5, 0x50
    bl {COPY}
    lis 4, {GCM_PTR_HA}
    lwz 4, {GCM_PTR_LO}(4)
    lwz 4, 0x4a8(4)                 # the buffers as offsets from the graphics I/O base
    lis 5, {B_VB_HI}
    ori 5, 5, {B_VB_LO}
    add 5, 30, 5
    subf 5, 4, 5
    stw 5, 0x10(29)
    lis 5, {B_IB_HI}
    ori 5, 5, {B_IB_LO}
    add 5, 30, 5
    subf 5, 4, 5
    stw 5, 0x14(29)
    li 5, 0
    ori 5, 5, {VCOUNT_LO}
    sth 5, 0x18(29)
    li 5, 0
    ori 5, 5, {VMAIN_LO}
    sth 5, 0x1c(29)
    addi 5, 30, {B_GROUPS}
    stw 5, 8(29)
    stw 29, {A_MESH}(31)
    li 5, 0
    stb 5, {A_VALID}(31)
    lis 6, {EQUIP_SAVE_HA}          # what is worn is kept in the save (EQUIP_SAVE)
    addi 6, 6, {EQUIP_SAVE_LO}
    lbz 5, {A_INIT}(31)             # the first time, with --armor: that put on
    cmpwi 5, 0
    bne al_saved
    li 5, 1
    stb 5, {A_INIT}(31)
    lis 4, {POOL_HA}
    addi 4, 4, {POOL_LO}
    lwz 5, {P_DEFAULT}(4)
    lhz 7, {P_DEFAULT} + 4(4)
    or. 8, 5, 7
    beq al_saved
    stw 5, 0(6)
    sth 7, 4(6)
al_saved:
    lwz 5, 0(6)
    stw 5, {A_EQUIP}(31)
    lhz 5, 4(6)
    sth 5, {A_EQUIP} + 4(31)
al_apply:
    bl armor_apply
al_out:
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    ld 29, 0x80(1)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

armor_install:                      # (r3 his mesh): memory, textures, the buffers; once per boot
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xb0(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    std 29, 0x80(1)
    std 28, 0x88(1)
    std 27, 0x90(1)
    std 26, 0x98(1)
    std 25, 0xa0(1)
    mr 28, 3                        # r28 = his mesh
    lis 31, {STATE_HA}
    addi 31, 31, {STATE_LO}
    lis 3, {MAIN_HEAP_HA}           # memory from the top of both heaps
    addi 3, 3, {MAIN_HEAP_LO}
    lwz 30, 8(3)
    addis 30, 30, -{MAIN_RESERVE_HI}
    stw 30, 8(3)
    stw 30, 0xc(3)                  # r30 = the block
    lis 3, {GRAPHICS_HEAP_HA}
    addi 3, 3, {GRAPHICS_HEAP_LO}
    lwz 27, 8(3)
    addis 27, 27, -{GFX_RESERVE_HI}
    stw 27, 8(3)
    stw 27, 0xc(3)                  # r27 = the pixels
    lis 26, {GCM_PTR_HA}
    lwz 26, {GCM_PTR_LO}(26)        # r26 = the graphics struct
    mr 3, 30                        # the texture entries, their pixels' offsets made relative to the graphics memory base
    lis 4, {ENTRIES_HA}
    addi 4, 4, {ENTRIES_LO}
    li 5, {ENTRIES_SIZE}
    bl {COPY}
    lwz 3, 0x4ac(26)
    subf 3, 3, 27
    li 4, {TEXTURE_COUNT}
    mtctr 4
    mr 4, 30
ai_entry:
    lwz 5, 0(4)
    add 5, 5, 3
    stw 5, 0(4)
    addi 4, 4, 0x24
    bdnz ai_entry
    mr 3, 27
    lis 4, {PIXELS_HA}
    addi 4, 4, {PIXELS_LO}
    lis 5, {PIXELS_SIZE_HI}
    ori 5, 5, {PIXELS_SIZE_LO}
    bl {COPY}
    lis 3, {ICONS_AT_HI}            # the icons' pixels behind them
    ori 3, 3, {ICONS_AT_LO}
    add 3, 27, 3
    lis 4, {ICONS_HA}
    addi 4, 4, {ICONS_LO}
    lis 5, {ICONS_SIZE_HI}
    ori 5, 5, {ICONS_SIZE_LO}
    bl {COPY}
    lis 3, {FX_AT_HI}               # and the effects' (sfx.py)
    ori 3, 3, {FX_AT_LO}
    add 3, 27, 3
    lis 4, {FX_PIX_HA}
    addi 4, 4, {FX_PIX_LO}
    lis 5, {FXPIX_BYTES_HI}
    ori 5, 5, {FXPIX_BYTES_LO}
    bl {COPY}
    bl armor_models_install         # the powers' models (models.py)
    lwz 29, 0x4a8(26)               # r29 = the graphics I/O base
    lwz 25, 0x10(28)
    add 25, 25, 29                  # r25 = his vertices: his first ones, the armor's, his last ones
    lis 3, {B_VB_HI}
    ori 3, 3, {B_VB_LO}
    add 3, 30, 3
    mr 4, 25
    lis 5, {MAIN_V_BYTES_HI}
    ori 5, 5, {MAIN_V_BYTES_LO}
    bl {COPY}
    lis 3, {B_VB_ARMOR_HI}
    ori 3, 3, {B_VB_ARMOR_LO}
    add 3, 30, 3
    lis 4, {VERTS_HA}
    addi 4, 4, {VERTS_LO}
    lis 5, {ARMOR_V_BYTES_HI}
    ori 5, 5, {ARMOR_V_BYTES_LO}
    bl {COPY}
    lis 3, {B_VB_TAIL_HI}
    ori 3, 3, {B_VB_TAIL_LO}
    add 3, 30, 3
    lis 4, {MAIN_V_BYTES_HI}
    ori 4, 4, {MAIN_V_BYTES_LO}
    add 4, 25, 4
    li 5, {TAIL_V_BYTES}
    bl {COPY}
    lwz 25, 0x14(28)
    add 25, 25, 29                  # r25 = his indices: a copy kept, those of his last vertices moved behind the armor's
    addi 3, 30, {B_ORIG}
    mr 4, 25
    lis 5, {R_INDEX_BYTES_HI}
    ori 5, 5, {R_INDEX_BYTES_LO}
    bl {COPY}
    addi 4, 30, {B_ORIG}
    li 5, {RATCHET_INDICES}
    mtctr 5
ai_remap:
    lhz 6, 0(4)
    cmplwi 6, {RATCHET_MAIN}
    blt ai_keep
    addi 6, 6, {ARMOR_VCOUNT}
    sth 6, 0(4)
ai_keep:
    addi 4, 4, 2
    bdnz ai_remap
    lis 3, {B_IB_HI}                # the index buffer: his (armor_apply leaves out what is covered), the armor's
    ori 3, 3, {B_IB_LO}
    add 3, 30, 3
    addi 4, 30, {B_ORIG}
    lis 5, {R_INDEX_BYTES_HI}
    ori 5, 5, {R_INDEX_BYTES_LO}
    bl {COPY}
    lis 3, {B_IB_ARMOR_HI}
    ori 3, 3, {B_IB_ARMOR_LO}
    add 3, 30, 3
    lis 4, {ARMOR_IDX_HA}
    addi 4, 4, {ARMOR_IDX_LO}
    lis 5, {ARMOR_I_BYTES_HI}
    ori 5, 5, {ARMOR_I_BYTES_LO}
    bl {COPY}
    stw 30, {A_BASE}(31)
    stw 27, {A_GFX}(31)
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    ld 29, 0x80(1)
    ld 28, 0x88(1)
    ld 27, 0x90(1)
    ld 26, 0x98(1)
    ld 25, 0xa0(1)
    addi 1, 1, 0xb0
    ld 0, 0x10(1)
    mtlr 0
    blr

armor_frame:                        # every frame: the gear under the armor hidden; what is worn built when it changed
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    bl armor_gear
    bl armor_powers                 # the sets' powers (powers.py)
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    lwz 4, {A_MESH}(3)
    cmpwi 4, 0
    beq afr_done
    lis 5, {CLASS_SLOT_MAP_HA}      # still Ratchet's mesh? (model slot of class 0)
    lbz 5, {CLASS_SLOT_MAP_LO}(5)
    slwi 5, 5, 2
    lis 6, {MODEL_TABLE_HA}
    addi 6, 6, {MODEL_TABLE_LO}
    lwzx 6, 6, 5
    cmpwi 6, 0
    beq afr_done
    lwz 6, 0(6)
    cmplw 6, 4
    bne afr_done
    lbz 4, {A_VALID}(3)
    cmpwi 4, 0
    beq afr_apply
    lwz 5, {A_EQUIP}(3)
    lwz 6, {A_APPLIED}(3)
    cmpw 5, 6
    bne afr_apply
    lhz 5, {A_EQUIP} + 4(3)
    lhz 6, {A_APPLIED} + 4(3)
    cmpw 5, 6
    beq afr_done
afr_apply:
    bl armor_apply
afr_done:
    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
armor_frame_next:
    {CHAIN}
"""


def apply_code():
    """armor_apply: his triangles under what is worn emptied, and the group table. Unrolled per slot."""
    slots = len(SLOTS)
    lines = ["""
armor_apply:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x100(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    std 29, 0x80(1)
    std 28, 0x88(1)
    std 27, 0x90(1)
    std 26, 0x98(1)
    std 25, 0xa0(1)
    std 24, 0xa8(1)
    std 23, 0xb0(1)
    std 22, 0xb8(1)
    std 21, 0xc0(1)
    std 20, 0xc8(1)
    std 19, 0xd0(1)
    std 18, 0xd8(1)
    std 17, 0xe0(1)
    std 16, 0xe8(1)
    std 15, 0xf0(1)
    std 14, 0xf8(1)
    lis 31, {STATE_HA}
    addi 31, 31, {STATE_LO}
    lwz 30, {A_BASE}(31)
    lwz 29, {A_MESH}(31)
    cmpwi 30, 0
    beq aa_out
    cmpwi 29, 0
    beq aa_out
    lis 28, {COVER_HA}
    addi 28, 28, {COVER_LO}"""]
    for s in range(slots):                       # r14 + s = the cover row of the set in slot s, or 0
        lines.append(f"""
    lbz 3, {{A_EQUIP}} + {s}(31)
    li {14 + s}, 0
    cmpwi 3, 0
    beq aa_row{s}
    cmplwi 3, {len(SETS)}
    bgt aa_row{s}
    addi 3, 3, -1
    mulli 3, 3, {{RATCHET_TRIS}}
    add {14 + s}, 28, 3
aa_row{s}:""")
    lines.append("""
    lis 27, {B_IB_HI}
    ori 27, 27, {B_IB_LO}
    add 27, 30, 27                  # r27 = his part of the index buffer
    addi 26, 30, {B_ORIG}           # r26 = his own indices
    li 25, 0                        # r25 = triangle
aa_tri:
    li 3, 0""")
    for s in range(slots):
        lines.append(f"""
    cmpwi {14 + s}, 0
    beq aa_tri{s}
    lbzx 4, {14 + s}, 25
    andi. 4, 4, {1 << s}
    or 3, 3, 4
aa_tri{s}:""")
    lines.append("""
    lhz 5, 0(26)
    lhz 6, 2(26)
    lhz 7, 4(26)
    cmpwi 3, 0
    beq aa_keep
    mr 6, 5
    mr 7, 5
aa_keep:
    sth 5, 0(27)
    sth 6, 2(27)
    sth 7, 4(27)
    addi 26, 26, 6
    addi 27, 27, 6
    addi 25, 25, 1
    cmpwi 25, {RATCHET_TRIS}
    blt aa_tri
    addi 24, 30, {B_GROUPS}         # the groups: his first four, one per piece worn, his last
    addi 23, 30, {B_LEVEL_GROUPS}
    mr 3, 24
    mr 4, 23
    li 5, 0x40
    bl {COPY}
    addi 21, 24, 0x40               # r21 = next group
    li 22, 4                        # r22 = groups
    lis 20, {PIECES_HA}
    addi 20, 20, {PIECES_LO}        # r20 = the pieces' (first index, count)""")
    for s in range(slots):
        lines.append(f"""
    lbz 3, {{A_EQUIP}} + {s}(31)
    cmpwi 3, 0
    beq aa_group{s}
    cmplwi 3, {len(SETS)}
    bgt aa_group{s}
    addi 3, 3, -1
    mulli 4, 3, {8 * slots}
    addi 4, 4, {8 * s}
    add 4, 20, 4
    lwz 5, 0(4)
    addi 5, 5, {{RATCHET_INDICES}}
    lwz 6, 4(4)
    mulli 7, 3, {0x24 * TEXTURES_PER_SET}
    addi 7, 7, {0x24 * TEXTURE_OF_SLOT[s]}
    add 7, 30, 7
    stw 7, 0(21)
    stw 5, 4(21)
    stw 6, 8(21)
    lwz 8, 0xc(23)
    stw 8, 0xc(21)
    addi 21, 21, 0x10
    addi 22, 22, 1
aa_group{s}:""")
    lines.append("""
    lwz 5, 0x40(23)
    stw 5, 0(21)
    lwz 5, 0x44(23)
    stw 5, 4(21)
    lwz 5, 0x48(23)
    stw 5, 8(21)
    lwz 5, 0x4c(23)
    stw 5, 0xc(21)
    addi 22, 22, 1
    stw 22, 0(29)
    lwz 5, {A_EQUIP}(31)
    stw 5, {A_APPLIED}(31)
    lhz 6, {A_EQUIP} + 4(31)
    sth 6, {A_APPLIED} + 4(31)
    lis 7, {EQUIP_SAVE_HA}          # and into the save
    addi 7, 7, {EQUIP_SAVE_LO}
    stw 5, 0(7)
    sth 6, 4(7)
    bl armor_stats                  # the protection and the set (powers.py)
    li 5, 1
    stb 5, {A_VALID}(31)
aa_out:
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    ld 29, 0x80(1)
    ld 28, 0x88(1)
    ld 27, 0x90(1)
    ld 26, 0x98(1)
    ld 25, 0xa0(1)
    ld 24, 0xa8(1)
    ld 23, 0xb0(1)
    ld 22, 0xb8(1)
    ld 21, 0xc0(1)
    ld 20, 0xc8(1)
    ld 19, 0xd0(1)
    ld 18, 0xd8(1)
    ld 17, 0xe0(1)
    ld 16, 0xe8(1)
    ld 15, 0xf0(1)
    ld 14, 0xf8(1)
    addi 1, 1, 0x100
    ld 0, 0x10(1)
    mtlr 0
    blr
""")
    return "".join(lines)


def gear_code():
    """armor_gear (r3 = STATE; leaf, r3-r12): the mobys hidden last frame shown again if they are
    still gear, then every gear moby under worn armor hidden and listed."""
    words = [SLOT_STRIDE * (k // 4) + 4 * (k % 4) for k in range(16)]
    out = ["""
armor_gear:
    lis 4, {HERO_HA}
    addi 4, 4, {HERO_LO}
    addi 4, 4, {SLOT_MOBYS}         # r4 = the first slot's mobys
    lwz 5, {A_HIDDEN_N}(3)
    li 6, 0
ag_shown:
    cmpw 6, 5
    bge ag_wanted
    slwi 7, 6, 2
    addi 7, 7, {A_HIDDEN}
    lwzx 8, 3, 7                    # still one of the slots' mobys?"""]
    for k, w in enumerate(words):
        out.append(f"""
    lwz 9, {w}(4)
    cmplw 9, 8
    beq ag_show""")
    out.append("""
    b ag_shown_next
ag_show:
    lhz 9, 0x34(8)
    rlwinm 9, 9, 0, 0, 30
    sth 9, 0x34(8)
    lwz 10, {A_BASE}(3)             # its draw distance back
    cmpwi 10, 0
    beq ag_shown_next
    addi 10, 10, {B_GEAR}
    slwi 9, 6, 1
    lhzx 9, 10, 9
    sth 9, {DRAW_DISTANCE}(8)
ag_shown_next:
    addi 6, 6, 1
    b ag_shown
ag_wanted:
    li 5, 0                         # r5 = listed
    lbz 11, {A_EQUIP}(3)            # r11 = a helmet is worn, r12 = boots are
    lbz 12, {A_EQUIP} + 4(3)
    lbz 9, {A_EQUIP} + 5(3)
    or 12, 12, 9""")
    for k, w in enumerate(words):
        out.append(f"""
    lwz 8, {w}(4)
    cmpwi 8, 0
    beq ag_n{k}
    lhz 9, 0xa6(8)
    cmpwi 9, {HEAD_CLASSES[0]}
    beq ag_head{k}
    cmpwi 9, {HEAD_CLASSES[1]}
    beq ag_head{k}
    cmpwi 9, {FOOT_CLASSES[0]}
    beq ag_foot{k}
    cmpwi 9, {FOOT_CLASSES[1]}
    bne ag_n{k}
ag_foot{k}:
    cmpwi 12, 0
    beq ag_n{k}
    b ag_hide{k}
ag_head{k}:
    cmpwi 11, 0
    beq ag_n{k}
ag_hide{k}:
    lhz 9, 0x34(8)
    ori 9, 9, {{HIDE_BIT}}
    sth 9, 0x34(8)
    cmpwi 5, {{HIDDEN_MAX}}
    bge ag_n{k}
    slwi 7, 5, 2
    addi 7, 7, {{A_HIDDEN}}
    stwx 8, 3, 7
    lwz 10, {{A_BASE}}(3)           # its draw distance kept, then 0: not drawn
    cmpwi 10, 0
    beq ag_dd{k}
    addi 10, 10, {{B_GEAR}}
    slwi 7, 5, 1
    lhz 9, {{DRAW_DISTANCE}}(8)
    sthx 9, 10, 7
    li 9, 0
    sth 9, {{DRAW_DISTANCE}}(8)
ag_dd{k}:
    addi 5, 5, 1
ag_n{k}:""")
    out.append("""
    stw 5, {A_HIDDEN_N}(3)
    blr
""")
    return "".join(out)


def parts(args):
    return [ARMOR, apply_code(), gear_code(), MENU_CODE, page_text_code(), page_code(), stats_code(), fx_code(), zones_code(), sfx_code(),
            boxes_code(), feet_code(), models_code(), models_powers_code(), install_models_code(model_groups())]


def model_groups():
    """Each power model's groups' textures (smdata.FX_MODEL_TEXTURES indices)."""
    out = []
    for _name, parts in smdata.FX_MODELS:
        out.append([smdata.FX_MODEL_TEXTURES.index(t) for _m, textures in parts for t in textures])
    return out
