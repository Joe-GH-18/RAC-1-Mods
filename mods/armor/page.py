"""The armor page of the pause menu (opened by the Armor button, menu.py).

It is the Gadgets page (0x729de0) with other contents in its boxes: the same 14 frame animations
(so the boxes fly in from the main list the same way) and its preview of Ratchet (0x72a384, which
draws its own list of mobys: Ratchet first, so he is shown in what he wears), the data widget
0x7298f0 and the Equip / Exit hints (0x72a6ac). Without the item preview's logic (0x72c624) and
the item name box. Instead, four rows of the mod's own, one per armor slot as in Size Matters:
  Helmet in the Hand Items box, Body in Back Packs, Gloves in Head Items, Boots in Foot Items,
with labels of their own, a title and a name box (text widgets of the game's kind with text ids of
the mod's own, answered at the text widget's lookups, TEXT_WIDGET_HOOKS).

A row is a grid of the game's kind (draw 0x144ec0, one row of one entry) with an input of the
mod's own (armor_row_input, through a descriptor filled at each level load):
  * up / down: the next row (the page's +0x80, as the game's grids do; sound 1)
  * left / right: the slot's set, none and the seven in turn (sound 0); Ratchet's mesh is built
    again at once (armor_apply), so the preview shows it
  * cross: the row's set in every slot (sound 2)
  * triangle: back to the main list; start, select and the sticks' buttons close the menu
    (as the grids: 0xd00, unless the menu's +0x120 says otherwise)
Gloves and boots are both hands and feet. The grid's drawing of its entry is the mod's
(armor_grid_entry, in the chain at GRID_ENTRY_HOOK): the icon of the set worn there
(smdata.armor_icons) where and as large as the game draws a grid's icon, by ICON_DRAW through a
borrowed sprite: for one call sprite 0's texture index leads to a copy of the icon's entry placed
a whole number of entries from the level's texture table, as the Charge Boots' icon is drawn. (An
own draw routine calling ICON_DRAW with the box's measures drew tiny or nothing: the grids work
out sizes from the frame's.) The grid draws its cursor frame itself. The name box says what the
focused row has on.
"""
import struct

from ..game import *  # noqa: F401,F403
from .menu import MENU

GADGETS_PAGE = 0x729DE0
PAGE_SIZE = 0x88
GADGETS_ANIMS = (0x1A, 0x1B, 0x22, 0x23, 0x1E, 0x1F, 0x14, 0x24, 0x21, 0x25, 0x26, 0x27, 0x28, 0x29)   # the Gadgets page's boxes
GADGETS_KIND = 4                   # page +0x3c as the Gadgets page's
# The armor page's own boxes (2026-11-04, the user: the Helmet row was the tall Hand Items box): the
# menu frames' model (class MENU_FRAME_CLASS, 216 animations of 7 frames in every level, the 8 table
# places behind them zero) gets 8 more, BOX_ANIM_FIRST.., made at each level load (armor_boxes) from
# the Gadgets page's boxes they replace, moved and resized on every frame by the share of the way
# the frame is through (so they fly in as the Gadgets page's do): four rows of one height spread over
# Hand Items' top to Foot Items' bottom, and their labels beside them. Pose units: a frame's
# translations at +0x10 + u16 +0xc, u16 +0xe of them, each {x, h, v, joint << 8}: the root's h, v is
# the box's middle, the four corners' +-h, +-v its half width and height (mods/chargeboots/menu.py).
BOX_ANIM_FIRST = 216
KEEP = 0x7FFF
ROW_HALF_H, ROW_GAP = 1571, 763
ROW_TOP = 4081 + 2245              # Hand Items' top
ROW_V = tuple(ROW_TOP - ROW_HALF_H - i * (2 * ROW_HALF_H + ROW_GAP) for i in range(4))
BOXES = tuple((src, 4306, v, 3425, ROW_HALF_H) for src, v in zip((0x22, 0x23, 0x25, 0x26), ROW_V)) + \
        tuple((src, KEEP, v, KEEP, KEEP) for src, v in zip((0x29, 0x28, 0x27, 0x24), ROW_V))
BOX_FRAMES, BOX_FRAME_SIZE, BOX_RECORD = 7, 0x70, 0x40
BOX_SIZE = BOX_RECORD + BOX_FRAMES * BOX_FRAME_SIZE
ARMOR_ANIMS = list(GADGETS_ANIMS)
for _i, _slot in enumerate((2, 3, 9, 10, 13, 12, 11, 7)):
    ARMOR_ANIMS[_slot] = BOX_ANIM_FIRST + _i
ARMOR_ANIMS = tuple(ARMOR_ANIMS)
ROOT_PAGE = 0x729A80
TEXT_WIDGET_SIZE = 0x58
TEXT_WIDGET_DESCS = (0x7075A8, 0x7075E8, 0x7075E0)
TITLE_FLAGS, LABEL_FLAGS = 0xF, 0x12015   # as the Gadgets page's title (0x729e68) and labels (0x729f18..)
PREVIEW_WIDGET, DATA_WIDGET, HINTS_WIDGET = 0x72A384, 0x7298F0, 0x72A6AC
GADGETS_ROW_SLOTS = (2, 3, 9, 10)  # the grids' places in the Gadgets page's list: Hand, Back Packs, Head, Foot
GADGETS_LABEL_SLOTS = (13, 12, 11, 7)
ROW_NAMES = (b"Helmet", b"Body", b"Gloves", b"Boots")
ROW_SLOTS = ((0, 1), (1, 1), (2, 2), (4, 2))   # the slots of A_EQUIP a row sets: first, count
SET_NAMES = (b"Wildfire", b"Crystallix", b"Electroshock", b"Sludge Mk. 9", b"Mega-Bomb", b"Hyperborean", b"Chameleon")   # Size Matters' names
TEXT_FIRST = 0x7F01                # Armor (menu.ARMOR_TEXT), the four rows, the name box
NAME_TEXT = TEXT_FIRST + 5
TEXT_COUNT_OURS = 6
NONE_NAME = b"None"
NAME_FORMAT = b"%s %s"
ROW_SIZE = 0x68                    # a grid's size (0x72a078 .. 0x72a0e0)
ROW_INDEX = 0x60                   # in a row widget: its row (behind the grid's own fields)
GRID_INPUT = 0x142784
GRID_DRAW_DESC = 0x7076B0          # the grids' draw (0x144ec0)
GRID_MARGIN = 0.1                  # +0x34 / +0x38 as the game's grids
ENTRY_SIZE = 10                    # {icon, version, kind, item, -}
ROW_COLUMNS = 3                    # a row: the set before (dim), the one worn (the cursor stays on it), the next (dim)
GHOST_ALPHA = 0x38                 # the dim ones' alpha (ICON_DRAW's 0x80 is full)
WORN_GROW, GHOST_GROW = 2, 0       # how much larger than the grid's icon, in tenths of its side each way
ENTRY_ICON, ENTRY_ITEM = 0xEA7D, 8 # an icon and an item the grid accepts (the drawing is ours, GRID_ENTRY_HOOK)
GRID_ENTRY_HOOK = 0x1452BC         # lhz r3, 4(r30): top of the grid's drawing of one entry (r30), chained
GRID_ENTRY_HOOK_WORD = 0xA07E0004
GRID_ENTRY_NEXT = 0x1453F0         # behind it
TEXT_WIDGET_HOOKS = (0x140A74, 0x140AB0, 0x140B9C, 0x140C24)   # bl TEXT_LOOKUP in the text widget (0x1402c8); 0x140b10 is chained
TEXT_WIDGET_CHAIN = 0x140B10
PAD_MENU_PRESSED = 0xC4
CLOSE_BUTTONS = 0xD00
MENU_CLOSE_LOCK = 0x120
SND_MOVE, SND_CURSOR, SND_EQUIP = 1, 0, 2
SET_COUNT = len(SET_NAMES)
ICON_MAX = 40                      # the icon's side at most (screen units of the menu boxes)
ICON_SPRITE_BORROWED = 0
LEVEL = 0xA15F4C                   # +0x1c the level's texture table
HUD = 0xA1BFC0                     # +0x20 sprite -> texture index words
RS_BLEND, RS_SET, RS_TEST, RS_TEXTURE = 0x502EA8, 0x174F80, 0x502F98, 0x6D704   # render state calls of the menus' 2D drawing


def page_data(vaddr, menu_names):
    """The page, its widgets and strings at vaddr. menu_names: the Armor name's address (menu.py).
    -> (bytes, {name: address})"""
    at = {}
    pos = 0

    def place(name, size):
        nonlocal pos
        at[name] = vaddr + pos
        pos += size + (-size % 8)

    place("PAGE", PAGE_SIZE)
    place("TITLE_W", TEXT_WIDGET_SIZE)
    for i in range(4):
        place(f"LABEL_W{i}", TEXT_WIDGET_SIZE)
    place("NAME_W", TEXT_WIDGET_SIZE)
    for i in range(4):
        place(f"ROW_W{i}", ROW_SIZE)
    place("ROW_INPUT_DESC", 8)
    place("ROW_ENTRIES", ENTRY_SIZE * ROW_COLUMNS * 4)
    place("TEXTS", 4 * TEXT_COUNT_OURS)
    place("SET_TABLE", 4 * len(SET_NAMES))
    place("ROW_TABLE", 4 * len(ROW_NAMES))
    strings = {}
    for i, s in enumerate(ROW_NAMES):
        place(f"ROW_NAME{i}", len(s) + 1)
        strings[f"ROW_NAME{i}"] = s
    for i, s in enumerate(SET_NAMES):
        place(f"SET_NAME{i}", len(s) + 1)
        strings[f"SET_NAME{i}"] = s
    place("NONE_STR", len(NONE_NAME) + 1)
    strings["NONE_STR"] = NONE_NAME
    place("FORMAT", len(NAME_FORMAT) + 1)
    strings["FORMAT"] = NAME_FORMAT
    place("NAME_BUF", 0x40)
    blob = bytearray(pos)

    def put(name, data):
        o = at[name] - vaddr
        blob[o:o + len(data)] = data

    return blob, at, strings, put


def _text_widget(flags, text):
    """A text widget of the game's kind (0x13fa8c, 0x1402c8, 0x140154): its three descriptors, flags, text id."""
    w = bytearray(TEXT_WIDGET_SIZE)
    struct.pack_into(">III", w, 0, *TEXT_WIDGET_DESCS)
    struct.pack_into(">II", w, 0x30, flags, text)
    return bytes(w)


def build_page(vaddr, menu_names):
    """page_data filled in, every structure made from its fields (nothing copied from the game)."""
    blob, at, strings, put = page_data(vaddr, menu_names)
    rows = [at[f"ROW_W{i}"] for i in range(4)]
    labels = [at[f"LABEL_W{i}"] for i in range(4)]
    widgets = [at["TITLE_W"], PREVIEW_WIDGET, 0, 0, at["NAME_W"], 0, DATA_WIDGET, 0, HINTS_WIDGET, 0, 0, 0, 0, 0]
    for row, place in enumerate(GADGETS_ROW_SLOTS):
        widgets[place] = rows[row]
    for row, place in enumerate(GADGETS_LABEL_SLOTS):
        widgets[place] = labels[row]
    page = bytearray(PAGE_SIZE)
    struct.pack_into(">14I", page, 0, *ARMOR_ANIMS)
    struct.pack_into(">III", page, 0x38, ROOT_PAGE, GADGETS_KIND, rows[0])   # parent, kind, the focus when it opens
    struct.pack_into(">14I", page, 0x44, *widgets)
    put("PAGE", page)
    put("TITLE_W", _text_widget(TITLE_FLAGS, TEXT_FIRST))
    for i in range(4):
        put(f"LABEL_W{i}", _text_widget(LABEL_FLAGS, TEXT_FIRST + 1 + i))
    put("NAME_W", _text_widget(TITLE_FLAGS, NAME_TEXT))
    entries = bytearray()
    for i in range(4):
        w = bytearray(ROW_SIZE)                   # a grid of the game's kind, one row of one
        struct.pack_into(">II", w, 0, at["ROW_INPUT_DESC"], GRID_DRAW_DESC)
        struct.pack_into(">ff", w, 0x34, GRID_MARGIN, GRID_MARGIN)
        struct.pack_into(">IIII", w, 0x3C, 1, 1, ROW_COLUMNS, at["ROW_ENTRIES"] + ENTRY_SIZE * ROW_COLUMNS * i)
        struct.pack_into(">II", w, 0x4C, rows[(i - 1) % 4], rows[(i + 1) % 4])
        struct.pack_into(">I", w, ROW_INDEX, i)
        put(f"ROW_W{i}", w)
        entries += struct.pack(">HHHHH", ENTRY_ICON, 0, 0, ENTRY_ITEM, 0) * ROW_COLUMNS
    put("ROW_ENTRIES", bytes(entries))
    texts = [menu_names] + [at[f"ROW_NAME{i}"] for i in range(4)] + [at["NAME_BUF"]]
    put("TEXTS", struct.pack(f">{len(texts)}I", *texts))
    put("SET_TABLE", struct.pack(f">{len(SET_NAMES)}I", *[at[f"SET_NAME{i}"] for i in range(len(SET_NAMES))]))
    put("ROW_TABLE", struct.pack(f">{len(ROW_NAMES)}I", *[at[f"ROW_NAME{i}"] for i in range(len(ROW_NAMES))]))
    for name, txt in strings.items():
        put(name, txt + b"\0")
    return bytes(blob), at


def page_text_code():
    """Our text ids (TEXT_FIRST..) at the text widget's lookups and the buttons'."""
    return """
armor_text_ours:                    # (r3 text id) -> cr0 eq and r3 the string when it is ours; uses r11, r12
    addi 11, 3, -{TEXT_FIRST}
    cmplwi 11, {TEXT_COUNT_OURS}
    bge ato_no
    slwi 11, 11, 2
    lis 12, {TEXTS_HA}
    addi 12, 12, {TEXTS_LO}
    lwzx 3, 12, 11
    cmpw 3, 3
    blr
ato_no:
    li 12, 1                        # ne
    cmpwi 12, 0
    blr

armor_wtext:                        # replaces bl TEXT_LOOKUP in the text widget (not chained)
    mflr 0
    bl armor_text_ours
    mtlr 0
    beqlr
    b {TEXT_LOOKUP}

armor_wtext_chain:                  # the same at the text widget's chained lookup 0x140b10
    mflr 0
    bl armor_text_ours
    mtlr 0
    beqlr
armor_wtext_chain_next:
    {CHAIN}
"""


def page_code():
    return """
armor_row_slots:                    # (r3 row) -> r3 its first slot, r4 how many (ROW_SLOTS); leaf, r3/r4
    li 4, 1
    cmpwi 3, 2
    bltlr                           # helmet 0, body 1: one slot each
    li 4, 2
    slwi 3, 3, 1                    # gloves 2-3, boots 4-5
    addi 3, 3, -2
    blr

armor_row_input:                    # (r3 the row widget) -> r3: 0, 1 the menu closes
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    std 29, 0x80(1)
    std 28, 0x88(1)
    std 27, 0x90(1)
    mr 31, 3
    li 4, 1                         # the grid's cursor stays on the set worn (the middle column)
    stw 4, 0x3c(31)
    lis 30, {MENU_HA}
    addi 30, 30, {MENU_LO}
    lwz 29, 4(30)                   # r29 = the page
    li 3, 0
    lwz 5, 0x40(29)
    cmplw 5, 31
    bne ari_out
    lis 4, {PAD_HA}
    addi 4, 4, {PAD_LO}
    lwz 28, {PAD_MENU_PRESSED}(4)   # r28 = pressed
    andi. 7, 28, {CLOSE_BUTTONS}
    beq ari_back
    lwz 7, {MENU_CLOSE_LOCK}(30)
    cmpwi 7, 0
    bne ari_back
    li 3, 1
    b ari_out
ari_back:
    andi. 7, 28, 0x10
    beq ari_up
    lwz 7, 0x38(29)
    cmpwi 7, 0
    beq ari_up
    stw 7, 8(30)
    b ari_zero
ari_up:
    andi. 7, 28, 0x1000
    beq ari_down
    lwz 7, 0x4c(31)
    b ari_move
ari_down:
    andi. 7, 28, 0x4000
    beq ari_left
    lwz 7, 0x50(31)
ari_move:
    stw 7, 0x80(29)
    li 3, {SND_MOVE}
    bl ari_sound
    b ari_zero
ari_left:
    li 27, -1
    andi. 7, 28, 0x8000
    bne ari_change
    li 27, 1
    andi. 7, 28, 0x2000
    beq ari_cross
ari_change:                         # the row's set: none, then the seven, in turn
    lwz 3, {ROW_INDEX}(31)
    bl armor_row_slots
    lis 5, {STATE_HA}
    addi 5, 5, {STATE_LO}
    addi 5, 5, {A_EQUIP}
    add 5, 5, 3                     # r5 = its first slot's byte, r4 = slots
    lbz 6, 0(5)
    add 6, 6, 27
    cmpwi 6, 0
    bge ari_low
    li 6, {SET_COUNT}
ari_low:
    cmpwi 6, {SET_COUNT}
    ble ari_high
    li 6, 0
ari_high:
    mtctr 4
ari_put:
    stb 6, 0(5)
    addi 5, 5, 1
    bdnz ari_put
    li 3, {SND_CURSOR}
    bl ari_sound
    bl armor_apply
    b ari_zero
ari_cross:                          # the row's set everywhere
    andi. 7, 28, 0x40
    beq ari_zero
    lwz 3, {ROW_INDEX}(31)
    bl armor_row_slots
    lis 5, {STATE_HA}
    addi 5, 5, {STATE_LO}
    addi 5, 5, {A_EQUIP}
    lbzx 6, 5, 3
    cmpwi 6, 0
    beq ari_zero
    li 4, 6
    mtctr 4
ari_all:
    stb 6, 0(5)
    addi 5, 5, 1
    bdnz ari_all
    li 3, {SND_EQUIP}
    bl ari_sound
    bl armor_apply
ari_zero:
    li 3, 0
ari_out:
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    ld 29, 0x80(1)
    ld 28, 0x88(1)
    ld 27, 0x90(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr
ari_sound:                          # (r3 the menu sound) on the row's frame, as the grids play theirs
    lwz 5, 0x14(31)
    cmpwi 5, 0
    beqlr
    li 4, 0x11
    b {PLAY_MODEL_SOUND}

armor_grid_entry:                   # replaces lhz r3, 4(r30) for the grids' entries (chained); ours: the icon
    lis 12, {ROW_ENTRIES_HA}
    addi 12, 12, {ROW_ENTRIES_LO}
    subf 12, 12, 30
    cmplwi 12, {ENTRY_SIZE} * {ROW_COLUMNS} * 4
    blt age_ours
armor_grid_entry_next:
    {CHAIN}
age_ours:
    stdu 1, -0xb0(1)
    mflr 0
    std 0, 0xc0(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    std 29, 0x80(1)
    std 28, 0x88(1)
    std 27, 0x90(1)
    std 26, 0x98(1)
    li 3, {ENTRY_SIZE}
    divwu 31, 12, 3                 # the entry
    li 3, {ROW_COLUMNS}
    divwu 29, 31, 3
    mullw 3, 29, 3
    subf 28, 3, 31                  # r28 = the column: 0 the set before, 1 the one worn, 2 the next
    mr 31, 29                       # r31 = the row
    mr 3, 31
    bl armor_row_slots
    lis 5, {STATE_HA}
    addi 5, 5, {STATE_LO}
    lwz 26, {A_BASE}(5)             # r26 = the mod's memory (0: not installed)
    addi 5, 5, {A_EQUIP}
    lbzx 30, 5, 3                   # r30 = the set worn in the row
    cmplwi 30, {SET_COUNT}
    ble age_set
    li 30, 0
age_set:
    add 30, 30, 28                  # the set of the column (none and the seven in a ring)
    addi 30, 30, -1
    cmpwi 30, 0
    bge age_low
    li 30, {SET_COUNT}
age_low:
    cmpwi 30, {SET_COUNT}
    ble age_high
    li 30, 0
age_high:
    cmpwi 28, 1                     # the name box: what the focused row has on
    bne age_icon
    bl armor_row_focused
    bne age_icon
    lis 3, {NAME_BUF_HA}
    addi 3, 3, {NAME_BUF_LO}
    cmpwi 30, 0
    bne age_named
    lis 4, {NONE_STR_HA}
    addi 4, 4, {NONE_STR_LO}
    lwz 5, 0(4)
    stw 5, 0(3)
    lbz 5, 4(4)
    stb 5, 4(3)
    b age_icon
age_named:
    lis 4, {FORMAT_HA}
    addi 4, 4, {FORMAT_LO}
    lis 5, {SET_TABLE_HA}
    addi 5, 5, {SET_TABLE_LO}
    slwi 6, 30, 2
    add 5, 5, 6
    lwz 5, -4(5)
    lis 6, {ROW_TABLE_HA}
    addi 6, 6, {ROW_TABLE_LO}
    slwi 7, 31, 2
    lwzx 6, 6, 7
    bl {SPRINTF}
age_icon:
    cmpwi 30, 0
    beq age_out
    cmpwi 26, 0
    beq age_out
    addi 3, 30, -1                  # its icon's texture entry
    slwi 3, 3, 2
    add 3, 3, 31
    mulli 3, 3, 0x24
    addi 3, 3, {B_ICON_ENTRIES}
    add 3, 26, 3                    # r3 = the entry
    lis 4, {LEVEL_HA}
    addi 4, 4, {LEVEL_LO}
    lwz 4, 0x1c(4)                  # r4 = the level's texture table
    addi 5, 26, {B_SCRATCH}
    subf 5, 4, 5
    addi 5, 5, 0x23
    li 6, 0x24
    divwu 27, 5, 6                  # r27 = index of a place in the scratch area
    mulli 5, 27, 0x24
    add 5, 4, 5                     # r5 = that place: the entry copied there
    li 6, 9
    mtctr 6
age_copy:
    lwz 7, 0(3)
    stw 7, 0(5)
    addi 3, 3, 4
    addi 5, 5, 4
    bdnz age_copy
    lis 28, {HUD_HA}
    addi 28, 28, {HUD_LO}
    lwz 28, 0x20(28)                # r28 = the sprites' texture index words: sprite 0 borrowed for the call
    lwz 6, {ICON_SPRITE_BORROWED} * 4(28)
    stw 6, 0xa0(1)
    stw 27, {ICON_SPRITE_BORROWED} * 4(28)
    li 3, {ICON_SPRITE_BORROWED}
    mr 4, 22                        # position and size as the game passes them at 0x1453d8
    mr 5, 21
    lwz 6, 0x9c(1)                  # the game's r26 (saved at 0x98 as a doubleword): the width
    mr 7, 25
    li 8, 0x80
    li 9, {WORN_GROW}               # the one worn: larger (tenths of a side, each way)
    cmpwi 28, 1
    beq age_size
    li 8, {GHOST_ALPHA}             # the sets before and after: dim
    li 9, {GHOST_GROW}
age_size:
    mullw 9, 6, 9
    li 10, 10
    divw 9, 9, 10
    subf 4, 9, 4
    subf 5, 9, 5
    slwi 9, 9, 1
    add 6, 6, 9
    add 7, 7, 9
age_draw:
    bl {ICON_DRAW}
    lwz 6, 0xa0(1)
    stw 6, {ICON_SPRITE_BORROWED} * 4(28)
age_out:
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    ld 29, 0x80(1)
    ld 28, 0x88(1)
    ld 27, 0x90(1)
    ld 26, 0x98(1)
    ld 0, 0xc0(1)
    mtlr 0
    addi 1, 1, 0xb0
    b {GRID_ENTRY_NEXT}

armor_row_focused:                  # (r31 the row) -> cr0 eq when that row's grid has the focus; uses r4, r5
    lis 4, {MENU_HA}
    addi 4, 4, {MENU_LO}
    lwz 4, 4(4)
    lwz 4, 0x40(4)
    lwz 5, {ROW_INDEX}(4)
    cmpw 5, 31
    bne arf_out
    lis 5, {ROW_ENTRIES_HA}          # and it is one of ours
    addi 5, 5, {ROW_ENTRIES_LO}
    lwz 4, 0x48(4)
    subf 4, 5, 4
    cmplwi 4, {ENTRY_SIZE} * {ROW_COLUMNS} * 4
    blt arf_yes
    li 5, 1                         # ne
    cmpwi 5, 0
    blr
arf_yes:
    cmpw 4, 4
arf_out:
    blr
"""


def boxes_data():
    """BOXES as {u16 source animation, s16 h, v, half width, half height (KEEP: as the source's)},
    12 bytes each, then room for the animations (BOX_SIZE each: the record, then 7 frames)."""
    out = bytearray()
    for row in BOXES:
        out += struct.pack(">Hhhhh", *row) + bytes(2)
    out += bytes(-len(out) % 0x10)
    assert len(out) == BOX_TABLE
    return bytes(out) + bytes(BOX_SIZE * len(BOXES))


BOX_TABLE = 0x60


def boxes_code():
    return """
# armor_boxes (r3 the menu frames' model, just fixed up): the armor page's 8 boxes as animations
#   BOX_ANIM_FIRST.. of the model (see BOXES)
armor_boxes:
    lbz 4, 0xc(3)
    cmplwi 4, {BOX_ANIM_FIRST}      # the model the mod knows (and not done yet)
    bnelr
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
    std 23, 0xb0(1)
    std 22, 0xb8(1)
    mr 31, 3                        # r31 = the model
    lis 30, {BOXES_HA}
    addi 30, 30, {BOXES_LO}         # r30 = the table row
    addi 29, 30, {BOX_TABLE}        # r29 = the animation made
    li 28, 0                        # r28 = which
abx_box:
    lhz 3, 0(30)
    slwi 3, 3, 2
    add 3, 3, 31
    lwz 27, 0x48(3)                 # r27 = the source animation
    slwi 3, 28, 2
    add 3, 3, 31
    stw 27, 0x48 + 4 * {BOX_ANIM_FIRST}(3)   # (the source itself, unless it is made below)
    cmpwi 27, 0
    beq abx_next
    lbz 26, 0x10(27)                # r26 = frames
    cmpwi 26, 2
    blt abx_next
    cmpwi 26, {BOX_FRAMES}
    bgt abx_next
    li 4, 7                         # the record's head
    mtctr 4
    addi 4, 27, -4
    addi 5, 29, -4
abx_head:
    lwzu 6, 4(4)
    stwu 6, 4(5)
    bdnz abx_head
    slwi 4, 26, 2                   # the last frame: how far the box is from where it is to be
    add 4, 4, 27
    lwz 4, 0x18(4)
    lhz 5, 0xc(4)
    add 4, 4, 5
    addi 4, 4, 0x10                 # its translations
    lha 5, 2(30)
    lha 6, 2(4)
    bl abx_delta
    mr 25, 5                        # r25 = the middle's h by
    lha 5, 4(30)
    lha 6, 4(4)
    bl abx_delta
    mr 24, 5                        # r24 = v by
    lha 5, 6(30)
    lha 6, 0xa(4)
    bl abx_delta_abs
    mr 23, 5                        # r23 = half width by
    lha 5, 8(30)
    lha 6, 0xc(4)
    bl abx_delta_abs
    mr 22, 5                        # r22 = half height by
    li 7, 0                         # r7 = the frame
abx_frame:
    slwi 8, 7, 2
    add 9, 8, 27
    lwz 9, 0x1c(9)                  # its source
    mulli 10, 7, {BOX_FRAME_SIZE}
    add 10, 10, 29
    addi 10, 10, {BOX_RECORD}       # r10 = its copy
    add 8, 8, 29
    stw 10, 0x1c(8)
    li 11, {BOX_FRAME_SIZE} / 4
    mtctr 11
    addi 11, 9, -4
    addi 12, 10, -4
abx_copy:
    lwzu 0, 4(11)
    stwu 0, 4(12)
    bdnz abx_copy
    addi 11, 26, -1                 # r11 = the frames' last; the share is r7 / r11
    lhz 12, 0xc(10)
    add 12, 12, 10
    addi 12, 12, 0x10               # r12 = its translations
    mullw 0, 25, 7
    divw 0, 0, 11
    lha 3, 2(12)
    add 3, 3, 0
    sth 3, 2(12)
    mullw 0, 24, 7
    divw 0, 0, 11
    lha 3, 4(12)
    add 3, 3, 0
    sth 3, 4(12)
    lhz 3, 0xe(10)                  # the corners, if the frame has them
    cmpwi 3, 5
    blt abx_frame_next
    li 6, 4
    mtctr 6
    addi 12, 12, 8
abx_corner:
    mullw 0, 23, 7
    divw 0, 0, 11
    lha 3, 2(12)
    cmpwi 3, 0
    bge abx_w
    neg 0, 0
abx_w:
    add 3, 3, 0
    sth 3, 2(12)
    mullw 0, 22, 7
    divw 0, 0, 11
    lha 3, 4(12)
    cmpwi 3, 0
    bge abx_h
    neg 0, 0
abx_h:
    add 3, 3, 0
    sth 3, 4(12)
    addi 12, 12, 8
    bdnz abx_corner
abx_frame_next:
    addi 7, 7, 1
    cmpw 7, 26
    blt abx_frame
    slwi 3, 28, 2
    add 3, 3, 31
    stw 29, 0x48 + 4 * {BOX_ANIM_FIRST}(3)
abx_next:
    addi 30, 30, 12
    addi 29, 29, {BOX_SIZE}
    addi 28, 28, 1
    cmpwi 28, {BOX_COUNT}
    blt abx_box
    li 3, {BOX_ANIM_FIRST} + {BOX_COUNT}
    stb 3, 0xc(31)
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
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr
abx_delta:                          # (r5 wanted or KEEP, r6 is) -> r5 by
    cmpwi 5, {KEEP}
    beq abx_keep
    subf 5, 6, 5
    blr
abx_delta_abs:                      # the same against |r6|
    cmpwi 5, {KEEP}
    beq abx_keep
    cmpwi 6, 0
    bge abx_pos
    neg 6, 6
abx_pos:
    subf 5, 6, 5
    blr
abx_keep:
    li 5, 0
    blr
"""


BOX_COUNT = len(BOXES)
