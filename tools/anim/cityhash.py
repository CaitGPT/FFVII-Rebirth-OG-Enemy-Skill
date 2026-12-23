"""CityHash64 (v1.1), as Unreal uses it for package ids and name hashes."""
import struct
M = 2**64 - 1; K0, K1, K2 = 0xc3a5c85c97cb3127, 0xb492b66fbe98f273, 0x9ae16a3b2f90404f
f8 = lambda s, i=0: struct.unpack_from('<Q', s, i)[0]; f4 = lambda s, i=0: struct.unpack_from('<I', s, i)[0]
rot = lambda v, n: ((v >> n) | (v << (64 - n))) & M if n else v
mix = lambda v: v ^ (v >> 47)
swap = lambda v: int.from_bytes(v.to_bytes(8, 'little'), 'big')
def h16(u, v, m=0x9ddfea08eb382d69): a = ((u ^ v) * m) & M; a ^= a >> 47; b = ((v ^ a) * m) & M; b ^= b >> 47; return (b * m) & M
def weak(w, x, y, z, a, b): a = (a + w) & M; b = rot((b + a + z) & M, 21); c = a; a = (a + x + y) & M; b = (b + rot(a, 44)) & M; return (a + z) & M, (b + c) & M
def weaks(s, i, a, b): return weak(f8(s, i), f8(s, i + 8), f8(s, i + 16), f8(s, i + 24), a, b)
def cityhash64(s):
    n = len(s)
    if n <= 16:
        if n >= 8: m = (K2 + n * 2) & M; a = (f8(s) + K2) & M; b = f8(s, n - 8); return h16((rot(b, 37) * m + a) & M, ((rot(a, 25) + b) * m) & M, m)
        if n >= 4: m = (K2 + n * 2) & M; return h16((n + (f4(s) << 3)) & M, f4(s, n - 4), m)
        if n: y = s[0] + (s[n >> 1] << 8); z = n + (s[n - 1] << 2); return (mix((y * K2 & M) ^ (z * K0 & M)) * K2) & M
        return K2
    if n <= 32: m = (K2 + n * 2) & M; a = f8(s) * K1 & M; b = f8(s, 8); c = f8(s, n - 8) * m & M; d = f8(s, n - 16) * K2 & M; return h16((rot((a + b) & M, 43) + rot(c, 30) + d) & M, (a + rot((b + K2) & M, 18) + c) & M, m)
    if n <= 64:
        m = (K2 + n * 2) & M; a = f8(s) * K2 & M; b = f8(s, 8); c = f8(s, n - 24); d = f8(s, n - 32); e = f8(s, 16) * K2 & M; f = f8(s, 24) * 9 & M; g = f8(s, n - 8); h = f8(s, n - 16) * m & M
        u = (rot((a + g) & M, 43) + (rot(b, 30) + c) * 9) & M; v = (((a + g) & M) ^ d) + f + 1 & M; w = (swap((u + v) * m & M) + h) & M; x = (rot((e + f) & M, 42) + c) & M; y = (swap((v + w) * m & M) + g) * m & M; z = (e + f + c) & M
        a = (swap(((x + z) * m + y) & M) + b) & M; b = mix(((z + a) * m + d + h) & M) * m & M; return (b + x) & M
    x = f8(s, n - 40); y = (f8(s, n - 16) + f8(s, n - 56)) & M; z = h16((f8(s, n - 48) + n) & M, f8(s, n - 24)); v = weaks(s, n - 64, n, z); w = weaks(s, n - 32, (y + K1) & M, x); x = (x * K1 + f8(s)) & M; i = 0; k = (n - 1) & ~63
    while k:
        x = rot((x + y + v[0] + f8(s, i + 8)) & M, 37) * K1 & M; y = rot((y + v[1] + f8(s, i + 48)) & M, 42) * K1 & M; x ^= w[1]; y = (y + v[0] + f8(s, i + 40)) & M; z = rot((z + w[0]) & M, 33) * K1 & M
        v = weaks(s, i, v[1] * K1 & M, (x + w[0]) & M); w = weaks(s, i + 32, (z + w[1]) & M, (y + f8(s, i + 16)) & M); z, x = x, z; i += 64; k -= 64
    return h16((h16(v[0], w[0]) + mix(y) * K1 + z) & M, (h16(v[1], w[1]) + x) & M)
