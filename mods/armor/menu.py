"""The armor's place on the pause menu: an "Armor" button, the third on the main list (below
Gadgets, the user's wish 2026-11-04), which opens the armor page (page.py).

Since 2026-11-04: behind 0x13abcc's links the list is made Weapons, Gadgets, Armor, Quick Select,
Items, Help, Options (slots 0-6, each slot's box is the root page's animation word for it, so the
buttons below Gadgets move down one box), Goodies, when unlocked, in slot 7 (an eighth box: see
below why that one may lose its box after a page change; not seen yet). The text below is the
earlier state's (Armor in Goodies' slot 6).

The main list is the root page 0x729a80: 14 frame animation words, the parent (none), the
focused widget (+0x40) and the widgets (+0x44, ended by 0), seven buttons (input 0x141408, draw
0x141c90; +0x14 their frame moby, +0x18..+0x24 the box on screen, +0x30 flags, +0x34 a tab record
{title << 16 | 3, page}, +0x38 up, +0x3c down). Widget i of a page gets the menu's frame moby i
(MENU_FRAMES, set at each page change, 0x13c0cc), which plays the page's animation word i; the
box is that frame's pose on screen. Goodies (the seventh) is there only once it is unlocked
(menu +0xd8, set in 0x13abcc, which also links Weapons and Options to it or around it).

The Armor button (BUTTON, writable data of the mod's own) takes Goodies' place: behind 0x13abcc's
links (LINKS_HOOK), while Goodies is locked, it is put into the root page's list slot 6 (Goodies'
own) and linked between Options and Weapons. Slot 6 has to be it: every child page's animations
start from the main list's boxes, and going back a page plays them backwards to their first
frame, so a widget in slot 7 (an eighth frame, tried first) came back to where slot 7 is before
the mod, a box of no size, and replaying 0x14 on that frame did not bring the box back. With
Goodies unlocked, Goodies keeps slot 6 and the Armor button is not in the list (for now). The
menu's drawing loops (0x13ca68, 0x13de20) leave slot 6 out by its index while menu +0xd8 (Goodies
unlocked) is 0, so with the button there the mod sets that byte, keeping the game's own value in
STATE + A_GOODIES.
The button's text is a text id of the mod's own (ARMOR_TEXT), answered at the button drawing's
two text lookups (TEXT_HOOKS, all eight in 0x141c90).
"""
import struct

from ..game import *  # noqa: F401,F403

MENU = 0xA52BB0
MENU_GOODIES = 0xD8                # byte: Goodies is unlocked; also what has menu slot 6 drawn
A_GOODIES = 0x3C8                  # STATE: the game's own MENU_GOODIES, kept at the menu's opening
MENU_FRAMES = 0xA52D60             # the 14 frame mobys
ROOT_PAGE = 0x729A80
ROOT_LIST_SLOT6 = ROOT_PAGE + 0x44 + 4 * 6
WEAPONS_BUTTON, OPTIONS_BUTTON, GOODIES_BUTTON = 0x729BB0, 0x729D40, 0x729D90
GADGETS_BUTTON, QUICK_BUTTON = 0x729C00, 0x729C50   # Quick Select; Items, Help, Options 0x50 apart behind it
ROOT_LIST = ROOT_PAGE + 0x44
BUTTON_INPUT_DESC, BUTTON_DRAW_DESC = 0x7075F0, 0x7075F8   # the buttons' descriptors (0x141408, 0x141c90)
LINKS_HOOK = 0x13AD88              # stw r8, 0x708(r7): behind the links of Weapons / Options / Goodies (r28 = MENU)
LINKS_HOOK_WORD = 0x91070708
TEXT_HOOKS = (0x141F74, 0x141FA0, 0x142118, 0x142144, 0x142420, 0x1424C0, 0x142554, 0x1425B4)   # bl TEXT_LOOKUP in the button drawing (0x141c90)
ARMOR_TEXT = 0x7F01
ARMOR_NAME = b"Armor"
GADGETS_PAGE = 0x729DE0


def menu_data(vaddr, page):
    """The button, its tab record and its name, at vaddr. page: the armor
    page's address. -> (bytes, {name: address})"""
    at = {"BUTTON": vaddr, "RECORD": vaddr + 0x50, "NAME": vaddr + 0x68}
    button = bytearray(0x50)
    struct.pack_into(">II", button, 0, BUTTON_INPUT_DESC, BUTTON_DRAW_DESC)
    struct.pack_into(">IIII", button, 0x30, 0x84, at["RECORD"], GADGETS_BUTTON, QUICK_BUTTON)
    record = struct.pack(">II", ARMOR_TEXT << 16 | 3, page) + bytes(0x10)
    blob = bytes(button) + record + ARMOR_NAME + b"\0"
    return blob + bytes(-len(blob) % 16), at


MENU_CODE = """
armor_links:                        # replaces stw r8, 0x708(r7) behind 0x13abcc's links (r28 = MENU); r4 stays
    stw 8, 0x708(7)
    lbz 9, {MENU_GOODIES}(28)
    lis 10, {STATE_HA}
    addi 10, 10, {STATE_LO}
    stb 9, {A_GOODIES}(10)          # the real one, before it is set for the button
    lis 10, {ROOT_LIST_HA}          # the list: Weapons, Gadgets, Armor, Quick Select, Items, Help, Options
    addi 10, 10, {ROOT_LIST_LO}
    lis 11, {BUTTON_HA}
    addi 11, 11, {BUTTON_LO}
    stw 11, 8(10)
    lis 12, {QUICK_BUTTON_HA}
    addi 12, 12, {QUICK_BUTTON_LO}
    stw 12, 0xc(10)
    addi 12, 12, 0x50               # Items, Help, Options follow it, 0x50 apart
    stw 12, 0x10(10)
    addi 12, 12, 0x50
    stw 12, 0x14(10)
    addi 12, 12, 0x50
    stw 12, 0x18(10)
    li 12, 0
    cmpwi 9, 0
    beq al_end
    lis 12, {GOODIES_BUTTON_HA}     # Goodies unlocked: behind Options (an eighth box)
    addi 12, 12, {GOODIES_BUTTON_LO}
al_end:
    stw 12, 0x1c(10)
    li 12, 0
    stw 12, 0x20(10)
    lis 12, {GADGETS_BUTTON_HA}     # Gadgets <-> Armor <-> Quick Select
    addi 12, 12, {GADGETS_BUTTON_LO}
    stw 11, 0x3c(12)
    stw 12, 0x38(11)
    lis 12, {QUICK_BUTTON_HA}
    addi 12, 12, {QUICK_BUTTON_LO}
    stw 12, 0x3c(11)
    stw 11, 0x38(12)
    li 9, 1                         # slot 6 is drawn only with this set (0x13ca68, 0x13de20)
    stb 9, {MENU_GOODIES}(28)
    blr

armor_text:                         # replaces bl TEXT_LOOKUP (r3 text id) in the button's drawing
    cmpwi 3, {ARMOR_TEXT}
    beq at_ours
    b {TEXT_LOOKUP}
at_ours:
    lis 3, {NAME_HA}
    addi 3, 3, {NAME_LO}
    blr
"""
