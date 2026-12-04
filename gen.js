'use strict';
// The Friday Meridian — front page of Friday 4 December 2026.
// Draws the whole 1024x1024 image with Node standard library only:
// a small 5x7 bitmap font, table-driven scene painters, and a hand-built
// PNG encoder (zlib via node:zlib, PNG chunks + CRC32 written by hand).
// Deterministic: no clock, no randomness, no network, no loaded images.
const fs = require('node:fs');
const crypto = require('node:crypto');

const W = 1024, H = 1024;
const PAPER = [246, 241, 227];
const INK = [22, 22, 22];
const RED = [176, 30, 36];
const BLUE = [31, 78, 121];
const GOLD = [176, 141, 47];
const GREEN = [46, 110, 64];
const TEAL = [30, 120, 110];
const PURPLE = [96, 70, 140];
const GRAY = [120, 116, 104];
const LIGHT = [226, 220, 205];
const SKY = [200, 214, 228];
const SKIN = [220, 180, 150];
const WOOD = [120, 80, 50];
const WHITE = [250, 248, 242];
const DARK = [40, 40, 55];

const buf = new Uint8Array(W * H * 3);
for (let i = 0; i < W * H; i++) { buf[i * 3] = PAPER[0]; buf[i * 3 + 1] = PAPER[1]; buf[i * 3 + 2] = PAPER[2]; }

function setPx(x, y, c) {
  if (x < 0 || y < 0 || x >= W || y >= H) return;
  const i = (y * W + x) * 3;
  buf[i] = c[0]; buf[i + 1] = c[1]; buf[i + 2] = c[2];
}
function fillRect(x, y, w, h, c) {
  for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) setPx(i, j, c);
}
function hline(x, y, w, c) { for (let i = x; i < x + w; i++) setPx(i, y, c); }
function vline(x, y, h, c) { for (let j = y; j < y + h; j++) setPx(x, j, c); }
function line(x0, y0, x1, y1, c) {
  let dx = Math.abs(x1 - x0), sx = x0 < x1 ? 1 : -1;
  let dy = -Math.abs(y1 - y0), sy = y0 < y1 ? 1 : -1;
  let err = dx + dy;
  for (;;) {
    setPx(x0, y0, c);
    if (x0 === x1 && y0 === y1) break;
    const e2 = 2 * err;
    if (e2 >= dy) { err += dy; x0 += sx; }
    if (e2 <= dx) { err += dx; y0 += sy; }
  }
}
function isqrt(n) {
  if (n <= 0) return 0;
  let x = n, y = Math.floor((x + 1) / 2);
  while (y < x) { x = y; y = Math.floor((x + Math.floor(n / x)) / 2); }
  return x;
}
function fillCircle(cx, cy, r, c) {
  for (let dy = -r; dy <= r; dy++) {
    const dx = isqrt(r * r - dy * dy);
    for (let x = cx - dx; x <= cx + dx; x++) setPx(x, cy + dy, c);
  }
}
function ring(cx, cy, rOuter, rInner, c) {
  for (let dy = -rOuter; dy <= rOuter; dy++) {
    for (let dx = -rOuter; dx <= rOuter; dx++) {
      const d2 = dx * dx + dy * dy;
      if (d2 <= rOuter * rOuter && d2 >= rInner * rInner) setPx(cx + dx, cy + dy, c);
    }
  }
}
function fillTri(ax, ay, bx, by, cx, cy, c) {
  const minX = Math.min(ax, bx, cx), maxX = Math.max(ax, bx, cx);
  const minY = Math.min(ay, by, cy), maxY = Math.max(ay, by, cy);
  for (let y = minY; y <= maxY; y++) {
    for (let x = minX; x <= maxX; x++) {
      const c0 = (x - ax) * (by - ay) - (y - ay) * (bx - ax);
      const c1 = (x - bx) * (cy - by) - (y - by) * (cx - bx);
      const c2 = (x - cx) * (ay - cy) - (y - cy) * (ax - cx);
      if ((c0 >= 0 && c1 >= 0 && c2 >= 0) || (c0 <= 0 && c1 <= 0 && c2 <= 0)) setPx(x, y, c);
    }
  }
}

// 5x7 bitmap font, designed for this entry. Each glyph is 7 rows; each row
// is a 5-bit number, bit 4 = leftmost pixel.
const FONT = {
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
  '#': [21, 21, 31, 21, 31, 21, 21], '\u2014': [0, 0, 0, 31, 0, 0, 0]
};
function textW(s, scale) {
  if (s.length === 0) return 0;
  return s.length * 6 * scale - scale;
}
function drawText(x, y, s, scale, c, align) {
  if (align === 'center') x = x - Math.floor(textW(s, scale) / 2);
  let cx = x;
  for (const ch of s) {
    const g = FONT[ch] || FONT[' '];
    for (let r = 0; r < 7; r++) {
      const row = g[r];
      for (let col = 0; col < 5; col++) {
        if ((row >> (4 - col)) & 1) fillRect(cx + col * scale, y + r * scale, scale, scale, c);
      }
    }
    cx += 6 * scale;
  }
}
function textC(cx, y, s, scale, c) { drawText(cx, y, s, scale, c, 'center'); }

// ---- PNG encoder: chunks + CRC32 built by hand, zlib for the IDAT ----
const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
    t[i] = c >>> 0;
  }
  return t;
})();
function crc32(data) {
  let c = 0xFFFFFFFF;
  for (let i = 0; i < data.length; i++) c = CRC_TABLE[(c ^ data[i]) & 0xFF] ^ (c >>> 8);
  return (c ^ 0xFFFFFFFF) >>> 0;
}
function be32(n) {
  const b = Buffer.alloc(4);
  b.writeUInt32BE(n >>> 0, 0);
  return b;
}
function chunk(type, data) {
  const tb = Buffer.from(type, 'ascii');
  const body = Buffer.concat([tb, data]);
  return Buffer.concat([be32(data.length), body, be32(crc32(body))]);
}
// ---- Deterministic DEFLATE (fixed Huffman + greedy LZ77) ----
// Node's zlib and Python's zlib disagree on some inputs, so both entry
// programs share this hand-written encoder: identical bytes by construction.
const LEN_BASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
const LEN_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DIST_BASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
const DIST_EXTRA = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
function deflateFixed(data) {
  const out = [];
  let bitbuf = 0, bitcnt = 0;
  function putBits(value, n) {
    bitbuf |= value << bitcnt; bitcnt += n;
    while (bitcnt >= 8) { out.push(bitbuf & 0xFF); bitbuf >>>= 8; bitcnt -= 8; }
  }
  function putCode(code, n) {
    for (let i = n - 1; i >= 0; i--) {
      bitbuf |= ((code >> i) & 1) << bitcnt; bitcnt++;
      if (bitcnt === 8) { out.push(bitbuf & 0xFF); bitbuf = 0; bitcnt = 0; }
    }
  }
  function litlenCode(sym) {
    if (sym < 144) return [0x30 + sym, 8];
    if (sym < 256) return [0x190 + (sym - 144), 9];
    if (sym < 280) return [sym - 256, 7];
    return [0xC0 + (sym - 280), 8];
  }
  function matchLen(pos, cand, maxLen) {
    let lo = 0, hi = maxLen;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (Buffer.compare(data.subarray(pos, pos + mid), data.subarray(cand, cand + mid)) === 0) lo = mid; else hi = mid - 1;
    }
    return lo;
  }
  putBits(3, 3); // BFINAL=1, BTYPE=01 (fixed Huffman)
  const n = data.length;
  const head = new Int32Array(32768).fill(-1);
  const prev = new Int32Array(n).fill(-1);
  function hash3(p) { return ((data[p] << 16) ^ (data[p + 1] << 8) ^ data[p + 2]) & 0x7FFF; }
  let pos = 0;
  while (pos < n) {
    let bestLen = 0, bestDist = 0;
    if (pos + 3 <= n) {
      const h = hash3(pos);
      let cand = head[h], chain = 0;
      while (cand !== -1 && chain < 32) {
        const dist = pos - cand;
        if (dist > 32768) break;
        if (data[cand] === data[pos]) {
          const l = matchLen(pos, cand, Math.min(258, n - pos));
          if (l > bestLen) { bestLen = l; bestDist = dist; if (l >= 258) break; }
        }
        cand = prev[cand]; chain++;
      }
      prev[pos] = head[h]; head[h] = pos;
    }
    if (bestLen >= 3) {
      let sym = 285, extra = 0, eb = 0;
      for (let i = 28; i >= 0; i--) { if (LEN_BASE[i] <= bestLen) { sym = 257 + i; extra = bestLen - LEN_BASE[i]; eb = LEN_EXTRA[i]; break; } }
      const cc = litlenCode(sym); putCode(cc[0], cc[1]); putBits(extra, eb);
      let dsym = 0, dextra = 0, deb = 0;
      for (let i = 29; i >= 0; i--) { if (DIST_BASE[i] <= bestDist) { dsym = i; dextra = bestDist - DIST_BASE[i]; deb = DIST_EXTRA[i]; break; } }
      putCode(dsym, 5); putBits(dextra, deb);
      for (let k = 1; k < bestLen; k++) {
        if (pos + k + 3 <= n) { const h2 = hash3(pos + k); prev[pos + k] = head[h2]; head[h2] = pos + k; }
      }
      pos += bestLen;
    } else {
      const cc = litlenCode(data[pos]); putCode(cc[0], cc[1]);
      pos++;
    }
  }
  const end = litlenCode(256); putCode(end[0], end[1]);
  if (bitcnt > 0) { out.push(bitbuf & 0xFF); bitbuf = 0; bitcnt = 0; }
  return Buffer.from(out);
}
function adler32(data) {
  let a = 1, b = 0;
  for (let i = 0; i < data.length; i++) { a = (a + data[i]) % 65521; b = (b + a) % 65521; }
  return ((b << 16) | a) >>> 0;
}
function zlibWrap(raw) {
  const def = deflateFixed(raw);
  const out = Buffer.alloc(2 + def.length + 4);
  out[0] = 0x78; out[1] = 0xDA;
  def.copy(out, 2);
  out.writeUInt32BE(adler32(raw), 2 + def.length);
  return out;
}
function pngBytes() {
  const raw = Buffer.alloc(H * (1 + W * 3));
  for (let y = 0; y < H; y++) {
    raw[y * (1 + W * 3)] = 0;
    Buffer.from(buf.buffer, y * W * 3, W * 3).copy(raw, y * (1 + W * 3) + 1);
  }
  const comp = zlibWrap(raw);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(W, 0); ihdr.writeUInt32BE(H, 4);
  ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  return Buffer.concat([sig, chunk('IHDR', ihdr), chunk('IDAT', comp), chunk('IEND', Buffer.alloc(0))]);
}

// ---- Scenes ----
function heroSenate(px, py) {
  fillRect(px, py, 322, 108, [214, 222, 230]);
  fillRect(px, py, 322, 40, [180, 190, 200]);
  // US flag on the wall
  vline(px + 14, py + 8, 34, INK);
  for (let s = 0; s < 7; s++) fillRect(px + 18, py + 8 + s * 4, 52, 4, s % 2 === 0 ? RED : WHITE);
  fillRect(px + 18, py + 8, 22, 14, BLUE);
  for (let i = 0; i < 6; i++) setPx(px + 22 + (i % 3) * 6, py + 11 + Math.floor(i / 3) * 5, WHITE);
  // senators' bench with five heads
  fillRect(px + 84, py + 16, 220, 24, WOOD);
  for (let i = 0; i < 5; i++) {
    const hx = px + 110 + i * 44;
    fillCircle(hx, py + 10, 6, SKIN);
    fillRect(hx - 8, py + 16, 16, 4, DARK);
  }
  // witness: suit, head, tie
  fillRect(px + 146, py + 52, 32, 20, [40, 40, 60]);
  fillCircle(px + 162, py + 44, 9, SKIN);
  fillRect(px + 154, py + 36, 16, 4, [30, 30, 30]);
  fillTri(px + 162, py + 54, px + 158, py + 62, px + 166, py + 62, RED);
  // table, nameplate, microphone, papers
  fillRect(px + 50, py + 72, 222, 20, WOOD);
  hline(px + 50, py + 72, 222, GOLD);
  fillRect(px + 140, py + 76, 44, 10, WHITE);
  drawText(px + 162, py + 77, 'HUANG', 1, INK, 'center');
  line(px + 190, py + 72, px + 186, py + 58, INK);
  fillCircle(px + 186, py + 57, 2, INK);
  fillRect(px + 70, py + 76, 24, 6, WHITE);
  fillRect(px + 230, py + 76, 24, 6, WHITE);
  fillRect(px + 252, py + 78, 6, 8, [180, 200, 220]);
}
function heroBeijing(px, py) {
  fillRect(px, py, 322, 108, [238, 222, 170]);
  // Great Hall: tiered gold roof, red hall, white columns
  fillRect(px + 40, py + 20, 242, 10, GOLD);
  fillTri(px + 20, py + 42, px + 40, py + 20, px + 40, py + 42, GOLD);
  fillTri(px + 302, py + 42, px + 282, py + 20, px + 282, py + 42, GOLD);
  fillRect(px + 20, py + 30, 282, 12, GOLD);
  fillRect(px + 30, py + 42, 262, 48, [150, 28, 28]);
  for (let i = 0; i < 12; i++) fillRect(px + 40 + i * 22, py + 46, 6, 40, [240, 235, 220]);
  fillRect(px + 146, py + 62, 30, 24, [90, 16, 16]);
  // flags: China left, North Korea right
  vline(px + 60, py + 6, 26, INK);
  fillRect(px + 64, py + 6, 26, 15, RED);
  fillCircle(px + 70, py + 12, 2, GOLD);
  setPx(px + 78, py + 9, GOLD); setPx(px + 80, py + 13, GOLD); setPx(px + 76, py + 16, GOLD);
  vline(px + 250, py + 6, 26, INK);
  fillRect(px + 254, py + 6, 26, 15, BLUE);
  fillRect(px + 254, py + 9, 26, 3, WHITE);
  fillRect(px + 254, py + 12, 26, 3, RED);
  // armoured train along the bottom
  fillRect(px + 16, py + 92, 90, 16, [30, 90, 50]);
  fillRect(px + 22, py + 96, 12, 6, WHITE);
  fillRect(px + 40, py + 96, 12, 6, WHITE);
  fillRect(px + 58, py + 96, 12, 6, WHITE);
  fillRect(px + 112, py + 94, 90, 14, [40, 110, 60]);
  fillRect(px + 120, py + 97, 14, 5, WHITE);
  fillRect(px + 140, py + 97, 14, 5, WHITE);
  fillRect(px + 160, py + 97, 14, 5, WHITE);
  fillRect(px + 208, py + 94, 90, 14, [40, 110, 60]);
  fillRect(px + 216, py + 97, 14, 5, WHITE);
  fillRect(px + 236, py + 97, 14, 5, WHITE);
  fillRect(px + 256, py + 97, 14, 5, WHITE);
  for (const wx of [30, 60, 90, 130, 180, 230, 280]) fillCircle(px + wx, py + 108, 3, INK);
}
function heroKyiv(px, py) {
  fillRect(px, py, 322, 62, [224, 150, 90]);
  fillRect(px, py + 62, 322, 46, [140, 140, 160]);
  // smoke columns
  fillCircle(px + 80, py + 30, 10, [120, 120, 120]);
  fillCircle(px + 95, py + 18, 8, [130, 130, 130]);
  fillCircle(px + 110, py + 10, 6, [140, 140, 140]);
  // damaged tower block, jagged top
  fillRect(px + 20, py + 58, 50, 50, [60, 55, 60]);
  fillRect(px + 20, py + 46, 26, 12, [60, 55, 60]);
  fillRect(px + 52, py + 52, 18, 6, [60, 55, 60]);
  for (let i = 0; i < 4; i++) fillRect(px + 26 + i * 11, py + 64, 5, 7, [220, 200, 140]);
  // opera house with arched top
  fillRect(px + 130, py + 60, 80, 48, [200, 190, 170]);
  fillCircle(px + 170, py + 60, 20, [200, 190, 170]);
  for (let i = 0; i < 4; i++) fillRect(px + 140 + i * 18, py + 66, 5, 34, [120, 110, 95]);
  fillRect(px + 162, py + 88, 16, 20, [90, 70, 60]);
  // German embassy flag
  vline(px + 250, py + 30, 46, INK);
  fillRect(px + 254, py + 30, 28, 6, [0, 0, 0]);
  fillRect(px + 254, py + 36, 28, 6, RED);
  fillRect(px + 254, py + 42, 28, 6, GOLD);
  fillRect(px + 250, py + 76, 36, 32, [90, 85, 90]);
  // fire glow and rubble
  fillCircle(px + 45, py + 96, 9, [240, 120, 30]);
  fillCircle(px + 45, py + 96, 4, [250, 210, 60]);
  fillRect(px + 90, py + 102, 14, 6, [70, 65, 70]);
  fillRect(px + 110, py + 104, 10, 4, [70, 65, 70]);
  fillRect(px + 220, py + 102, 16, 6, [70, 65, 70]);
}

// Grid cell scenes (area x, y, 235 x 48)
function sceneGlobe(x, y) {
  fillRect(x, y, 235, 48, SKY);
  fillCircle(x + 32, y + 24, 18, [40, 110, 180]);
  fillCircle(x + 26, y + 18, 5, [60, 160, 80]);
  fillCircle(x + 38, y + 30, 4, [60, 160, 80]);
  fillCircle(x + 34, y + 14, 3, [60, 160, 80]);
  line(x + 60, y + 8, x + 90, y + 40, RED);
  fillTri(x + 90, y + 40, x + 80, y + 38, x + 88, y + 30, RED);
  fillCircle(x + 200, y + 12, 8, [240, 180, 60]);
  drawText(x + 120, y + 34, 'EL NINO', 1, RED);
}
function scenePardon(x, y) {
  fillRect(x, y, 235, 48, LIGHT);
  fillRect(x + 8, y + 6, 40, 36, WHITE);
  hline(x + 12, y + 12, 32, INK); hline(x + 12, y + 18, 32, INK); hline(x + 12, y + 24, 20, INK);
  line(x + 12, y + 34, x + 20, y + 31, INK); line(x + 20, y + 31, x + 28, y + 35, INK);
  fillCircle(x + 60, y + 32, 8, RED);
  fillTri(x + 56, y + 38, x + 64, y + 38, x + 60, y + 46, GOLD);
  drawText(x + 90, y + 18, '63', 2, RED);
}
function sceneNobel(x, y) {
  fillRect(x, y, 235, 48, LIGHT);
  fillRect(x + 22, y + 2, 8, 14, RED);
  fillRect(x + 32, y + 2, 8, 14, BLUE);
  fillCircle(x + 31, y + 30, 14, GOLD);
  fillCircle(x + 31, y + 30, 9, [212, 175, 55]);
  line(x + 31, y + 22, x + 31, y + 38, [140, 110, 30]);
  line(x + 24, y + 30, x + 38, y + 30, [140, 110, 30]);
  line(x + 26, y + 25, x + 36, y + 35, [140, 110, 30]);
  line(x + 36, y + 25, x + 26, y + 35, [140, 110, 30]);
  drawText(x + 60, y + 20, 'PEACE', 1, INK);
}
function sceneSudan(x, y) {
  fillRect(x, y, 235, 48, [230, 200, 140]);
  fillCircle(x + 205, y + 11, 8, [240, 180, 60]);
  fillTri(x, y + 48, x + 70, y + 28, x + 140, y + 48, [200, 165, 95]);
  fillTri(x + 90, y + 48, x + 160, y + 32, x + 235, y + 48, [210, 175, 105]);
  fillRect(x + 14, y + 8, 34, 24, [245, 235, 210]);
  line(x + 18, y + 12, x + 44, y + 12, INK); line(x + 18, y + 18, x + 44, y + 18, INK); line(x + 18, y + 24, x + 36, y + 24, INK);
  line(x + 52, y + 8, x + 62, y + 18, RED); line(x + 62, y + 8, x + 52, y + 18, RED);
}
function sceneAid(x, y) {
  fillRect(x, y, 235, 48, LIGHT);
  fillRect(x + 12, y + 22, 26, 20, [200, 180, 130]);
  fillCircle(x + 25, y + 22, 8, [200, 180, 130]);
  fillRect(x + 42, y + 22, 26, 20, [210, 190, 140]);
  fillCircle(x + 55, y + 22, 8, [210, 190, 140]);
  fillRect(x + 27, y + 8, 26, 20, [190, 170, 120]);
  fillCircle(x + 40, y + 8, 8, [190, 170, 120]);
  line(x + 90, y + 42, x + 90, y + 14, GREEN);
  line(x + 84, y + 20, x + 90, y + 14, GREEN); line(x + 96, y + 20, x + 90, y + 14, GREEN);
  fillCircle(x + 90, y + 12, 3, GOLD);
  fillRect(x + 110, y + 14, 40, 20, BLUE);
  drawText(x + 130, y + 20, 'UN', 1, WHITE, 'center');
}
function sceneQuake(x, y) {
  fillRect(x, y, 235, 48, LIGHT);
  fillRect(x + 8, y + 8, 76, 32, WHITE);
  line(x + 12, y + 24, x + 24, y + 24, INK);
  line(x + 24, y + 24, x + 30, y + 14, INK);
  line(x + 30, y + 14, x + 36, y + 34, INK);
  line(x + 36, y + 34, x + 44, y + 18, INK);
  line(x + 44, y + 18, x + 52, y + 28, INK);
  line(x + 52, y + 28, x + 66, y + 24, INK);
  line(x + 66, y + 24, x + 80, y + 24, INK);
  line(x + 100, y + 8, x + 112, y + 20, RED);
  line(x + 112, y + 20, x + 106, y + 32, RED);
  line(x + 106, y + 32, x + 118, y + 42, RED);
  fillRect(x + 140, y + 18, 34, 24, [150, 140, 130]);
  fillRect(x + 148, y + 24, 6, 8, INK);
  fillRect(x + 160, y + 24, 6, 8, INK);
}
function sceneBoat(x, y) {
  fillRect(x, y, 235, 48, SKY);
  fillRect(x, y + 26, 235, 22, [40, 110, 180]);
  hline(x + 10, y + 30, 60, WHITE); hline(x + 90, y + 34, 70, WHITE); hline(x + 170, y + 30, 50, WHITE);
  line(x + 40, y + 26, x + 40, y + 8, INK);
  fillTri(x + 42, y + 10, x + 42, y + 22, x + 58, y + 22, RED);
  fillTri(x + 18, y + 24, x + 66, y + 24, x + 58, y + 34, [120, 80, 50]);
  fillTri(x + 18, y + 24, x + 58, y + 34, x + 26, y + 34, [120, 80, 50]);
  ring(x + 200, y + 20, 10, 6, [240, 120, 30]);
  drawText(x + 120, y + 36, '100+', 2, WHITE);
}
function sceneHouthi(x, y) {
  fillRect(x, y, 235, 48, [30, 35, 50]);
  fillRect(x + 16, y + 30, 120, 10, [120, 125, 130]);
  fillRect(x + 60, y + 20, 6, 10, [120, 125, 130]);
  line(x + 63, y + 20, x + 63, y + 10, [200, 200, 200]);
  fillRect(x + 30, y + 34, 10, 4, [220, 200, 140]);
  line(x + 170, y + 30, x + 196, y + 8, [240, 180, 60]);
  fillCircle(x + 198, y + 6, 5, [250, 210, 60]);
  line(x + 190, y + 16, x + 206, y + 16, [240, 120, 30]);
  line(x + 198, y + 2, x + 198, y + 18, [240, 120, 30]);
  fillCircle(x + 198, y + 6, 2, [255, 240, 180]);
  hline(x, y + 42, 235, [60, 80, 120]);
}
function sceneChess(x, y) {
  fillRect(x, y, 235, 48, LIGHT);
  for (let r = 0; r < 4; r++) for (let c = 0; c < 4; c++)
    fillRect(x + 12 + c * 10, y + 4 + r * 10, 10, 10, (r + c) % 2 === 0 ? WHITE : INK);
  fillCircle(x + 27, y + 19, 5, WHITE);
  fillRect(x + 22, y + 24, 10, 4, WHITE);
  fillCircle(x + 67, y + 29, 5, INK);
  fillRect(x + 62, y + 34, 10, 4, INK);
  drawText(x + 90, y + 16, 'GAME 7', 1, INK);
  drawText(x + 90, y + 28, 'DRAW', 1, INK);
}
function sceneFuneral(x, y) {
  fillRect(x, y, 235, 48, SKY);
  fillRect(x + 8, y + 10, 90, 14, [120, 130, 140]);
  fillTri(x + 8, y + 24, x + 30, y + 10, x + 30, y + 24, [120, 130, 140]);
  fillTri(x + 98, y + 24, x + 76, y + 10, x + 76, y + 24, [120, 130, 140]);
  fillRect(x + 120, y + 16, 90, 26, [150, 140, 130]);
  fillRect(x + 126, y + 20, 78, 8, WHITE);
  drawText(x + 165, y + 21, 'PARLOUR', 1, INK, 'center');
  fillRect(x + 158, y + 32, 12, 10, [90, 70, 60]);
  fillRect(x + 130, y + 32, 8, 6, INK);
  fillRect(x + 192, y + 32, 8, 6, INK);
  drawText(x + 208, y + 30, '122', 1, RED);
}
function sceneTanker(x, y) {
  fillRect(x, y, 235, 48, SKY);
  fillRect(x, y + 28, 235, 20, [40, 110, 180]);
  fillRect(x + 10, y + 24, 170, 10, [50, 50, 55]);
  fillRect(x + 20, y + 12, 22, 12, RED);
  fillRect(x + 44, y + 12, 22, 12, BLUE);
  fillRect(x + 66, y + 12, 22, 12, GOLD);
  fillRect(x + 88, y + 12, 22, 12, GREEN);
  fillRect(x + 150, y + 16, 4, 8, [200, 200, 200]);
  fillRect(x + 196, y + 6, 28, 18, BLUE);
  for (let i = 0; i < 8; i++) {
    const a = i * 0.785398;
    setPx(x + 210 + Math.round(9 * Math.cos(a)), y + 15 + Math.round(6 * Math.sin(a)), GOLD);
  }
}
function sceneCourt(x, y) {
  fillRect(x, y, 235, 48, LIGHT);
  fillTri(x + 20, y + 8, x + 110, y + 8, x + 65, y + 26, [150, 140, 130]);
  fillRect(x + 34, y + 26, 8, 14, WHITE);
  fillRect(x + 61, y + 26, 8, 14, WHITE);
  fillRect(x + 88, y + 26, 8, 14, WHITE);
  fillRect(x + 20, y + 40, 90, 3, [120, 110, 95]);
  fillRect(x + 16, y + 43, 98, 3, [120, 110, 95]);
  vline(x + 180, y + 6, 36, INK);
  fillRect(x + 184, y + 6, 24, 6, RED);
  fillRect(x + 184, y + 12, 24, 6, GOLD);
  fillRect(x + 184, y + 18, 24, 6, GREEN);
  drawText(x + 150, y + 30, 'GUILTY', 1, RED);
}

// ---- Page layout ----
function drawPage() {
  // Masthead
  textC(512, 8, 'THE FRIDAY MERIDIAN', 6, INK);
  textC(512, 56, 'FRIDAY, 4 DECEMBER 2026', 3, RED);
  fillRect(16, 82, 992, 2, INK);
  fillRect(16, 85, 992, 1, INK);
  // Count line + region bar
  textC(512, 90, '43 STORIES \u2022 6 CONTINENTS \u2022 ONE DAY', 2, INK);
  textC(512, 110, 'ASIA 10 \u2022 EUROPE 8 \u2022 MIDDLE EAST 4 \u2022 AFRICA 5 \u2022 AMERICAS 9 \u2022 OCEANIA 1 \u2022 WORLD 6', 1, INK);
  const segCounts = [10, 8, 4, 5, 9, 1, 6];
  const segColors = [RED, BLUE, GOLD, GREEN, TEAL, PURPLE, GRAY];
  let cum = 0;
  for (let i = 0; i < 7; i++) {
    const x0 = 32 + Math.round(cum * 960 / 43);
    cum += segCounts[i];
    const x1 = 32 + Math.round(cum * 960 / 43);
    fillRect(x0, 120, x1 - x0, 9, segColors[i]);
  }
  // Day in Numbers
  textC(512, 134, 'THE DAY IN NUMBERS', 1, RED);
  const nums = [
    ['63', 'PARDONS', 'ISSUED'], ['25', 'KILLED IN', 'UKRAINE'],
    ['5.5', 'QUAKE', 'MAGNITUDE'], ['$2.8BN', 'UN APPEAL', 'HUNGER'],
    ['181,000', 'US JOBLESS', 'CLAIMS'], ['100+', 'DEAD IN', 'BOAT TRAGEDY'],
    ['122', 'BODIES', 'IN PROBE'], ['17', 'APP STORE', 'WINNERS'],
    ['42', 'PLAYERS IN', 'FIFA LETTER'], ['$1M', 'RIEMANN', 'PRIZE']
  ];
  for (let i = 0; i < 10; i++) {
    const cx = 16 + i * 99 + 48;
    textC(cx, 144, nums[i][0], 2, INK);
    textC(cx, 162, nums[i][1], 1, GRAY);
    textC(cx, 171, nums[i][2], 1, GRAY);
  }
  // Heroes
  const heroes = [
    { kicker: 'WASHINGTON', h1: 'SENATE GRILLS NVIDIA', h2: 'CHIEF OVER CHINA CHIPS', sub: "WARREN: TRUMP STAKE A 'HUGE CORRUPTION SCANDAL'", draw: heroSenate },
    { kicker: 'BEIJING', h1: 'KIM ENDS FIRST STATE VISIT', h2: 'TO CHINA AFTER XI TALKS', sub: 'KIM AND XI PLEDGE CLOSER TIES IN BEIJING', draw: heroBeijing },
    { kicker: 'KYIV', h1: 'RUSSIAN STRIKES KILL 25', h2: 'ACROSS UKRAINE', sub: 'MALL AND OPERA HOUSE HIT; GERMAN EMBASSY DAMAGED', draw: heroKyiv }
  ];
  for (let i = 0; i < 3; i++) {
    const px = 16 + i * 334, py = 190;
    fillRect(px, py, 322, 168, WHITE);
    for (let b = 0; b < 322; b++) { setPx(px + b, py, INK); setPx(px + b, py + 167, INK); }
    for (let b = 0; b < 168; b++) { setPx(px, py + b, INK); setPx(px + 321, py + b, INK); }
    heroes[i].draw(px + 2, py + 2);
    drawText(px + 8, py + 114, heroes[i].kicker, 1, RED);
    drawText(px + 8, py + 126, heroes[i].h1, 2, INK);
    drawText(px + 8, py + 142, heroes[i].h2, 2, INK);
    drawText(px + 8, py + 158, heroes[i].sub, 1, GRAY);
  }
  // Grid of 12
  const grid = [
    { tag: 'WORLD', h1: 'UN: STRONGEST EL NINO', h2: 'EVER RECORDED', draw: sceneGlobe },
    { tag: 'WASHINGTON', h1: 'TRUMP ISSUES 63 PARDONS,', h2: 'INCLUDING JOE LOUIS', draw: scenePardon },
    { tag: 'OSLO', h1: 'NORWAY OUSTS NOBEL PEACE', h2: 'PRIZE COMMITTEE CHAIR', draw: sceneNobel },
    { tag: 'ABU DHABI', h1: 'UAE QUITS SUDAN QUAD OVER', h2: 'PEACE APPROACH SPLIT', draw: sceneSudan },
    { tag: 'NEW YORK', h1: 'UN SEEKS $2.8BN TO FIGHT', h2: 'HUNGER IN AFRICA', draw: sceneAid },
    { tag: 'CORUM', h1: '5.5 QUAKE STRIKES CORUM,', h2: 'CENTRAL TURKEY', draw: sceneQuake },
    { tag: 'SENEGAL', h1: '100+ DIE IN SENEGAL BOAT', h2: 'TRAGEDY; FAMILIES MOURN', draw: sceneBoat },
    { tag: 'SAUDI ARABIA', h1: 'HOUTHI ATTACK KILLS 4', h2: 'SYRIAN OFFICERS IN SAUDI', draw: sceneHouthi },
    { tag: 'GENEVA', h1: 'GUKESH DRAWS GAME 7 WITH', h2: 'SINDAROV AT WORLD CHESS', draw: sceneChess },
    { tag: 'CAPE TOWN', h1: '122 BODIES FOUND IN CAPE', h2: 'TOWN FUNERAL PROBE', draw: sceneFuneral },
    { tag: 'ARABIAN SEA', h1: 'EU FORCE BOARDS SUSPECTED', h2: "RUSSIAN 'SHADOW FLEET' SHIP", draw: sceneTanker },
    { tag: 'BOLIVIA', h1: 'BOLIVIA EX-ARMY CHIEF', h2: 'GUILTY OF 2024 UPRISING', draw: sceneCourt }
  ];
  for (let i = 0; i < 12; i++) {
    const px = 16 + (i % 4) * 251, py = 366 + Math.floor(i / 4) * 102;
    fillRect(px, py, 239, 96, WHITE);
    for (let b = 0; b < 239; b++) { setPx(px + b, py, INK); setPx(px + b, py + 95, INK); }
    for (let b = 0; b < 96; b++) { setPx(px, py + b, INK); setPx(px + 238, py + b, INK); }
    grid[i].draw(px + 2, py + 2);
    drawText(px + 6, py + 54, grid[i].tag, 1, RED);
    drawText(px + 6, py + 64, grid[i].h1, 1, INK);
    drawText(px + 6, py + 73, grid[i].h2, 1, INK);
  }
  // World map + key
  textC(328, 674, 'WHERE IT HAPPENED', 1, RED);
  fillRect(16, 686, 624, 76, [186, 208, 226]);
  const land = [110, 150, 105];
  fillRect(70, 692, 120, 26, land); fillCircle(90, 700, 16, land); fillCircle(170, 706, 18, land);
  fillCircle(180, 738, 14, land); fillRect(168, 728, 24, 24, land);
  fillCircle(360, 700, 12, land); fillRect(350, 694, 30, 14, land);
  fillCircle(380, 732, 16, land); fillRect(368, 722, 26, 22, land);
  fillRect(410, 692, 150, 24, land); fillCircle(540, 700, 18, land); fillCircle(470, 716, 14, land);
  fillCircle(560, 748, 10, land); fillRect(548, 744, 26, 10, land);
  const dots = [
    [180, 712, '1'], [545, 700, '2'], [395, 696, '3'], [352, 694, '4'],
    [455, 720, '5'], [415, 706, '6'], [340, 730, '7'], [378, 752, '8'],
    [368, 706, '9'], [178, 742, '10']
  ];
  for (const [dx, dy, n] of dots) {
    fillCircle(dx, dy, 6, RED);
    drawText(dx, dy - 3, n, 1, WHITE, 'center');
  }
  const key1 = ['1 WASHINGTON', '2 BEIJING', '3 KYIV', '4 OSLO', '5 ABU DHABI'];
  const key2 = ['6 CORUM, TURKEY', '7 SENEGAL', '8 CAPE TOWN', '9 GENEVA', '10 LA PAZ, BOLIVIA'];
  for (let i = 0; i < 5; i++) {
    drawText(656, 690 + i * 14, key1[i], 1, INK);
    drawText(836, 690 + i * 14, key2[i], 1, INK);
  }
  // Around the Day
  textC(512, 770, 'AROUND THE DAY \u2014 THE DAY ROLLS WESTWARD', 1, RED);
  const zones = [
    ['ASIA-PACIFIC', 'KIM ENDS CHINA VISIT', 'EL NINO DECLARED'],
    ['SOUTH ASIA', 'RBI DECISION DAY', 'SEBI TIGHTENS RULES'],
    ['EUROPE', 'KYIV STRIKES KILL 25', 'NOBEL CHAIR OUSTED'],
    ['AFRICA & MIDEAST', 'SENEGAL BOAT TRAGEDY', 'UAE QUITS SUDAN QUAD'],
    ['AMERICAS', 'SENATE GRILLS HUANG', '63 PARDONS ISSUED']
  ];
  for (let i = 0; i < 5; i++) {
    const zx = 16 + i * 196;
    if (i > 0) vline(zx - 4, 782, 54, LIGHT);
    drawText(zx, 784, zones[i][0], 1, RED);
    drawText(zx, 796, zones[i][1], 1, INK);
    drawText(zx, 805, zones[i][2], 1, INK);
  }
  // Also on Friday
  textC(512, 842, 'ALSO ON FRIDAY', 1, RED);
  const also = [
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
    'HEAVY WINTER RAIN FLOODS DISPLACEMENT CAMPS IN GAZA'
  ];
  for (let i = 0; i < 34; i++) {
    const col = i < 17 ? 0 : 1;
    const row = i % 17;
    const lx = col === 0 ? 16 : 528;
    const ly = 854 + row * 8;
    drawText(lx, ly, String(i + 1) + '.', 1, RED);
    drawText(lx + 22, ly, also[i], 1, INK);
  }
  // Footer
  fillRect(16, 994, 992, 1, INK);
  textC(512, 998, 'SOURCES: REUTERS, AP, AFP, BBC, AL JAZEERA, BLOOMBERG, STRAITS TIMES, PINA', 1, INK);
  textC(512, 1007, "DATE CHECK: KIM'S ARRIVAL, BUFFETT'S DEATH AND LOK SABHA BILL WERE 3 DEC; SPACE-WEAPON TEST 1 DEC; GAIA 2 DEC; REAL MADRID 2 DEC.", 1, GRAY);
  textC(512, 1016, 'EVERY STORY HAPPENED, OR WAS FIRST REPORTED, ON FRIDAY 4 DECEMBER 2026.', 1, INK);
}

drawPage();
const png = pngBytes();
fs.writeFileSync('entry.png', png);
console.log('entry.png', png.length, 'bytes');
console.log('sha256', crypto.createHash('sha256').update(png).digest('hex'));
