//#MESHTASTIC
const pbVar = n => { n = BigInt(n); const o = []; do { let b = Number(n & 0x7Fn); n >>= 7n; if (n) b |= 0x80; o.push(b); } while (n); return o; };
const pbV = (f, v) => (v ? [...pbVar(f << 3), ...pbVar(v)] : []);
const pbF32 = (f, v) => [...pbVar((f << 3) | 5), v & 255, (v >>> 8) & 255, (v >>> 16) & 255, (v >>> 24) & 255];
const pbB = (f, b) => [...pbVar((f << 3) | 2), ...pbVar(b.length), ...b];
function toRadioWrite({ to, channel, mask, value, id }) {
  const hw = [...pbV(1, 1), ...pbV(2, mask), ...pbV(3, value)];
  const data = [...pbV(1, 2), ...pbB(2, hw)];
  return Uint8Array.from(pbB(1, [...pbF32(2, to), ...pbV(3, channel), ...pbB(4, data), ...pbF32(6, id), ...pbV(9, 3), ...pbV(10, 1)]));
}
const toHexStr = u => Array.from(u, b => b.toString(16).padStart(2, "0")).join("");
//#ENDMESHTASTIC
