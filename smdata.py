"""Ratchet & Clank: Size Matters (PS2, SCES_550.19) armor for RC1, taken from the player's own disc image.

Nothing of either game is in this repository or in the patch files: like rc2data.py, a patch file
names what it needs (an extract's name, its arguments and the SHA-256 of the result) and
build.py and patch.py make it here from the ISO. Python standard library only, like patch.py.

How the PS2 files work is in NOTES.md, section "Size Matters armor"; in short:
  * the ISO is plain ISO9660; SP.WAD holds the armor, ART/HEROSKIN.PAK the skins (one of them
    carries Ratchet's skeleton, the same rig as RC1's)
  * a WAD is 'HIG!' + TJZIP-compressed asset records; a model (.gde) is VIF packets of
    triangle strips with up to six weights per vertex over a palette of joints, set by a
    display list; its joints are 0x50-byte records with an inverse bind matrix
  * a texture (.gim) is PSP GIM, 8-bit indexed with an RGBA palette
Each piece sits in the space of one joint of Ratchet's skeleton; its joints are joints of that
skeleton, which is RC1's own (one extra joint, 98), so a piece goes onto RC1's Ratchet with an
axis swap and one scale, its weights onto the same bones.
"""
import hashlib
import math
import os
import struct

SETS = ("Wildfire", "Crystal", "Electroshock", "Sludge", "Megabomb", "Hyperborean", "Chameleon")
# The six slots, in the order of the mod's slot bits; each slot's root joint in Ratchet's
# skeleton (Size Matters numbering), checked for all seven sets.
PIECES = ("Helmet", "Torso", "LGlove", "RGlove", "LFoot", "RFoot")
ROOTS = {"Torso": 1, "Helmet": 7, "LGlove": 74, "RGlove": 54, "LFoot": 99, "RFoot": 92}
# The right glove and foot use the left one's texture.
TEXTURE_OF = {"Helmet": "Helmet", "Torso": "Torso", "LGlove": "LGlove", "RGlove": "LGlove", "LFoot": "LFoot", "RFoot": "LFoot"}
TEXTURES = ("Helmet", "Torso", "LGlove", "LFoot")
SKELETON_ENTRY = 2          # the HEROSKIN.PAK model whose skeleton is taken (all skins share it)
ISO_SIZE = 1982988288       # SCES_550.19, Europe/Australia
# Size Matters' model units -> RC1's: the least-squares fit of the two skeletons' joints (all
# but 21-24, which differ; smdata.rc1_joints gives RC1's), axes (x, y, z)_rc1 = (z, x, y)_sm.
SCALE = 54.860295278819045


class Missing(Exception):
    """The disc image is not there, or not the version the mod was made with."""


# --- the disc ---------------------------------------------------------------------------------

class SmIso:
    """The Size Matters disc image (folder: its path, for the messages)."""

    game = "sm"

    def __init__(self, path, rc1=None):
        self.folder = path
        self.rc1 = rc1              # RC1's own data folder (rc2data.Rc2), for _joints_tail
        if not os.path.isfile(path):
            raise Missing(f"{path}: no such file")
        with open(path, "rb") as f:
            f.seek(0x8000)
            pvd = f.read(0x800)
        if pvd[1:6] != b"CD001" or b"RATCHET" not in pvd[40:72]:
            raise Missing(f"{path}: not the disc image of Ratchet & Clank: Size Matters (PS2)")
        self.root = struct.unpack_from("<II", pvd, 156 + 2)
        self.cache = {}

    def _dir(self, f, extent, size):
        f.seek(extent * 0x800)
        data, out, p = f.read(size), {}, 0
        while p < len(data):
            n = data[p]
            if n == 0:
                p = (p // 0x800 + 1) * 0x800
                continue
            ext, length = struct.unpack_from("<I", data, p + 2)[0], struct.unpack_from("<I", data, p + 10)[0]
            name = data[p + 33:p + 33 + data[p + 32]].decode("latin1").split(";")[0]
            out[name.upper()] = (ext, length, data[p + 25] & 2)
            p += n
        return out

    def read(self, name):
        """A file by its path on the disc, e.g. 'SP.WAD' or 'ART/HEROSKIN.PAK'."""
        if name not in self.cache:
            with open(self.folder, "rb") as f:
                extent, size = self.root
                for part in name.upper().split("/"):
                    entries = self._dir(f, extent, size)
                    if part not in entries:
                        raise Missing(f"{self.folder}: no {name} on the disc")
                    extent, size, _ = entries[part]
                f.seek(extent * 0x800)
                self.cache[name] = f.read(size)
        return self.cache[name]


def find(near):
    """A Size Matters ISO in the folder of near (or near itself), or None."""
    folder = near if os.path.isdir(near) else os.path.dirname(os.path.abspath(near))
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if name.lower().endswith(".iso") and os.path.getsize(path) == ISO_SIZE:
            return path
    return None


# --- TJZIP and the WAD ------------------------------------------------------------------------

def tjzip(src, pos, length):
    """The game's TJZIP_Decompress (0x1e8d6e8 in SCES_550.19)."""
    end, out = pos + length, bytearray()

    def raw(p):
        if p >= end:
            return p
        b = src[p]
        p += 1
        if b == 0:
            n, p = src[p] | src[p + 1] << 8, p + 2
        else:
            n = b + 2
        out.extend(src[p:p + n])
        return p + n

    p = raw(pos)
    while p < end:
        b0, b1 = src[p], src[p + 1]
        p += 2
        t = b0 & 0xE0
        if t < 0xC0:
            n, dist, tail = (b0 >> 5) + 4, (b0 << 6) & 0x300 | b1, b0 & 3
        elif t == 0xC0:
            b2 = src[p]
            p += 1
            n, dist, tail = (b0 & 0x1F) + 4, (b1 << 6) & 0x3F00 | b2, b1 & 3
        else:
            b2 = src[p]
            p += 1
            hi, n = (b0 & 0x10) << 10, (b0 & 0xF) + 3
            if n >= 4:
                dist, tail = hi | (b1 & 0xFC) << 6 | b2, b1 & 3
            else:
                b3 = src[p]
                p += 1
                if b1:
                    n, dist, tail = b1 + 0x12, hi | (b2 & 0xFC) << 6 | b3, b2 & 3
                else:
                    b4, b5 = src[p], src[p + 1]
                    p += 2
                    n, dist, tail = b2 << 8 | b3, hi | (b4 & 0xFC) << 6 | b5, b4 & 3
        s = len(out) - dist
        if s < 0:
            raise ValueError("TJZIP: bad distance")
        if dist >= n:
            out.extend(out[s:s + n])
        else:
            for i in range(n):
                out.append(out[s + i])
        if tail == 0:
            p = raw(p)
        elif tail != 3:
            out.extend(src[p:p + tail])
            p += tail
    return bytes(out)


def wad(data):
    """A 'HIG!' WAD -> (its unpacked image, {path below ART\\: (offset of the data, size, type)})."""
    if data[:4] != b"HIG!":
        raise ValueError("not a HIG WAD")
    unpacked, packed = struct.unpack_from("<II", data, 0x3C)
    image = data[:0xC0] + tjzip(data, 0xC0, packed)
    if len(image) != 0xC0 + unpacked:
        raise ValueError("TJZIP: wrong size")
    assets = {}
    for kind in range(12):
        p = struct.unpack_from("<I", image, 4 + 4 * kind)[0]
        while p:
            name = image[p + 4:p + 0x64].split(b"\0")[0].decode("latin1")
            kind_, size, _, nxt = struct.unpack_from("<IIII", image, p + 0x64)
            assets[name.split("\\ART\\", 1)[-1]] = (p + 0xC0, size, kind_)
            p = nxt
    return image, assets


# --- models -----------------------------------------------------------------------------------

def _vif(d, p, end):
    """The UNPACKs of a VIF stream -> {VU address: [(count, bytes)]}"""
    sizes = {0x0: (4, 1), 0x1: (2, 1), 0x2: (1, 1), 0x4: (4, 2), 0x5: (2, 2), 0x6: (1, 2), 0x8: (4, 3),
             0x9: (2, 3), 0xA: (1, 3), 0xC: (4, 4), 0xD: (2, 4), 0xE: (1, 4), 0xF: (2, 1)}
    out = {}
    while p < end:
        w = struct.unpack_from("<I", d, p)[0]
        p += 4
        cmd, num, imm = w >> 24 & 0x7F, w >> 16 & 0xFF, w & 0xFFFF
        if cmd >= 0x60:
            size, count = sizes[cmd & 0xF]
            n = num or 256
            nbytes = (size * count * n + 3) & ~3
            out.setdefault(imm & 0x3FF, []).append((n, d[p:p + nbytes]))
            p += nbytes
        elif cmd == 0x20:
            p += 4
        elif cmd in (0x30, 0x31):
            p += 16
        elif cmd == 0x4A:
            p += 8 * (num or 256)
        elif cmd in (0x50, 0x51):
            p += 16 * (imm or 0x10000)
    return out


def _joints(d, p, end):
    """The joint records from p: [(inverse bind matrix rows, parent)]"""
    out = []
    while p + 0x50 <= end and struct.unpack_from("<I", d, p + 0x40)[0] == 0x33333333:
        m = struct.unpack_from("<16f", d, p)
        out.append(([m[0:4], m[4:8], m[8:12], m[12:16]], d[p + 0x44]))
        p += 0x50
    return out


def _joint_position(rows):
    """The origin of a joint from its inverse bind matrix (row vectors): p * R + T = 0."""
    r = [row[:3] for row in rows[:3]]
    t = rows[3][:3]
    det = (r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1]) - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
           + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0]))
    inv = [[(r[(j + 1) % 3][(i + 1) % 3] * r[(j + 2) % 3][(i + 2) % 3] - r[(j + 1) % 3][(i + 2) % 3] * r[(j + 2) % 3][(i + 1) % 3]) / det
            for j in range(3)] for i in range(3)]
    return [-sum(t[k] * inv[k][c] for k in range(3)) for c in range(3)]


def _first_joint_table(d, start, end):
    p = start
    while p + 0x50 <= end:
        if struct.unpack_from("<I", d, p + 0x40)[0] == 0x33333333 and d[p + 0x44] == 0xFF:
            return _joints(d, p, end)
        p += 4
    raise ValueError("no joints")


def _skeleton(sm):
    """Ratchet's skeleton in Size Matters: joint positions (model units)."""
    pak = sm.read("ART/HEROSKIN.PAK")
    o, s = struct.unpack_from("<II", pak, 16 + 8 * SKELETON_ENTRY)
    return [_joint_position(rows) for rows, _ in _first_joint_table(pak, o, o + s)]


def _rc1_bone(j):
    """Size Matters joint -> RC1 joint (Size Matters has one more, 98)."""
    return j if j < 98 else j - 1


def _piece(d, m, size):
    """A piece's model -> (strips [[(position, normal, uv, {joint: weight})]], its joints' positions)."""
    h = struct.unpack_from("<6I", d, m)
    head = m + h[5] + 0x14 * h[2]                       # the mesh header behind the texture records
    batches, table, dl = struct.unpack_from("<I", d, head + 4)[0], m + struct.unpack_from("<I", d, head + 0x14)[0], \
        m + struct.unpack_from("<I", d, head + 0x18)[0]
    slots, strips, p = [None] * 6, [], dl
    while True:
        x = struct.unpack_from("<I", d, p)[0]
        p += 4
        op = x >> 24
        if op == 0xFE:
            break
        if op in (0xFA, 0xFB):
            slots[x >> 16 & 0xFF] = x & 0xFFFF
        elif op == 0x01:
            count, _, nbytes, off = struct.unpack_from("<4I", d, m + (x & 0xFFFFFF))
            u = _vif(d, m + off, m + off + nbytes)
            for k in range(len(u[5])):
                n = u[5][k][0]
                wa, nr, tx, ps = u[1][k][1], u[2][k][1], u[3][k][1], u[5][k][1]
                strip = []
                for i in range(n):
                    w = list(struct.unpack_from("4b", wa, 4 * i)) + list(struct.unpack_from("<2h", tx, 8 * i + 4))
                    bones = {}
                    for s_, weight in enumerate(w):
                        if weight > 0:
                            bones[slots[s_]] = bones.get(slots[s_], 0) + weight
                    pos = [(v - 16384) / 16384 for v in struct.unpack_from("<3h", ps, 6 * i)]
                    nrm = [v / 127 for v in struct.unpack_from("3b", nr, 4 * i)]
                    uv = struct.unpack_from("<2h", tx, 8 * i)
                    strip.append((pos, nrm, ((uv[0] - 1024) / 1024, uv[1] / 1024), bones))
                strips.append(strip)
    joints = _first_joint_table(d, p, m + size)
    return strips, [_joint_position(rows) for rows, _ in joints]


def _assets(sm):
    if "sp" not in sm.cache:
        sm.cache["sp"] = wad(sm.read("SP.WAD"))
    return sm.cache["sp"]


def _find(assets, start, kind):
    """A model: the record whose file name starts with start (the .mb.ps2.gde, cut short in some names)."""
    for name, (off, size, k) in assets.items():
        file = name.split("\\")[-1]
        if k == kind and file.lower().startswith(start.lower()) and ".ps2" in file:
            return off, size
    raise KeyError(start)


def armor_mesh(sm, first_vertex):
    """All pieces, sets in SETS order, pieces in PIECES order, converted to RC1 vertices.
    first_vertex: the index of the first armor vertex in the vertex buffer the indices are for.
    -> (vertices: 0x28 bytes each as RC1's, indices: u16 (triangle list), [(first index, index
    count, vertex count) per piece])"""
    key = ("mesh", first_vertex)
    if key in sm.cache:
        return sm.cache[key]
    image, assets = _assets(sm)
    skeleton = _skeleton(sm)
    scale = SCALE
    vertices, indices, table = bytearray(), [], []
    count = first_vertex
    for set_ in SETS:
        for piece in PIECES:
            off, size = _find(assets, set_ + piece, 5)
            strips, joints = _piece(image, off, size)
            root = ROOTS[piece]
            shift = [skeleton[root][c] - joints[1][c] for c in range(3)]
            near = []
            for q in joints:                             # the piece's joints are the skeleton's
                p = [q[c] + shift[c] for c in range(3)]
                near.append(min(range(len(skeleton)), key=lambda j: sum((skeleton[j][c] - p[c]) ** 2 for c in range(3))))
            start, first = len(indices), count
            for strip in strips:
                base = count
                for pos, nrm, uv, bones in strip:
                    p = [pos[c] + shift[c] for c in range(3)]
                    x, y, z = p[2] * scale, p[0] * scale, p[1] * scale
                    nx, ny, nz = nrm[2], nrm[0], nrm[1]
                    length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
                    weights = {}
                    for joint, w in bones.items():
                        r = _rc1_bone(near[joint])
                        weights[r] = weights.get(r, 0) + w
                    top = sorted(weights.items(), key=lambda kv: -kv[1])[:4]
                    total = sum(w for _, w in top)
                    ws = [round(255 * w / total) for _, w in top]
                    ws[0] += 255 - sum(ws)
                    ws += [0] * (4 - len(ws))
                    bs = [r for r, _ in top] + [0] * (4 - len(top))
                    vertices += struct.pack(">8f", x, y, z, nx / length, ny / length, nz / length, uv[0], uv[1])
                    vertices += bytes(ws) + bytes(bs)
                    count += 1
                for i in range(len(strip) - 2):
                    a_, b_, c_ = strip[i][0], strip[i + 1][0], strip[i + 2][0]
                    if a_ == b_ or b_ == c_ or a_ == c_:
                        continue
                    tri = (base + i, base + i + 1, base + i + 2) if i % 2 == 0 else (base + i + 1, base + i, base + i + 2)
                    indices.extend(tri)
            table.append((start, len(indices) - start, count - first))
    if count > 0xFFFF:
        raise ValueError("too many vertices for u16 indices")
    sm.cache[key] = bytes(vertices), struct.pack(f">{len(indices)}H", *indices), table
    return sm.cache[key]


# --- textures ---------------------------------------------------------------------------------

def _gim(d):
    """PSP GIM, 8-bit (or 4-bit) indexed with an RGBA8888 palette -> (width, height, rows of (r, g, b))"""
    def walk(p, end):
        while p < end:
            bid, _, size, nxt, doff = struct.unpack_from("<HHIII", d, p)
            yield bid, p + doff
            if bid in (2, 3):
                yield from walk(p + doff, p + size)
            if not nxt:
                break
            p += nxt
    image = palette = None
    for bid, at in walk(0x10, len(d)):
        if bid == 4:
            image = at
        elif bid == 5:
            palette = at
    fmt, order, w, h, bpp, align = struct.unpack_from("<HHHHHH", d, image + 4)
    pixels = image + struct.unpack_from("<I", d, image + 0x1C)[0]
    pfmt, _, pw, ph = struct.unpack_from("<HHHH", d, palette + 4)
    ppix = palette + struct.unpack_from("<I", d, palette + 0x1C)[0]
    if order != 0 or pfmt != 3 or fmt not in (4, 5):
        raise ValueError("GIM format not handled")
    colours = [tuple(d[ppix + 4 * i:ppix + 4 * i + 3]) for i in range(pw * ph)]
    pitch = ((w * bpp + 7) // 8 + align - 1) // align * align
    rows = []
    for y in range(h):
        row = d[pixels + pitch * y:pixels + pitch * (y + 1)]
        if fmt == 5:
            rows.append([colours[row[x]] for x in range(w)])
        else:
            rows.append([colours[row[x // 2] >> (4 * (x & 1)) & 15] for x in range(w)])
    return w, h, rows


def _dxt5(rows):
    """Rows of (r, g, b), opaque -> DXT5 blocks (sides below 4 padded)."""
    h, w = len(rows), len(rows[0])
    out = bytearray()
    for by in range(0, max(h, 4), 4):
        for bx in range(0, max(w, 4), 4):
            px = [rows[min(by + i // 4, h - 1)][min(bx + i % 4, w - 1)] for i in range(16)]
            out += b"\xff\xff" + bytes(6)
            hi = tuple(max(p[c] for p in px) for c in range(3))
            lo = tuple(min(p[c] for p in px) for c in range(3))
            c0 = (hi[0] * 31 // 255) << 11 | (hi[1] * 63 // 255) << 5 | hi[2] * 31 // 255
            c1 = (lo[0] * 31 // 255) << 11 | (lo[1] * 63 // 255) << 5 | lo[2] * 31 // 255
            if c0 < c1:
                c0, c1, hi, lo = c1, c0, lo, hi
            bits = 0
            if c0 != c1:
                ends = (hi, lo, tuple((2 * a + b) // 3 for a, b in zip(hi, lo)), tuple((a + 2 * b) // 3 for a, b in zip(hi, lo)))
                for i, p in enumerate(px):
                    k = min(range(4), key=lambda k: (ends[k][0] - p[0]) ** 2 + (ends[k][1] - p[1]) ** 2 + (ends[k][2] - p[2]) ** 2)
                    bits |= k << (2 * i)
            out += struct.pack("<HHI", c0, c1, bits)
    return bytes(out)


def _half(rows):
    h, w = len(rows), len(rows[0])
    if h == 1 and w == 1:
        return rows
    h2, w2 = max(h // 2, 1), max(w // 2, 1)
    return [[tuple(sum(rows[min(2 * y + dy, h - 1)][min(2 * x + dx, w - 1)][c] for dy in (0, 1) for dx in (0, 1)) // 4 for c in range(3))
             for x in range(w2)] for y in range(h2)]


def armor_textures(sm):
    """The 28 textures (SETS x TEXTURES) as DXT5 with every mip level -> (a table of
    {u32 offset of the pixels from the first, u16 width, u16 height, u16 levels, u16 0} per
    texture, then the pixels, each texture 0x80-aligned)"""
    image, assets = _assets(sm)
    head, pixels = bytearray(), bytearray()
    for set_ in SETS:
        for piece in TEXTURES:
            off, size = _texture_asset_of(assets, set_, piece)
            w, h, rows = _gim(image[off:off + size])
            levels, at = 0, len(pixels)
            while True:
                pixels += _dxt5(rows)
                levels += 1
                if len(rows) == 1 and len(rows[0]) == 1:
                    break
                rows = _half(rows)
            pixels += bytes(-len(pixels) % 0x80)
            head += struct.pack(">IHHHH", at, w, h, levels, 0)
    return bytes(head) + bytes(pixels)


def _texture_asset_of(assets, set_, piece):
    """A piece's texture: the .gim in the folder CHARACTERS\\<Set><Piece>\\."""
    folder = ("\\" + set_ + piece + "\\").lower()
    for name, (off, size, kind) in assets.items():
        if kind == 8 and folder in name.lower():
            return off, size
    raise KeyError(set_ + piece)


def rc1_joints(model):
    """RC1 Ratchet's joint positions (model units) from his model (header +0x14: inverse bind
    matrices, 0x40 each; the fourth row is the joint's position, negated, in 1024ths)."""
    count, at = model[8], struct.unpack_from(">I", model, 0x14)[0]
    return [[-v / 1024 for v in struct.unpack_from(">3f", model, at + 0x40 * i + 0x30)] for i in range(count)]


def armor_vertices(sm, first_vertex):
    """The armor's vertices for RC1 (armor_mesh)."""
    return armor_mesh(sm, first_vertex)[0]


def armor_indices(sm, first_vertex):
    """{u32 first index, u32 index count} per piece (SETS x PIECES), then the u16 indices (armor_mesh)."""
    _, indices, table = armor_mesh(sm, first_vertex)
    return b"".join(struct.pack(">II", first, count) for first, count, _ in table) + indices


# --- menu icons ------------------------------------------------------------------------------

ICON = 64              # icons: 64 x 64 DXT5 without mip levels, as RC1's item icons
ICON_PIECES = (("Helmet",), ("Torso",), ("RGlove",), ("LFoot", "RFoot"))   # the four rows of the armor page (one glove: in the T-pose the two are far apart)
ICON_TURN = 0.45       # radians about the vertical: a three-quarter view from the front
ICON_ROLL = {"RGlove": -0.75}   # the glove's arm, horizontal in the T-pose, tilted up in the picture


def _dxt5_alpha(rows):
    """Rows of (r, g, b, a) -> DXT5 blocks with the alpha."""
    h, w = len(rows), len(rows[0])
    out = bytearray()
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            px = [rows[by + i // 4][bx + i % 4] for i in range(16)]
            a0, a1 = max(p[3] for p in px), min(p[3] for p in px)
            abits = 0
            if a0 != a1:
                ramp = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
                for i, p in enumerate(px):
                    abits |= min(range(8), key=lambda k: abs(ramp[k] - p[3])) << (3 * i)
            out += bytes((a0, a1)) + abits.to_bytes(6, "little")
            out += _dxt5([[px[r * 4 + c][:3] for c in range(4)] for r in range(4)])[8:16]
    return bytes(out)


def _icon(meshes, roll=0.0):
    """[(vertices bytes as RC1's, u16 indices bytes, texture rows)] -> rows of (r, g, b, a), ICON square:
    the pieces seen from the front (+x), turned by ICON_TURN, tilted by roll in the picture, lit from
    the upper left, framed to fit."""
    big = ICON * 2
    c, s_ = math.cos(ICON_TURN), math.sin(ICON_TURN)
    cr, sr = math.cos(roll), math.sin(roll)
    tris, pts = [], []
    for vertices, indices, (tw, th, trows) in meshes:
        n = len(vertices) // 0x28
        verts = []
        for i in range(n):
            x, y, z, nx, ny, nz, u, v = struct.unpack_from(">8f", vertices, 0x28 * i)
            sx, depth = y * c + x * s_, x * c - y * s_
            snx = ny * c + nx * s_
            sx, sy = sx * cr - z * sr, sx * sr + z * cr
            verts.append((sx, sy, depth, (snx * cr - nz * sr, snx * sr + nz * cr, nx * c - ny * s_), u, v))
            pts.append((sx, sy))
        idx = struct.unpack(f">{len(indices) // 2}H", indices)
        for t in range(0, len(idx) - 2, 3):
            tris.append((verts[idx[t]], verts[idx[t + 1]], verts[idx[t + 2]], trows, tw, th))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    span = max(max(xs) - min(xs), max(ys) - min(ys)) * 1.08
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    scale = big / span
    zbuf = [[-1e9] * big for _ in range(big)]
    col = [[None] * big for _ in range(big)]
    light = (-0.45, 0.55, 0.7)
    for a, b, d, trows, tw, th in tris:
        P = [((p[0] - cx) * scale + big / 2, big / 2 - (p[1] - cy) * scale, p[2]) for p in (a, b, d)]
        x0, x1 = max(int(min(p[0] for p in P)), 0), min(int(max(p[0] for p in P)) + 1, big - 1)
        y0, y1 = max(int(min(p[1] for p in P)), 0), min(int(max(p[1] for p in P)) + 1, big - 1)
        den = (P[1][1] - P[2][1]) * (P[0][0] - P[2][0]) + (P[2][0] - P[1][0]) * (P[0][1] - P[2][1])
        if abs(den) < 1e-9:
            continue
        for py in range(y0, y1 + 1):
            for px in range(x0, x1 + 1):
                fx, fy = px + 0.5, py + 0.5
                w0 = ((P[1][1] - P[2][1]) * (fx - P[2][0]) + (P[2][0] - P[1][0]) * (fy - P[2][1])) / den
                w1 = ((P[2][1] - P[0][1]) * (fx - P[2][0]) + (P[0][0] - P[2][0]) * (fy - P[2][1])) / den
                w2 = 1 - w0 - w1
                if w0 < 0 or w1 < 0 or w2 < 0:
                    continue
                depth = w0 * P[0][2] + w1 * P[1][2] + w2 * P[2][2]
                if depth <= zbuf[py][px]:
                    continue
                zbuf[py][px] = depth
                u = w0 * a[4] + w1 * b[4] + w2 * d[4]
                v = w0 * a[5] + w1 * b[5] + w2 * d[5]
                tex = trows[min(max(int(v * th), 0), th - 1)][min(max(int(u * tw), 0), tw - 1)]
                nrm = [w0 * a[3][k] + w1 * b[3][k] + w2 * d[3][k] for k in range(3)]
                ln = math.sqrt(sum(q * q for q in nrm)) or 1
                lit = 0.45 + 0.75 * abs(sum(nrm[k] / ln * light[k] for k in range(3)))
                col[py][px] = tuple(min(255, int(t * lit)) for t in tex)
    rows = []
    for y in range(ICON):
        row = []
        for x in range(ICON):
            cs = [col[2 * y + dy][2 * x + dx] for dy in (0, 1) for dx in (0, 1)]
            hit = [q for q in cs if q is not None]
            if not hit:
                row.append((0, 0, 0, 0))
            else:
                row.append(tuple(sum(q[k] for q in hit) // len(hit) for k in range(3)) + (255 * len(hit) // 4,))
        rows.append(row)
    return rows


def armor_icons(sm, first_vertex):
    """The armor page's icons, SETS x ICON_PIECES, each ICON x ICON DXT5 (0x1000 bytes)."""
    image, assets = _assets(sm)
    vertices, indices, table = armor_mesh(sm, first_vertex)
    textures = {}
    out = bytearray()
    for si, set_ in enumerate(SETS):
        for group in ICON_PIECES:
            meshes = []
            for piece in group:
                p = si * len(PIECES) + PIECES.index(piece)
                first, count, nverts = table[p]
                vstart = sum(t[2] for t in table[:p])
                vb = vertices[0x28 * vstart:0x28 * (vstart + nverts)]
                ib = struct.pack(f">{count}H", *[i - first_vertex - vstart for i in struct.unpack_from(f">{count}H", indices, 2 * first)])
                key = (set_, TEXTURE_OF[piece])
                if key not in textures:
                    off, size = _texture_asset_of(assets, set_, TEXTURE_OF[piece])
                    textures[key] = _gim(image[off:off + size])
                meshes.append((vb, ib, textures[key]))
            out += _dxt5_alpha(_icon(meshes, ICON_ROLL.get(group[0], 0.0)))
    return bytes(out)


# The armor powers' particle textures, Size Matters' own effect textures (GLOBAL.WAD, SFX\TEXTURES):
# (name, file, crop (x, y, w, h) of an atlas or None). The mod's texture slots follow this order
# (mods/armor/sfx.py); the flat ones (laid on the ground) are the last FX_FLAT.
FX_TEXTURES = (
    ("FLAME", "fire01.gim", None),                    # Wildfire: flames on the armor, burning enemies
    ("BLAZE", "fire02.gim", None),                    # bigger fire: fireball, Wildburst
    ("MEGA", "megabomb_flare.gim", None),             # Mega-Bomb: the glow and the blast
    ("BOLT", "lightning.gim", None),                  # Electroshock: arcs
    ("SPARK", "spark_bright.gim", None),              # Electroshock: sparks
    ("SHARD", "IceShard01.gim", None),                # Hyperborean: ice shards
    ("SNOW", "snowflake.gim", None),                  # Hyperborean: frost
    ("CRYSTAL", "crystal_debris.gim", (0, 0, 32, 32)),   # Crystallix: crystal debris
    ("GOO", "sludge_splats.gim", (0, 0, 32, 32)),        # Sludge: drips and splats
    ("GAS", "sludge_clouds.gim", (0, 0, 32, 32)),        # Sludge: the puddle's fumes
    ("SMOKE", "firecracker_fire_smoke.gim", (32, 32, 32, 32)),   # smoke over fire and blasts
    ("ESBOLT", "electroshock_bolt.gim", None),        # Electroshock: the arcs over the armor
    ("FLING", "sludge_fling.gim", (0, 0, 64, 32)),    # Sludge: goo flung off the armor
    ("PURPLE", "purplecloud.gim", None),              # Shock Crystal: the dark purple smoke at its foot
    ("GLOW", "halo02.gim", None),                     # a white glow, tinted: flashes, glints, Chameleon's rim
    ("RING", "ring1.gim", None),                      # flat: shock rings on the ground
    ("FIRE_RING", "FireRing.gim", None),              # flat: a ring of fire
    ("RIPPLE", "ringripple.gim", None),               # flat: an electric / ice wave
    ("WILDFIRE_PRINT", "wildfire_footprint.gim", None),   # flat: footprints
    ("SLUDGE_PRINT", "sludge_footprint.gim", None),
    ("MEGA_PRINT", "megabomb_footprint.gim", None),
    ("PUDDLE", "sludge_splats.gim", (32, 0, 32, 32)),    # flat: the sludge puddle
    ("FLAKES", "crystal_debris.gim", (0, 0, 32, 32)),    # flat: Crystallix's debris lying on the floor
    ("CURTAIN", "electroshock_wave.gim", None),       # upright: Electroshock's wave, a curtain racing out
)
FX_FLAT = 9
# How a texture's edges are softened (alpha only), for the textures drawn as camera-facing quads:
# "edge" fades every border over FEATHER of the side, "round" fades it towards a circle (a tiling
# texture: purplecloud's alpha is ~100 right up to its border, so a puff of it was a purple
# square), "sides" fades only the left and right (the curtain's segments meet there, its white top
# edge stands on the ground). Seen 2026-11-07: the strip textures drawn as quads (electroshock_wave,
# lightning, electroshock_bolt, purplecloud) were coloured rectangles in game.
FX_SOFT = {"PURPLE": "round", "CURTAIN": "sides"}
FEATHER = 0.18


def _gim_rgba(d):
    """PSP GIM, 8-bit (or 4-bit) indexed with an RGBA8888 palette -> rows of (r, g, b, a)"""
    def walk(p, end):
        while p < end:
            bid, _, size, nxt, doff = struct.unpack_from("<HHIII", d, p)
            yield bid, p + doff
            if bid in (2, 3):
                yield from walk(p + doff, p + size)
            if not nxt:
                break
            p += nxt
    image = palette = None
    for bid, at in walk(0x10, len(d)):
        if bid == 4:
            image = at
        elif bid == 5:
            palette = at
    fmt, order, w, h, bpp, align = struct.unpack_from("<HHHHHH", d, image + 4)
    pixels = image + struct.unpack_from("<I", d, image + 0x1C)[0]
    pfmt, _, pw, ph = struct.unpack_from("<HHHH", d, palette + 4)
    ppix = palette + struct.unpack_from("<I", d, palette + 0x1C)[0]
    if order != 0 or pfmt != 3 or fmt not in (4, 5):
        raise ValueError("GIM format not handled")
    colours = [tuple(d[ppix + 4 * i:ppix + 4 * i + 4]) for i in range(pw * ph)]
    pitch = ((w * bpp + 7) // 8 + align - 1) // align * align
    rows = []
    for y in range(h):
        row = d[pixels + pitch * y:pixels + pitch * (y + 1)]
        if fmt == 5:
            rows.append([colours[row[x]] for x in range(w)])
        else:
            rows.append([colours[row[x // 2] >> (4 * (x & 1)) & 15] for x in range(w)])
    return rows


def _glow_alpha(rows):
    """A texture Size Matters draws added to the screen (opaque, light on black: FireRing,
    ringripple) -> one for RC1's blending: the brightness as alpha, the colour brought back to full
    (else its black square darkens the ground: the dull brown rings seen in game 2026-11-06)."""
    out = []
    for r in rows:
        line = []
        for red, green, blue, _a in r:
            a = max(red, green, blue)
            line.append((red * 255 // a, green * 255 // a, blue * 255 // a, a) if a else (0, 0, 0, 0))
        out.append(line)
    return out


def _soften(rows, how):
    """FX_SOFT: the alpha faded towards the borders (or a circle), so a quad of it has no hard edge."""
    h, w = len(rows), len(rows[0])
    out = []
    for y, r in enumerate(rows):
        line = []
        for x, (red, green, blue, a) in enumerate(r):
            u, v = (x + 0.5) / w, (y + 0.5) / h
            if how == "round":
                d = ((u - 0.5) ** 2 + (v - 0.5) ** 2) ** 0.5
                k = min(1.0, max(0.0, (0.5 - d) / 0.3))
                k = k * k * (3 - 2 * k)
            elif how == "sides":
                k = min(1.0, min(u, 1 - u) / 0.1)
            else:
                k = min(1.0, min(u, 1 - u, v, 1 - v) / FEATHER)
            line.append((red, green, blue, int(a * k + 0.5)))
        out.append(line)
    return out


def armor_fx(sm):
    """FX_TEXTURES as DXT5 (one level) -> a table of {u32 offset of the pixels from the first
    texture's, u16 width, u16 height} per texture, padded to 0x80, then the pixels (0x80-aligned)."""
    image, assets = wad(sm.read("GLOBAL.WAD"))
    files = {name.split("\\")[-1].lower(): (off, size) for name, (off, size, kind) in assets.items() if "sfx\\" in name.lower()}
    table, pixels = bytearray(), bytearray()
    for i, (_name, file, crop) in enumerate(FX_TEXTURES):
        off, size = files[file.lower()]
        rows = _gim_rgba(image[off:off + size])
        if crop:
            x, y, w, h = crop
            rows = [r[x:x + w] for r in rows[y:y + h]]
        if all(p[3] == 0xFF for r in rows for p in r):
            rows = _glow_alpha(rows)
        flat = i >= len(FX_TEXTURES) - FX_FLAT
        soft = FX_SOFT.get(_name, None if flat else "edge")
        if soft:
            rows = _soften(rows, soft)
        pixels += bytes(-len(pixels) % 0x80)
        table += struct.pack(">IHH", len(pixels), len(rows[0]), len(rows))
        pixels += _dxt5_alpha(rows)
    table += bytes(-len(table) % 0x80)
    return bytes(table) + bytes(pixels)


# --- the powers' models -----------------------------------------------------------------------
# Size Matters' own models of the armor's powers (SP.WAD), rigid models of another kind than the
# armor's (header +4 0x10000004; mesh header behind the texture records (+0x10 their count, 0x14
# each): +0xc the position scale times 32768, +0x14 the group count, +0x18 a table of {batch count,
# size, offset} per group, each group drawn with the texture of its place; a batch is a VIF stream
# with STCYCL cl=4 wl=1: @1 V2-16 u, v (1024 = 1), @2 V4-8 the normal (signed / 127), @3 V4-8 a
# colour, @4 V3-16 the position, then MSCNT, one triangle strip each). Units: Size Matters' world,
# about a centimetre (its hologram Ratchet is 142 tall; RC1's Ratchet is 1.5): SM_TO_RC1.
#   SHARD1, SHARD2  CrystalGroundShard1/2: the Crystallix field's crystals (class CrystalGroundShard)
#   ICE             HyperboreanIce01: the ice of a frozen enemy and of the Ice II wall (class MobyIce)
#   DECOY           RatchetDecoyInner (pants, body): Chameleon's hologram Ratchet (class
#                   ChameleonDecoy); its scan-line shell (RatchetDecoyOuter) is left out: RC1 drew it
#                   opaque grey over the blue hologram
#   STORM           CrystalGroundShard1 with its other texture, StormCrystal.gim (violet): the Shock
#                   Crystal's quasicrystal (Size Matters' showcase footage: one tall violet crystal)
#   ICE2            HyperboreanIce02 (every level's WAD): the Ice II wall's other pillar
#   BUBBLE          NapalmBubble (every level's WAD, waterGreen.gim): Wildburst's sludge bubble
#   BEACON          TripleWaveBeacon (every level's WAD): the device the Triple Wave strike plants
# Models and textures are looked up in SP.WAD, then in level 1's WAD (FX_WADS; the level WADs hold
# the same bytes of these, checked for 01 and 05).
FX_MODELS = (
    ("SHARD1", (("CrystalGroundShard1Master", ("crystal.gim",)),)),
    ("SHARD2", (("CrystalGroundShard2Master", ("crystal.gim",)),)),
    ("ICE", (("HyperboreanIce01Master", ("Ice.gim",)),)),
    ("DECOY", (("RatchetDecoyInnerMaster", ("Rachet_PantsHOLO.gim", "Ratchett_BodyHOLO.gim")),)),
    ("STORM", (("CrystalGroundShard1Master", ("StormCrystal.gim",)),)),
    ("ICE2", (("HyperboreanIce02Master", ("Ice.gim",)),)),
    ("BUBBLE", (("NapalmBubbleMaster", ("waterGreen.gim",)),)),
    ("BEACON", (("TripleWaveBeaconMaster", ("TripleWaveBeacon.gim",)),)),
)
FX_WADS = ("SP.WAD", "WAD/01.WAD")
SM_TO_RC1 = 1.5 / 142.0
FX_MODEL_TEXTURES = tuple(dict.fromkeys(t for _n, parts in FX_MODELS for _m, ts in parts for t in ts))
# An RC1 model of no bones as the game's own simplest (level 1's class 0x9c: a header of 0x70, the
# mesh header, groups, vertices, indices, an empty joint list and one still animation); the joint
# list's 0x50 bytes are that model's as they are, read from the player's own RC1 (_joints_tail).
_MODEL_HEAD = struct.Struct(">IIIIIIIIIfIIIIff II I")


def _joints_tail(sm):
    if sm.rc1 is None:
        raise Missing("Ratchet & Clank 1's own data (the folder rc1/ps3data) is needed for this and was not given")
    import rc2data
    data, start, _size = rc2data._model(sm.rc1, 1, 0x9C)
    at = start + struct.unpack_from(">I", data, start + 0x1C)[0]
    return data[at:at + 0x50]


def _sm_static(d):
    """A rigid Size Matters model -> (position scale, [[strip of (position, normal, uv)]] per group)."""
    h = struct.unpack_from("<6I", d, 0)
    head = h[5] + 0x14 * h[4]
    scale = struct.unpack_from("<f", d, head + 0xC)[0] / 32768
    count, table = struct.unpack_from("<II", d, head + 0x14)
    groups = []
    for g in range(count):
        _n, size, off = struct.unpack_from("<III", d, table + 12 * g)
        strips, cur, p = [], {}, off
        while p < off + size:
            w = struct.unpack_from("<I", d, p)[0]
            p += 4
            cmd, num, imm = w >> 24 & 0x7F, w >> 16 & 0xFF, w & 0xFFFF
            if cmd >= 0x60:
                sizes = {0x0: (4, 1), 0x5: (2, 2), 0x9: (2, 3), 0xC: (4, 4), 0xE: (1, 4)}[cmd & 0xF]
                n = num or 256
                nbytes = (sizes[0] * sizes[1] * n + 3) & ~3
                cur[imm & 0x3FF] = (n, d[p:p + nbytes])
                p += nbytes
            elif cmd == 0x17:
                if 4 in cur:
                    n = cur[4][0]
                    uv = struct.unpack_from(f"<{2 * n}h", cur[1][1])
                    nr = struct.unpack_from(f"<{4 * n}b", cur[2][1])
                    ps = struct.unpack_from(f"<{3 * n}h", cur[4][1])
                    strips.append([(ps[3 * i:3 * i + 3], nr[4 * i:4 * i + 3], uv[2 * i:2 * i + 2]) for i in range(n)])
                cur = {}
            elif cmd == 0x20:
                p += 4
            elif cmd in (0x30, 0x31):
                p += 16
        groups.append(strips)
    return scale, groups


def _fx_model(sm, parts):
    """One RC1 model from Size Matters models (their groups in order) -> (model bytes, the texture of
    each group as an index into FX_MODEL_TEXTURES). Positions in RC1 world units (moby scale 1 = Size
    Matters' size), RC1's axes (x, y, z) = Size Matters' (z, x, y), as Ratchet's."""
    vertices, indices, groups, radius = bytearray(), [], [], 0.0
    for model, textures in parts:
        scale, sm_groups = _sm_static(_fx_asset(sm, model, (5,)))
        for strips, texture in zip(sm_groups, textures):
            first = len(indices)
            for strip in strips:
                base = len(vertices) // 0x28
                for pos, nrm, uv in strip:
                    x, y, z = (c * scale * SM_TO_RC1 for c in pos)
                    nx, ny, nz = (c / 127 for c in nrm)
                    length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
                    vertices += struct.pack(">8f", z, x, y, nz / length, nx / length, ny / length, uv[0] / 1024, -uv[1] / 1024)
                    vertices += b"\xff\0\0\0\0\0\0\0"
                    radius = max(radius, math.sqrt(x * x + y * y + z * z))
                for i in range(len(strip) - 2):
                    if len({strip[i][0], strip[i + 1][0], strip[i + 2][0]}) == 3:
                        indices += (base + i, base + i + 1, base + i + 2)
            groups.append((FX_MODEL_TEXTURES.index(texture), first, len(indices) - first))
    count = len(vertices) // 0x28
    mesh = 0x70
    groups_at = mesh + 0x20
    vb = groups_at + 0x10 * len(groups)
    vb += -vb % 0x10
    ib = vb + len(vertices)
    joints = ib + 2 * len(indices)
    joints += -joints % 0x10
    anim = joints + 0x50
    end = anim + 0x30
    out = bytearray(end)
    radius_units = radius * 1024
    _MODEL_HEAD.pack_into(out, 0, mesh, 0, 0xFFFF, 0x0100FF00, 0, anim, anim, joints, 0, 1.0, 0, 0, 0, 0, 0.0, radius_units,
                          0, 0xC, anim)
    struct.pack_into(">IIIIIIHHHH", out, mesh, len(groups), 0, groups_at, 0, vb, ib, count, 0, count, 0)
    for k, (_t, first, n) in enumerate(groups):
        struct.pack_into(">IIII", out, groups_at + 0x10 * k, 0, first, n, 0x05000000)
    out[vb:vb + len(vertices)] = vertices
    struct.pack_into(f">{len(indices)}H", out, ib, *indices)
    out[joints:joints + 0x50] = _joints_tail(sm)
    struct.pack_into(">IIfIIIII", out, anim, 0, 0, 0.0, 0, 0x01FF0000, 0, 0, anim + 0x20)
    struct.pack_into(">f", out, anim + 0xC, radius_units)
    if count > 0xFFFF:
        raise ValueError("too many vertices")
    return bytes(out), [t for t, _f, _n in groups]


def _fx_wad(sm, name):
    key = "wad:" + name
    if key not in sm.cache:
        sm.cache[key] = wad(sm.read(name))
    return sm.cache[key]


def _fx_asset(sm, start, kinds, exact=False):
    """A power model (by the start of its file name) or texture (exact file name) from FX_WADS."""
    for name in FX_WADS:
        image, assets = _fx_wad(sm, name)
        for path, (off, size, k) in assets.items():
            file = path.split("\\")[-1].lower()
            hit = file == start.lower() if exact else file.startswith(start.lower())
            if k in kinds and hit and size > (0 if exact else 0x200):
                return image[off:off + size]
    raise KeyError(start)


def _find_any(assets, start, kind):
    """A model by the start of its file name (any of Size Matters' model files)."""
    for name, (off, size, k) in assets.items():
        if k == kind and name.split("\\")[-1].lower().startswith(start.lower()) and size > 0x200:
            return off, size
    raise KeyError(start)


def _half_rgba(rows):
    h, w = len(rows), len(rows[0])
    h2, w2 = max(h // 2, 1), max(w // 2, 1)
    return [[tuple(sum(rows[min(2 * y + dy, h - 1)][min(2 * x + dx, w - 1)][c] for dy in (0, 1) for dx in (0, 1)) // 4
                   for c in range(4)) for x in range(w2)] for y in range(h2)]


def armor_fx_models(sm):
    """The powers' models (FX_MODELS) and their textures -> a table {u32 offset, u32 size} per model
    and {u32 offset of the pixels from the first's, u16 width, u16 height, u16 levels, u16 0} per
    texture (FX_MODEL_TEXTURES), padded to 0x80; then the models (each 0x80-aligned, offsets from the
    first, the group's texture field holding its texture's index); then the pixels (DXT5 with mip
    levels down to 4 x 4, each texture 0x80-aligned)."""
    models, table = bytearray(), bytearray()
    for _name, parts in FX_MODELS:
        model, textures = _fx_model(sm, parts)
        model = bytearray(model)
        groups = struct.unpack_from(">I", model, 0x70 + 8)[0]
        for k, t in enumerate(textures):
            struct.pack_into(">I", model, groups + 0x10 * k, t)
        models += bytes(-len(models) % 0x80)
        table += struct.pack(">II", len(models), len(model))
        models += model
    pixels = bytearray()
    for file in FX_MODEL_TEXTURES:
        rows = _gim_rgba(_fx_asset(sm, file, (8, 9), exact=True))
        at, levels = len(pixels), 0
        w, h = len(rows[0]), len(rows)
        while True:
            pixels += _dxt5_alpha(rows)
            levels += 1
            if len(rows) <= 4 or len(rows[0]) <= 4:
                break
            rows = _half_rgba(rows)
        pixels += bytes(-len(pixels) % 0x80)
        table += struct.pack(">IHHHH", at, w, h, levels, 0)
    table += bytes(-len(table) % 0x80)
    models += bytes(-len(models) % 0x80)
    return bytes(table) + bytes(models) + bytes(pixels)


EXTRACTS = dict(armor_vertices=armor_vertices, armor_indices=armor_indices, armor_textures=armor_textures,
                armor_icons=armor_icons, armor_fx=armor_fx, armor_fx_models=armor_fx_models)


def extract(sm, name, args, sha256=None):
    """One extract, checked against its hash when one is given."""
    try:
        data = EXTRACTS[name](sm, *args)
    except (struct.error, ValueError, IndexError, KeyError) as error:
        raise Missing(f"{sm.folder}: cannot extract {name} ({error})")
    if sha256 and hashlib.sha256(data).hexdigest() != sha256:
        raise Missing(f"{sm.folder}: {name} is not what the mod expects (another version of Size Matters?)")
    return data
