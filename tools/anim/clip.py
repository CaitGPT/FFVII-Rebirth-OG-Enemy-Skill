"""Reads and rewrites the animation block of a Rebirth AnimSequence (legacy .uexp), with aclclip for the bone tracks.
python clip.py info <asset without extension> <Skeleton.bones.json>
The block's layout is UAnimSequence::Serialize in our UE source (memory-mapped branch)."""
import json, os, struct, subprocess, sys, tempfile
import numpy as np
from paths import ACLCLIP as ACL

class Clip:
    def __init__(self, path):
        self.path = path; b = self.data = open(path + '.uexp', 'rb').read()
        tag = bytes.fromhex('10ac10ac0500'); i = b.find(tag)
        assert i > 0 and b.find(tag, i + 1) < 0, 'expected exactly one ACL 1.3 clip'
        self.acl_at = i - 8; self.ptr = self.acl_at - 48                    # two 16-byte pointers, 8-byte codec hash, 8 bytes unused
        off, self.nbytes, mx = struct.unpack_from('<QII', b, self.ptr); assert off >> 1 == 48 and mx == self.nbytes, (off, mx)
        off2, self.ncurve, mx2 = struct.unpack_from('<QII', b, self.ptr + 16)
        pad = 0
        for pad in range(16):                                               # header: size u32, 65536 u32, 16 u16, pad u16, pad bytes
            h = self.ptr - 12 - pad
            if struct.unpack_from('<IHH', b, h + 4) == (65536, 16, pad): break
        else: raise ValueError('header not found')
        self.head = h; self.frozen, = struct.unpack_from('<I', b, h); self.guid = b[h - 16:h]
        self.curve = b[self.ptr + 16 + (off2 >> 1):][:self.ncurve] if self.ncurve else b''
        p = self.ptr + self.frozen; assert b[p:p + 12] == bytes(12); p += 12
        self.tail = p; self.strip = b[p:p + 2]; p += 2
        self.has, self.rawsize, n = struct.unpack_from('<IIi', b, p); p += 12
        self.tracks = list(struct.unpack_from(f'<{n}i', b, p)); p += 4 * n
        self.names_at = p; nc, = struct.unpack_from('<i', b, p); p += 4 
        self.curves = b[p:p + 8 * nc]; self.ncurves = nc; self.after = p + 8 * nc
        self.frames, = struct.unpack_from('<I', b, self.after)
    def acl(self): return self.data[self.acl_at:self.acl_at + self.nbytes]
    def decode(self):
        with tempfile.TemporaryDirectory() as d:
            a, o = os.path.join(d, 'a'), os.path.join(d, 'o'); open(a, 'wb').write(self.acl())
            r = subprocess.run([ACL, 'decode', a, o], capture_output=True, text=True); assert r.returncode == 0, r.stdout + r.stderr
            self.note = r.stdout.strip(); f = np.fromfile(o, '<f4'); t, n = np.fromfile(o, '<u4', 2)
        self.rate = float(f[2]); return f[3:].reshape(n, t, 10)

if __name__ == '__main__':
    c = Clip(sys.argv[2]); s = json.load(open(sys.argv[3])); k = c.decode()
    print(c.note); print('frames', c.frames, 'curve bytes', c.ncurve, 'curves', c.ncurves, 'rest', c.data[c.after:].hex(' '))
    for t, b in enumerate(c.tracks):
        q, p, z = k[:, t, :4], k[:, t, 4:7], k[:, t, 7:]
        d = 2 * np.degrees(np.arccos(np.clip(np.abs((q * q[0]).sum(1)), 0, 1))).max()
        print(f"{t:3d} {b:4d} {s[b]['name']:24s} parent {s[s[b]['parent']]['name'] if s[b]['parent'] >= 0 else '-':18s} turns {d:6.1f} deg  moves {np.ptp(p, 0).max():7.2f}  offset from ref {np.linalg.norm(p[0] - s[b]['t']):7.2f}  scale {z.min():.2f}..{z.max():.2f}")
