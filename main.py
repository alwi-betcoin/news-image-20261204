#!/usr/bin/env python3
"""The Friday Meridian — front page of Friday 4 December 2026.

Re-implements the same drawing as gen.js in Python standard library only
(own 5x7 bitmap font, table-driven scene painters, hand-built PNG encoder),
validates the PNG chunk by chunk, then publishes it by writing the bytes
DIRECTLY to entry.png inside MAKEFUN_OUTPUT_DIR (default "out").

No network, no loaded images, no clock, no randomness: two runs produce
byte-identical output. Run as:
    mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
"""
import hashlib
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024
PAPER = (246, 241, 227)
INK = (22, 22, 22)
RED = (176, 30, 36)
BLUE = (31, 78, 121)
GOLD = (176, 141, 47)
GREEN = (46, 110, 64)
TEAL = (30, 120, 110)
PURPLE = (96, 70, 140)
GRAY = (120, 116, 104)
LIGHT = (226, 220, 205)
SKY = (200, 214, 228)
SKIN = (220, 180, 150)
WOOD = (120, 80, 50)
WHITE = (250, 248, 242)
DARK = (40, 40, 55)

buf = bytearray(bytes(PAPER) * (W * H))


def set_px(x, y, c):
    if x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    buf[i] = c[0]
    buf[i + 1] = c[1]
    buf[i + 2] = c[2]


def fill_rect(x, y, w, h, c):
    for j in range(y, y + h):
        for i in range(x, x + w):
            set_px(i, j, c)


def hline(x, y, w, c):
    for i in range(x, x + w):
        set_px(i, y, c)


def vline(x, y, h, c):
    for j in range(y, y + h):
        set_px(x, j, c)


def line(x0, y0, x1, y1, c):
    dx = abs(x1 - x0)
    sx = 1 if x0 < x1 else -1
    dy = -abs(y1 - y0)
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    while True:
        set_px(x0, y0, c)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def fill_circle(cx, cy, r, c):
    for dy in range(-r, r + 1):
        dx = math.isqrt(r * r - dy * dy)
        for x in range(cx - dx, cx + dx + 1):
            set_px(x, cy + dy, c)


def ring(cx, cy, r_outer, r_inner, c):
    for dy in range(-r_outer, r_outer + 1):
        for dx in range(-r_outer, r_outer + 1):
            d2 = dx * dx + dy * dy
            if d2 <= r_outer * r_outer and d2 >= r_inner * r_inner:
                set_px(cx + dx, cy + dy, c)


def fill_tri(ax, ay, bx, by, cx, cy, c):
    min_x = min(ax, bx, cx)
    max_x = max(ax, bx, cx)
    min_y = min(ay, by, cy)
    max_y = max(ay, by, cy)
    for y in range(min_y, max_y + 1):
        for x in range(min_x, max_x + 1):
            c0 = (x - ax) * (by - ay) - (y - ay) * (bx - ax)
            c1 = (x - bx) * (cy - by) - (y - by) * (cx - bx)
            c2 = (x - cx) * (ay - cy) - (y - cy) * (ax - cx)
            if (c0 >= 0 and c1 >= 0 and c2 >= 0) or (c0 <= 0 and c1 <= 0 and c2 <= 0):
                set_px(x, y, c)


def js_round(x):
    """JavaScript Math.round semantics for the one place it is used."""
    return math.floor(x + 0.5)


# 5x7 bitmap font, designed for this entry. Each glyph is 7 rows; each row
# is a 5-bit number, bit 4 = leftmost pixel.
FONT = {
    'A': [14, 17, 17, 31, 17, 17, 17], 'B': [30, 17, 17, 30, 17, 17, 30],
    'C': [14, 17, 16, 16, 16, 17, 14], 'D': [30, 17, 17, 17, 17, 17, 30],
    'E': [31, 16, 16, 30, 16, 16, 31], 'F': [31, 16, 16, 30, 16, 16, 16],
    'G': [14, 17, 16, 23, 17, 17, 15], 'H': [17, 17, 17, 31, 17, 17, 17],
    'I': [14, 4, 4, 4, 4, 4, 14], 'J': [7, 2, 2, 2, 2, 18, 12],
    'K': [17, 18, 20, 24, 20, 18, 17], 'L': [16, 16, 16, 16, 16, 16, 31],
    'M': [17, 27, 21, 21, 17, 17, 17], 'N': [17, 25, 21, 19, 17, 17, 17],
    'O': [14, 17, 17, 17, 17, 17, 14], 'P': [30, 17, 17, 30, 16, 16, 16],
    'Q': [14, 17, 17, 17, 21, 18, 13], 'R': [30, 17, 17, 30, 20, 18, 17],
    'S': [15, 16, 16, 14, 1, 1, 30], 'T': [31, 4, 4, 4, 4, 4, 4],
    'U': [17, 17, 17, 17, 17, 17, 14], 'V': [17, 17, 17, 17, 17, 10, 4],
    'W': [17, 17, 17, 21, 21, 21, 10], 'X': [17, 17, 10, 4, 10, 17, 17],
    'Y': [17, 17, 10, 4, 4, 4, 4], 'Z': [31, 1, 2, 4, 8, 16, 31],
    '0': [14, 17, 19, 21, 25, 17, 14], '1': [4, 12, 4, 4, 4, 4, 14],
    '2': [14, 17, 1, 6, 8, 16, 31], '3': [31, 2, 4, 2, 1, 17, 14],
    '4': [2, 6, 10, 18, 31, 2, 2], '5': [31, 16, 30, 1, 1, 17, 14],
    '6': [6, 8, 16, 30, 17, 17, 14], '7': [31, 1, 2, 4, 8, 8, 8],
    '8': [14, 17, 17, 14, 17, 17, 14], '9': [14, 17, 17, 15, 1, 2, 12],
    ' ': [0, 0, 0, 0, 0, 0, 0], '.': [0, 0, 0, 0, 0, 12, 12],
    ',': [0, 0, 0, 0, 12, 4, 8], ':': [0, 12, 12, 0, 12, 12, 0],
    ';': [0, 12, 12, 0, 12, 4, 8], '!': [4, 4, 4, 4, 4, 0, 4],
    '?': [14, 17, 1, 2, 4, 0, 4], '-': [0, 0, 0, 14, 0, 0, 0],
    '/': [1, 1, 2, 4, 8, 16, 16], '(': [2, 4, 8, 8, 8, 4, 2],
    ')': [8, 4, 2, 2, 2, 4, 8], '&': [12, 18, 20, 8, 21, 18, 13],
    '%': [17, 17, 2, 4, 8, 17, 17], "'": [4, 4, 8, 0, 0, 0, 0],
    '"': [10, 10, 10, 0, 0, 0, 0], '+': [0, 4, 4, 14, 4, 4, 0],
    '=': [0, 0, 14, 0, 14, 0, 0], '*': [0, 4, 21, 14, 21, 4, 0],
    '\u2022': [0, 0, 4, 14, 14, 4, 0], '$': [4, 14, 20, 14, 5, 14, 4],
    '#': [21, 21, 31, 21, 31, 21, 21], '\u2014': [0, 0, 0, 31, 0, 0, 0],
}


def text_w(s, scale):
    if len(s) == 0:
        return 0
    return len(s) * 6 * scale - scale


def draw_text(x, y, s, scale, c, align=None):
    if align == 'center':
        x = x - text_w(s, scale) // 2
    cx = x
    for ch in s:
        g = FONT.get(ch, FONT[' '])
        for r in range(7):
            row = g[r]
            for col in range(5):
                if (row >> (4 - col)) & 1:
                    fill_rect(cx + col * scale, y + r * scale, scale, scale, c)
        cx += 6 * scale


def text_c(cx, y, s, scale, c):
    draw_text(cx, y, s, scale, c, 'center')


# ---- PNG encoder: chunks + CRC32 built by hand, zlib for the IDAT ----
_CRC_TABLE = []
for _i in range(256):
    _c = _i
    for _k in range(8):
        _c = (0xEDB88320 ^ (_c >> 1)) if (_c & 1) else (_c >> 1)
    _CRC_TABLE.append(_c & 0xFFFFFFFF)


def crc32(data):
    c = 0xFFFFFFFF
    for b in data:
        c = _CRC_TABLE[(c ^ b) & 0xFF] ^ (c >> 8)
    return (c ^ 0xFFFFFFFF) & 0xFFFFFFFF


def _chunk(typ, data):
    tb = typ.encode('ascii')
    body = tb + data
    return struct.pack('>I', len(data)) + body + struct.pack('>I', crc32(body))


# ---- Deterministic DEFLATE (fixed Huffman + greedy LZ77) ----
# Node's zlib and Python's zlib disagree on some inputs, so both entry
# programs share this hand-written encoder: identical bytes by construction.
LEN_BASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258]
LEN_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0]
DIST_BASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577]
DIST_EXTRA = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13]


def deflate_fixed(data):
    out = bytearray()
    bitbuf = 0
    bitcnt = 0

    def put_bits(value, n):
        nonlocal bitbuf, bitcnt
        bitbuf |= value << bitcnt
        bitcnt += n
        while bitcnt >= 8:
            out.append(bitbuf & 0xFF)
            bitbuf >>= 8
            bitcnt -= 8

    def put_code(code, n):
        nonlocal bitbuf, bitcnt
        for i in range(n - 1, -1, -1):
            bitbuf |= ((code >> i) & 1) << bitcnt
            bitcnt += 1
            if bitcnt == 8:
                out.append(bitbuf & 0xFF)
                bitbuf = 0
                bitcnt = 0

    def litlen_code(sym):
        if sym < 144:
            return (0x30 + sym, 8)
        if sym < 256:
            return (0x190 + (sym - 144), 9)
        if sym < 280:
            return (sym - 256, 7)
        return (0xC0 + (sym - 280), 8)

    def match_len(pos, cand, max_len):
        lo = 0
        hi = max_len
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if data[pos:pos + mid] == data[cand:cand + mid]:
                lo = mid
            else:
                hi = mid - 1
        return lo

    put_bits(3, 3)  # BFINAL=1, BTYPE=01 (fixed Huffman)
    n = len(data)
    head = [-1] * 32768
    prev = [-1] * n

    def hash3(p):
        return ((data[p] << 16) ^ (data[p + 1] << 8) ^ data[p + 2]) & 0x7FFF

    pos = 0
    while pos < n:
        best_len = 0
        best_dist = 0
        if pos + 3 <= n:
            h = hash3(pos)
            cand = head[h]
            chain = 0
            while cand != -1 and chain < 32:
                dist = pos - cand
                if dist > 32768:
                    break
                if data[cand] == data[pos]:
                    l = match_len(pos, cand, min(258, n - pos))
                    if l > best_len:
                        best_len = l
                        best_dist = dist
                        if l >= 258:
                            break
                cand = prev[cand]
                chain += 1
            prev[pos] = head[h]
            head[h] = pos
        if best_len >= 3:
            sym = 285
            extra = 0
            eb = 0
            for i in range(28, -1, -1):
                if LEN_BASE[i] <= best_len:
                    sym = 257 + i
                    extra = best_len - LEN_BASE[i]
                    eb = LEN_EXTRA[i]
                    break
            cc = litlen_code(sym)
            put_code(cc[0], cc[1])
            put_bits(extra, eb)
            dsym = 0
            dextra = 0
            deb = 0
            for i in range(29, -1, -1):
                if DIST_BASE[i] <= best_dist:
                    dsym = i
                    dextra = best_dist - DIST_BASE[i]
                    deb = DIST_EXTRA[i]
                    break
            put_code(dsym, 5)
            put_bits(dextra, deb)
            for k in range(1, best_len):
                if pos + k + 3 <= n:
                    h2 = hash3(pos + k)
                    prev[pos + k] = head[h2]
                    head[h2] = pos + k
            pos += best_len
        else:
            cc = litlen_code(data[pos])
            put_code(cc[0], cc[1])
            pos += 1
    end = litlen_code(256)
    put_code(end[0], end[1])
    if bitcnt > 0:
        out.append(bitbuf & 0xFF)
    return bytes(out)


def zlib_wrap(raw):
    return b'\x78\xda' + deflate_fixed(raw) + struct.pack('>I', zlib.adler32(raw) & 0xFFFFFFFF)


def png_bytes():
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]
    comp = zlib_wrap(bytes(raw))
    ihdr = struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)
    sig = bytes([137, 80, 78, 71, 13, 10, 26, 10])
    return sig + _chunk('IHDR', ihdr) + _chunk('IDAT', comp) + _chunk('IEND', b'')


def validate_png(data):
    """Gate-style validation, chunk by chunk. Raises ValueError on failure."""
    if len(data) > 1048576:
        raise ValueError('file over 1 MiB: %d bytes' % len(data))
    if data[:8] != bytes([137, 80, 78, 71, 13, 10, 26, 10]):
        raise ValueError('bad PNG signature')
    pos = 8
    seen = []
    idat = bytearray()
    ihdr_seen = False
    iend_seen = False
    while True:
        if pos + 8 > len(data):
            raise ValueError('truncated chunk header at %d' % pos)
        length = struct.unpack('>I', data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        if pos + 12 + length > len(data):
            raise ValueError('truncated chunk %r' % typ)
        payload = data[pos + 8:pos + 8 + length]
        stored_crc = struct.unpack('>I', data[pos + 8 + length:pos + 12 + length])[0]
        if crc32(typ + payload) != stored_crc:
            raise ValueError('CRC mismatch in chunk %r' % typ)
        name = typ.decode('ascii')
        if not seen and name != 'IHDR':
            raise ValueError('IHDR must be first chunk')
        if name == 'IHDR':
            if ihdr_seen:
                raise ValueError('duplicate IHDR')
            ihdr_seen = True
            w, h, depth, ctype, comp_m, filt_m, inter = struct.unpack('>IIBBBBB', payload)
            if (w, h) != (W, H):
                raise ValueError('dimensions %dx%d, want %dx%d' % (w, h, W, H))
            if depth != 8 or ctype != 2:
                raise ValueError('want 8-bit RGB, got depth %d type %d' % (depth, ctype))
            if comp_m != 0 or filt_m != 0 or inter != 0:
                raise ValueError('unexpected IHDR methods')
        elif name == 'IDAT':
            if iend_seen:
                raise ValueError('IDAT after IEND')
            idat += payload
        elif name == 'IEND':
            if length != 0:
                raise ValueError('IEND must be empty')
            iend_seen = True
        seen.append(name)
        pos += 12 + length
        if name == 'IEND':
            break
    if not iend_seen:
        raise ValueError('missing IEND')
    if pos != len(data):
        raise ValueError('%d trailing bytes after IEND' % (len(data) - pos))
    if not idat:
        raise ValueError('no IDAT data')
    d = zlib.decompressobj()
    raw = d.decompress(bytes(idat))
    if not d.eof:
        raise ValueError('IDAT zlib stream has no end marker')
    if d.unused_data:
        raise ValueError('trailing data after zlib stream')
    if len(raw) != H * (1 + W * 3):
        raise ValueError('decompressed size %d, want %d' % (len(raw), H * (1 + W * 3)))
    for y in range(H):
        if raw[y * (1 + W * 3)] != 0:
            raise ValueError('scanline %d uses filter %d, want 0' % (y, raw[y * (1 + W * 3)]))
    # Strictest check of all: the decompressed pixels must be exactly the
    # picture this program drew (catches any encoder bug, not just format).
    for y in range(H):
        row = raw[y * (1 + W * 3) + 1:(y + 1) * (1 + W * 3)]
        if row != bytes(buf[y * W * 3:(y + 1) * W * 3]):
            raise ValueError('decompressed row %d differs from drawn pixels' % y)
    return True


# ---- Scenes ----
def hero_senate(px, py):
    fill_rect(px, py, 322, 108, (214, 222, 230))
    fill_rect(px, py, 322, 40, (180, 190, 200))
    # US flag on the wall
    vline(px + 14, py + 8, 34, INK)
    for s in range(7):
        fill_rect(px + 18, py + 8 + s * 4, 52, 4, RED if s % 2 == 0 else WHITE)
    fill_rect(px + 18, py + 8, 22, 14, BLUE)
    for i in range(6):
        set_px(px + 22 + (i % 3) * 6, py + 11 + (i // 3) * 5, WHITE)
    # senators' bench with five heads
    fill_rect(px + 84, py + 16, 220, 24, WOOD)
    for i in range(5):
        hx = px + 110 + i * 44
        fill_circle(hx, py + 10, 6, SKIN)
        fill_rect(hx - 8, py + 16, 16, 4, DARK)
    # witness: suit, head, tie
    fill_rect(px + 146, py + 52, 32, 20, (40, 40, 60))
    fill_circle(px + 162, py + 44, 9, SKIN)
    fill_rect(px + 154, py + 36, 16, 4, (30, 30, 30))
    fill_tri(px + 162, py + 54, px + 158, py + 62, px + 166, py + 62, RED)
    # table, nameplate, microphone, papers
    fill_rect(px + 50, py + 72, 222, 20, WOOD)
    hline(px + 50, py + 72, 222, GOLD)
    fill_rect(px + 140, py + 76, 44, 10, WHITE)
    draw_text(px + 162, py + 77, 'HUANG', 1, INK, 'center')
    line(px + 190, py + 72, px + 186, py + 58, INK)
    fill_circle(px + 186, py + 57, 2, INK)
    fill_rect(px + 70, py + 76, 24, 6, WHITE)
    fill_rect(px + 230, py + 76, 24, 6, WHITE)
    fill_rect(px + 252, py + 78, 6, 8, (180, 200, 220))


def hero_beijing(px, py):
    fill_rect(px, py, 322, 108, (238, 222, 170))
    # Great Hall: tiered gold roof, red hall, white columns
    fill_rect(px + 40, py + 20, 242, 10, GOLD)
    fill_tri(px + 20, py + 42, px + 40, py + 20, px + 40, py + 42, GOLD)
    fill_tri(px + 302, py + 42, px + 282, py + 20, px + 282, py + 42, GOLD)
    fill_rect(px + 20, py + 30, 282, 12, GOLD)
    fill_rect(px + 30, py + 42, 262, 48, (150, 28, 28))
    for i in range(12):
        fill_rect(px + 40 + i * 22, py + 46, 6, 40, (240, 235, 220))
    fill_rect(px + 146, py + 62, 30, 24, (90, 16, 16))
    # flags: China left, North Korea right
    vline(px + 60, py + 6, 26, INK)
    fill_rect(px + 64, py + 6, 26, 15, RED)
    fill_circle(px + 70, py + 12, 2, GOLD)
    set_px(px + 78, py + 9, GOLD)
    set_px(px + 80, py + 13, GOLD)
    set_px(px + 76, py + 16, GOLD)
    vline(px + 250, py + 6, 26, INK)
    fill_rect(px + 254, py + 6, 26, 15, BLUE)
    fill_rect(px + 254, py + 9, 26, 3, WHITE)
    fill_rect(px + 254, py + 12, 26, 3, RED)
    # armoured train along the bottom
    fill_rect(px + 16, py + 92, 90, 16, (30, 90, 50))
    fill_rect(px + 22, py + 96, 12, 6, WHITE)
    fill_rect(px + 40, py + 96, 12, 6, WHITE)
    fill_rect(px + 58, py + 96, 12, 6, WHITE)
    fill_rect(px + 112, py + 94, 90, 14, (40, 110, 60))
    fill_rect(px + 120, py + 97, 14, 5, WHITE)
    fill_rect(px + 140, py + 97, 14, 5, WHITE)
    fill_rect(px + 160, py + 97, 14, 5, WHITE)
    fill_rect(px + 208, py + 94, 90, 14, (40, 110, 60))
    fill_rect(px + 216, py + 97, 14, 5, WHITE)
    fill_rect(px + 236, py + 97, 14, 5, WHITE)
    fill_rect(px + 256, py + 97, 14, 5, WHITE)
    for wx in (30, 60, 90, 130, 180, 230, 280):
        fill_circle(px + wx, py + 108, 3, INK)


def hero_kyiv(px, py):
    fill_rect(px, py, 322, 62, (224, 150, 90))
    fill_rect(px, py + 62, 322, 46, (140, 140, 160))
    # smoke columns
    fill_circle(px + 80, py + 30, 10, (120, 120, 120))
    fill_circle(px + 95, py + 18, 8, (130, 130, 130))
    fill_circle(px + 110, py + 10, 6, (140, 140, 140))
    # damaged tower block, jagged top
    fill_rect(px + 20, py + 58, 50, 50, (60, 55, 60))
    fill_rect(px + 20, py + 46, 26, 12, (60, 55, 60))
    fill_rect(px + 52, py + 52, 18, 6, (60, 55, 60))
    for i in range(4):
        fill_rect(px + 26 + i * 11, py + 64, 5, 7, (220, 200, 140))
    # opera house with arched top
    fill_rect(px + 130, py + 60, 80, 48, (200, 190, 170))
    fill_circle(px + 170, py + 60, 20, (200, 190, 170))
    for i in range(4):
        fill_rect(px + 140 + i * 18, py + 66, 5, 34, (120, 110, 95))
    fill_rect(px + 162, py + 88, 16, 20, (90, 70, 60))
    # German embassy flag
    vline(px + 250, py + 30, 46, INK)
    fill_rect(px + 254, py + 30, 28, 6, (0, 0, 0))
    fill_rect(px + 254, py + 36, 28, 6, RED)
    fill_rect(px + 254, py + 42, 28, 6, GOLD)
    fill_rect(px + 250, py + 76, 36, 32, (90, 85, 90))
    # fire glow and rubble
    fill_circle(px + 45, py + 96, 9, (240, 120, 30))
    fill_circle(px + 45, py + 96, 4, (250, 210, 60))
    fill_rect(px + 90, py + 102, 14, 6, (70, 65, 70))
    fill_rect(px + 110, py + 104, 10, 4, (70, 65, 70))
    fill_rect(px + 220, py + 102, 16, 6, (70, 65, 70))


# Grid cell scenes (area x, y, 235 x 48)
def scene_globe(x, y):
    fill_rect(x, y, 235, 48, SKY)
    fill_circle(x + 32, y + 24, 18, (40, 110, 180))
    fill_circle(x + 26, y + 18, 5, (60, 160, 80))
    fill_circle(x + 38, y + 30, 4, (60, 160, 80))
    fill_circle(x + 34, y + 14, 3, (60, 160, 80))
    line(x + 60, y + 8, x + 90, y + 40, RED)
    fill_tri(x + 90, y + 40, x + 80, y + 38, x + 88, y + 30, RED)
    fill_circle(x + 200, y + 12, 8, (240, 180, 60))
    draw_text(x + 120, y + 34, 'EL NINO', 1, RED)


def scene_pardon(x, y):
    fill_rect(x, y, 235, 48, LIGHT)
    fill_rect(x + 8, y + 6, 40, 36, WHITE)
    hline(x + 12, y + 12, 32, INK)
    hline(x + 12, y + 18, 32, INK)
    hline(x + 12, y + 24, 20, INK)
    line(x + 12, y + 34, x + 20, y + 31, INK)
    line(x + 20, y + 31, x + 28, y + 35, INK)
    fill_circle(x + 60, y + 32, 8, RED)
    fill_tri(x + 56, y + 38, x + 64, y + 38, x + 60, y + 46, GOLD)
    draw_text(x + 90, y + 18, '63', 2, RED)


def scene_nobel(x, y):
    fill_rect(x, y, 235, 48, LIGHT)
    fill_rect(x + 22, y + 2, 8, 14, RED)
    fill_rect(x + 32, y + 2, 8, 14, BLUE)
    fill_circle(x + 31, y + 30, 14, GOLD)
    fill_circle(x + 31, y + 30, 9, (212, 175, 55))
    line(x + 31, y + 22, x + 31, y + 38, (140, 110, 30))
    line(x + 24, y + 30, x + 38, y + 30, (140, 110, 30))
    line(x + 26, y + 25, x + 36, y + 35, (140, 110, 30))
    line(x + 36, y + 25, x + 26, y + 35, (140, 110, 30))
    draw_text(x + 60, y + 20, 'PEACE', 1, INK)


def scene_sudan(x, y):
    fill_rect(x, y, 235, 48, (230, 200, 140))
    fill_circle(x + 205, y + 11, 8, (240, 180, 60))
    fill_tri(x, y + 48, x + 70, y + 28, x + 140, y + 48, (200, 165, 95))
    fill_tri(x + 90, y + 48, x + 160, y + 32, x + 235, y + 48, (210, 175, 105))
    fill_rect(x + 14, y + 8, 34, 24, (245, 235, 210))
    line(x + 18, y + 12, x + 44, y + 12, INK)
    line(x + 18, y + 18, x + 44, y + 18, INK)
    line(x + 18, y + 24, x + 36, y + 24, INK)
    line(x + 52, y + 8, x + 62, y + 18, RED)
    line(x + 62, y + 8, x + 52, y + 18, RED)


def scene_aid(x, y):
    fill_rect(x, y, 235, 48, LIGHT)
    fill_rect(x + 12, y + 22, 26, 20, (200, 180, 130))
    fill_circle(x + 25, y + 22, 8, (200, 180, 130))
    fill_rect(x + 42, y + 22, 26, 20, (210, 190, 140))
    fill_circle(x + 55, y + 22, 8, (210, 190, 140))
    fill_rect(x + 27, y + 8, 26, 20, (190, 170, 120))
    fill_circle(x + 40, y + 8, 8, (190, 170, 120))
    line(x + 90, y + 42, x + 90, y + 14, GREEN)
    line(x + 84, y + 20, x + 90, y + 14, GREEN)
    line(x + 96, y + 20, x + 90, y + 14, GREEN)
    fill_circle(x + 90, y + 12, 3, GOLD)
    fill_rect(x + 110, y + 14, 40, 20, BLUE)
    draw_text(x + 130, y + 20, 'UN', 1, WHITE, 'center')


def scene_quake(x, y):
    fill_rect(x, y, 235, 48, LIGHT)
    fill_rect(x + 8, y + 8, 76, 32, WHITE)
    line(x + 12, y + 24, x + 24, y + 24, INK)
    line(x + 24, y + 24, x + 30, y + 14, INK)
    line(x + 30, y + 14, x + 36, y + 34, INK)
    line(x + 36, y + 34, x + 44, y + 18, INK)
    line(x + 44, y + 18, x + 52, y + 28, INK)
    line(x + 52, y + 28, x + 66, y + 24, INK)
    line(x + 66, y + 24, x + 80, y + 24, INK)
    line(x + 100, y + 8, x + 112, y + 20, RED)
    line(x + 112, y + 20, x + 106, y + 32, RED)
    line(x + 106, y + 32, x + 118, y + 42, RED)
    fill_rect(x + 140, y + 18, 34, 24, (150, 140, 130))
    fill_rect(x + 148, y + 24, 6, 8, INK)
    fill_rect(x + 160, y + 24, 6, 8, INK)


def scene_boat(x, y):
    fill_rect(x, y, 235, 48, SKY)
    fill_rect(x, y + 26, 235, 22, (40, 110, 180))
    hline(x + 10, y + 30, 60, WHITE)
    hline(x + 90, y + 34, 70, WHITE)
    hline(x + 170, y + 30, 50, WHITE)
    line(x + 40, y + 26, x + 40, y + 8, INK)
    fill_tri(x + 42, y + 10, x + 42, y + 22, x + 58, y + 22, RED)
    fill_tri(x + 18, y + 24, x + 66, y + 24, x + 58, y + 34, (120, 80, 50))
    fill_tri(x + 18, y + 24, x + 58, y + 34, x + 26, y + 34, (120, 80, 50))
    ring(x + 200, y + 20, 10, 6, (240, 120, 30))
    draw_text(x + 120, y + 36, '100+', 2, WHITE)


def scene_houthi(x, y):
    fill_rect(x, y, 235, 48, (30, 35, 50))
    fill_rect(x + 16, y + 30, 120, 10, (120, 125, 130))
    fill_rect(x + 60, y + 20, 6, 10, (120, 125, 130))
    line(x + 63, y + 20, x + 63, y + 10, (200, 200, 200))
    fill_rect(x + 30, y + 34, 10, 4, (220, 200, 140))
    line(x + 170, y + 30, x + 196, y + 8, (240, 180, 60))
    fill_circle(x + 198, y + 6, 5, (250, 210, 60))
    line(x + 190, y + 16, x + 206, y + 16, (240, 120, 30))
    line(x + 198, y + 2, x + 198, y + 18, (240, 120, 30))
    fill_circle(x + 198, y + 6, 2, (255, 240, 180))
    hline(x, y + 42, 235, (60, 80, 120))


def scene_chess(x, y):
    fill_rect(x, y, 235, 48, LIGHT)
    for r in range(4):
        for c in range(4):
            fill_rect(x + 12 + c * 10, y + 4 + r * 10, 10, 10,
                      WHITE if (r + c) % 2 == 0 else INK)
    fill_circle(x + 27, y + 19, 5, WHITE)
    fill_rect(x + 22, y + 24, 10, 4, WHITE)
    fill_circle(x + 67, y + 29, 5, INK)
    fill_rect(x + 62, y + 34, 10, 4, INK)
    draw_text(x + 90, y + 16, 'GAME 7', 1, INK)
    draw_text(x + 90, y + 28, 'DRAW', 1, INK)


def scene_funeral(x, y):
    fill_rect(x, y, 235, 48, SKY)
    fill_rect(x + 8, y + 10, 90, 14, (120, 130, 140))
    fill_tri(x + 8, y + 24, x + 30, y + 10, x + 30, y + 24, (120, 130, 140))
    fill_tri(x + 98, y + 24, x + 76, y + 10, x + 76, y + 24, (120, 130, 140))
    fill_rect(x + 120, y + 16, 90, 26, (150, 140, 130))
    fill_rect(x + 126, y + 20, 78, 8, WHITE)
    draw_text(x + 165, y + 21, 'PARLOUR', 1, INK, 'center')
    fill_rect(x + 158, y + 32, 12, 10, (90, 70, 60))
    fill_rect(x + 130, y + 32, 8, 6, INK)
    fill_rect(x + 192, y + 32, 8, 6, INK)
    draw_text(x + 208, y + 30, '122', 1, RED)


def scene_tanker(x, y):
    fill_rect(x, y, 235, 48, SKY)
    fill_rect(x, y + 28, 235, 20, (40, 110, 180))
    fill_rect(x + 10, y + 24, 170, 10, (50, 50, 55))
    fill_rect(x + 20, y + 12, 22, 12, RED)
    fill_rect(x + 44, y + 12, 22, 12, BLUE)
    fill_rect(x + 66, y + 12, 22, 12, GOLD)
    fill_rect(x + 88, y + 12, 22, 12, GREEN)
    fill_rect(x + 150, y + 16, 4, 8, (200, 200, 200))
    fill_rect(x + 196, y + 6, 28, 18, BLUE)
    for i in range(8):
        a = i * 0.785398
        set_px(x + 210 + js_round(9 * math.cos(a)),
               y + 15 + js_round(6 * math.sin(a)), GOLD)


def scene_court(x, y):
    fill_rect(x, y, 235, 48, LIGHT)
    fill_tri(x + 20, y + 8, x + 110, y + 8, x + 65, y + 26, (150, 140, 130))
    fill_rect(x + 34, y + 26, 8, 14, WHITE)
    fill_rect(x + 61, y + 26, 8, 14, WHITE)
    fill_rect(x + 88, y + 26, 8, 14, WHITE)
    fill_rect(x + 20, y + 40, 90, 3, (120, 110, 95))
    fill_rect(x + 16, y + 43, 98, 3, (120, 110, 95))
    vline(x + 180, y + 6, 36, INK)
    fill_rect(x + 184, y + 6, 24, 6, RED)
    fill_rect(x + 184, y + 12, 24, 6, GOLD)
    fill_rect(x + 184, y + 18, 24, 6, GREEN)
    draw_text(x + 150, y + 30, 'GUILTY', 1, RED)


# ---- Page layout ----
def draw_page():
    # Masthead
    text_c(512, 8, 'THE FRIDAY MERIDIAN', 6, INK)
    text_c(512, 56, 'FRIDAY, 4 DECEMBER 2026', 3, RED)
    fill_rect(16, 82, 992, 2, INK)
    fill_rect(16, 85, 992, 1, INK)
    # Count line + region bar
    text_c(512, 90, '43 STORIES \u2022 6 CONTINENTS \u2022 ONE DAY', 2, INK)
    text_c(512, 110, 'ASIA 10 \u2022 EUROPE 8 \u2022 MIDDLE EAST 4 \u2022 AFRICA 5 \u2022 AMERICAS 9 \u2022 OCEANIA 1 \u2022 WORLD 6', 1, INK)
    seg_counts = [10, 8, 4, 5, 9, 1, 6]
    seg_colors = [RED, BLUE, GOLD, GREEN, TEAL, PURPLE, GRAY]
    cum = 0
    for i in range(7):
        x0 = 32 + js_round(cum * 960 / 43)
        cum += seg_counts[i]
        x1 = 32 + js_round(cum * 960 / 43)
        fill_rect(x0, 120, x1 - x0, 9, seg_colors[i])
    # Day in Numbers
    text_c(512, 134, 'THE DAY IN NUMBERS', 1, RED)
    nums = [
        ('63', 'PARDONS', 'ISSUED'), ('25', 'KILLED IN', 'UKRAINE'),
        ('5.5', 'QUAKE', 'MAGNITUDE'), ('$2.8BN', 'UN APPEAL', 'HUNGER'),
        ('181,000', 'US JOBLESS', 'CLAIMS'), ('100+', 'DEAD IN', 'BOAT TRAGEDY'),
        ('122', 'BODIES', 'IN PROBE'), ('17', 'APP STORE', 'WINNERS'),
        ('42', 'PLAYERS IN', 'FIFA LETTER'), ('$1M', 'RIEMANN', 'PRIZE'),
    ]
    for i in range(10):
        cx = 16 + i * 99 + 48
        text_c(cx, 144, nums[i][0], 2, INK)
        text_c(cx, 162, nums[i][1], 1, GRAY)
        text_c(cx, 171, nums[i][2], 1, GRAY)
    # Heroes
    heroes = [
        ('WASHINGTON', 'SENATE GRILLS NVIDIA', 'CHIEF OVER CHINA CHIPS',
         "WARREN: TRUMP STAKE A 'HUGE CORRUPTION SCANDAL'", hero_senate),
        ('BEIJING', 'KIM ENDS FIRST STATE VISIT', 'TO CHINA AFTER XI TALKS',
         'KIM AND XI PLEDGE CLOSER TIES IN BEIJING', hero_beijing),
        ('KYIV', 'RUSSIAN STRIKES KILL 25', 'ACROSS UKRAINE',
         'MALL AND OPERA HOUSE HIT; GERMAN EMBASSY DAMAGED', hero_kyiv),
    ]
    for i in range(3):
        px = 16 + i * 334
        py = 190
        fill_rect(px, py, 322, 168, WHITE)
        for b in range(322):
            set_px(px + b, py, INK)
            set_px(px + b, py + 167, INK)
        for b in range(168):
            set_px(px, py + b, INK)
            set_px(px + 321, py + b, INK)
        heroes[i][4](px + 2, py + 2)
        draw_text(px + 8, py + 114, heroes[i][0], 1, RED)
        draw_text(px + 8, py + 126, heroes[i][1], 2, INK)
        draw_text(px + 8, py + 142, heroes[i][2], 2, INK)
        draw_text(px + 8, py + 158, heroes[i][3], 1, GRAY)
    # Grid of 12
    grid = [
        ('WORLD', 'UN: STRONGEST EL NINO', 'EVER RECORDED', scene_globe),
        ('WASHINGTON', 'TRUMP ISSUES 63 PARDONS,', 'INCLUDING JOE LOUIS', scene_pardon),
        ('OSLO', 'NORWAY OUSTS NOBEL PEACE', 'PRIZE COMMITTEE CHAIR', scene_nobel),
        ('ABU DHABI', 'UAE QUITS SUDAN QUAD OVER', 'PEACE APPROACH SPLIT', scene_sudan),
        ('NEW YORK', 'UN SEEKS $2.8BN TO FIGHT', 'HUNGER IN AFRICA', scene_aid),
        ('CORUM', '5.5 QUAKE STRIKES CORUM,', 'CENTRAL TURKEY', scene_quake),
        ('SENEGAL', '100+ DIE IN SENEGAL BOAT', 'TRAGEDY; FAMILIES MOURN', scene_boat),
        ('SAUDI ARABIA', 'HOUTHI ATTACK KILLS 4', 'SYRIAN OFFICERS IN SAUDI', scene_houthi),
        ('GENEVA', 'GUKESH DRAWS GAME 7 WITH', 'SINDAROV AT WORLD CHESS', scene_chess),
        ('CAPE TOWN', '122 BODIES FOUND IN CAPE', 'TOWN FUNERAL PROBE', scene_funeral),
        ('ARABIAN SEA', 'EU FORCE BOARDS SUSPECTED', "RUSSIAN 'SHADOW FLEET' SHIP", scene_tanker),
        ('BOLIVIA', 'BOLIVIA EX-ARMY CHIEF', 'GUILTY OF 2024 UPRISING', scene_court),
    ]
    for i in range(12):
        px = 16 + (i % 4) * 251
        py = 366 + (i // 4) * 102
        fill_rect(px, py, 239, 96, WHITE)
        for b in range(239):
            set_px(px + b, py, INK)
            set_px(px + b, py + 95, INK)
        for b in range(96):
            set_px(px, py + b, INK)
            set_px(px + 238, py + b, INK)
        grid[i][3](px + 2, py + 2)
        draw_text(px + 6, py + 54, grid[i][0], 1, RED)
        draw_text(px + 6, py + 64, grid[i][1], 1, INK)
        draw_text(px + 6, py + 73, grid[i][2], 1, INK)
    # World map + key
    text_c(328, 674, 'WHERE IT HAPPENED', 1, RED)
    fill_rect(16, 686, 624, 76, (186, 208, 226))
    land = (110, 150, 105)
    fill_rect(70, 692, 120, 26, land)
    fill_circle(90, 700, 16, land)
    fill_circle(170, 706, 18, land)
    fill_circle(180, 738, 14, land)
    fill_rect(168, 728, 24, 24, land)
    fill_circle(360, 700, 12, land)
    fill_rect(350, 694, 30, 14, land)
    fill_circle(380, 732, 16, land)
    fill_rect(368, 722, 26, 22, land)
    fill_rect(410, 692, 150, 24, land)
    fill_circle(540, 700, 18, land)
    fill_circle(470, 716, 14, land)
    fill_circle(560, 748, 10, land)
    fill_rect(548, 744, 26, 10, land)
    dots = [
        (180, 712, '1'), (545, 700, '2'), (395, 696, '3'), (352, 694, '4'),
        (455, 720, '5'), (415, 706, '6'), (340, 730, '7'), (378, 752, '8'),
        (368, 706, '9'), (178, 742, '10'),
    ]
    for dx, dy, n in dots:
        fill_circle(dx, dy, 6, RED)
        draw_text(dx, dy - 3, n, 1, WHITE, 'center')
    key1 = ['1 WASHINGTON', '2 BEIJING', '3 KYIV', '4 OSLO', '5 ABU DHABI']
    key2 = ['6 CORUM, TURKEY', '7 SENEGAL', '8 CAPE TOWN', '9 GENEVA', '10 LA PAZ, BOLIVIA']
    for i in range(5):
        draw_text(656, 690 + i * 14, key1[i], 1, INK)
        draw_text(836, 690 + i * 14, key2[i], 1, INK)
    # Around the Day
    text_c(512, 770, 'AROUND THE DAY \u2014 THE DAY ROLLS WESTWARD', 1, RED)
    zones = [
        ('ASIA-PACIFIC', 'KIM ENDS CHINA VISIT', 'EL NINO DECLARED'),
        ('SOUTH ASIA', 'RBI DECISION DAY', 'SEBI TIGHTENS RULES'),
        ('EUROPE', 'KYIV STRIKES KILL 25', 'NOBEL CHAIR OUSTED'),
        ('AFRICA & MIDEAST', 'SENEGAL BOAT TRAGEDY', 'UAE QUITS SUDAN QUAD'),
        ('AMERICAS', 'SENATE GRILLS HUANG', '63 PARDONS ISSUED'),
    ]
    for i in range(5):
        zx = 16 + i * 196
        if i > 0:
            vline(zx - 4, 782, 54, LIGHT)
        draw_text(zx, 784, zones[i][0], 1, RED)
        draw_text(zx, 796, zones[i][1], 1, INK)
        draw_text(zx, 805, zones[i][2], 1, INK)
    # Also on Friday
    text_c(512, 842, 'ALSO ON FRIDAY', 1, RED)
    also = [
        'RBI TO ANNOUNCE ITS MONETARY POLICY DECISION TODAY',
        'SPICEJET OPERATES ZERO FLIGHTS AS DGCA CUTS SCHEDULE TO 20 DAILY',
        'APPLE NAMES 17 APPS AND GAMES AS 2026 APP STORE AWARD WINNERS',
        'US JOBLESS CLAIMS FALL TO 181,000; CONTINUING CLAIMS RISE TO 1.73M',
        'SEBI TIGHTENS DISASTER RECOVERY NORMS FOR STOCK EXCHANGES',
        "JAISHANKAR MEETS ANTHROPIC'S TINO CUELLAR ON TECH COLLABORATION",
        'INDIA GIFTS 11 TONNES OF MEDICINES TO LEBANON',
        'QUAD CONDEMNS CROSS-BORDER TERRORISM AT ITS CANBERRA MEETING',
        'GUNDOGAN AND FLAMINI LEAD 42 PLAYERS IN LETTER TO FIFA',
        'NEPAL DEATH TOLL JUMPS TO 5,366 IN THE AUGUST FLOOD',
        'GERMAN CAR MARKET BOOMS FOR EVS: PURE EVS PASS HYBRIDS',
        'AI-ASSISTED PROOF OF RIEMANN HYPOTHESIS REPORTED; $1M PRIZE WEIGHED',
        'UK: NEW ASYLUM RULES COULD COST TAXPAYERS NEARLY 1BN',
        'SOUTH KOREA LAUNCHES EV PLAN: 2 MILLION UNITS BY 2030',
        "INDONESIA'S KPK MARKS WORLD ANTI-CORRUPTION DAY IN FIVE PROVINCES",
        'CHI MCBRIDE, HAWAII FIVE-0 ACTOR, DIES AGED 65',
        'FORT HOOD ATTACKER NIDAL HASAN SET FOR EXECUTION ON SATURDAY',
        'CALIFORNIA STORM: WHAT VIDEO IS REAL AND WHAT IS FAKE',
        'CHINA CRACKS DOWN ON MICRODRAMA TROPES AS INDUSTRY BOOMS',
        "GRACE TAME CALLS MURDOCH NEPHEW RESIGNATION 'VINDICATION'",
        "CANADA'S CARNEY ABANDONS 2030 CLIMATE TARGET",
        'CHINA SEEKS TO REGULATE RELATIONSHIPS BETWEEN HUMANS AND ROBOTS',
        'US CONSIDERS NEW ARCTIC STRATEGY PUSHING ALLIES ON SECURITY SPENDING',
        "PARAGUAY'S EX-FIRST LADY CHARGED WITH MONEY LAUNDERING",
        'DUKE AND DUCHESS OF SUSSEX DENIED EXTRA POLICE PROTECTION AGAIN',
        'LAMINE YAMAL OUT FOR A MONTH WITH HAMSTRING INJURY',
        'DOJ DROPS MINNESOTA ICE PROTESTER CASES POSTED BY PAM BONDI',
        'OSCARS TO TAKE PAY CUT TO MOVE TO YOUTUBE FROM DISNEY',
        'BOTSWANA INVESTIGATES DEATHS OF OVER 40 ELEPHANTS',
        "SWEDEN'S PM KRISTERSSON SIGNALS PARTNERSHIP WITH INDIA",
        'ADB APPROVES $350M EDUCATION PACKAGE FOR BANGLADESH',
        'NEPAL LAUNCHES KATHMANDU VALLEY VISION 2040',
        'ISRAELI COALITION TALKS: MPS MEET EISENKOT AFTER BENNETT VETO BID',
        'HEAVY WINTER RAIN FLOODS DISPLACEMENT CAMPS IN GAZA',
    ]
    for i in range(34):
        col = 0 if i < 17 else 1
        row = i % 17
        lx = 16 if col == 0 else 528
        ly = 854 + row * 8
        draw_text(lx, ly, str(i + 1) + '.', 1, RED)
        draw_text(lx + 22, ly, also[i], 1, INK)
    # Footer
    fill_rect(16, 994, 992, 1, INK)
    text_c(512, 998, 'SOURCES: REUTERS, AP, AFP, BBC, AL JAZEERA, BLOOMBERG, STRAITS TIMES, PINA', 1, INK)
    text_c(512, 1007, "DATE CHECK: KIM'S ARRIVAL, BUFFETT'S DEATH AND LOK SABHA BILL WERE 3 DEC; SPACE-WEAPON TEST 1 DEC; GAIA 2 DEC; REAL MADRID 2 DEC.", 1, GRAY)
    text_c(512, 1016, 'EVERY STORY HAPPENED, OR WAS FIRST REPORTED, ON FRIDAY 4 DECEMBER 2026.', 1, INK)


def main():
    draw_page()
    data = png_bytes()
    validate_png(data)
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR') or 'out'
    os.makedirs(out_dir, exist_ok=True)
    # Single direct write to the final name. No staging, temp, hidden or
    # dot-named file is ever created in the output directory.
    target = os.path.join(out_dir, 'entry.png')
    with open(target, 'wb') as f:
        f.write(data)
    print('entry.png', len(data), 'bytes')
    print('sha256', hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print('ERROR:', exc, file=sys.stderr)
        sys.exit(1)
