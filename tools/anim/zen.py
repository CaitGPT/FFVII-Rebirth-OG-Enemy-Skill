"""Rebirth's packed (UE 4.26 IoStore) packages: put retoc's to-zen output into the shape the game's own packages have.
retoc writes one load bundle per command, placeholder arcs and hashes for private exports; the game has one bundle, arcs 0 -> 0 and
no hash on private exports. verify: python zen.py <game chunk> <our chunk> compares them (the header size and export offsets may differ)."""
import struct, sys

def parse(x):
    name, src, flags, cooked, no, ns, ho, hs, imp, exp, bun, gr, gs, pad = struct.unpack_from('<QQII10i', x, 0); n = (bun - exp) // 72
    nh = (gr - bun) // 8 - 2 * n
    heads = [struct.unpack_from('<II', x, bun + 8 * i) for i in range(nh)]; ents = [struct.unpack_from('<II', x, bun + 8 * (nh + i)) for i in range(2 * n)]
    g, p = [], gr + 4
    for _ in range(struct.unpack_from('<i', x, gr)[0]):
        pid, na = struct.unpack_from('<Qi', x, p); p += 12; g.append((pid, [struct.unpack_from('<ii', x, p + 8 * i) for i in range(na)])); p += 8 * na
    ex = [list(struct.unpack_from('<QQIIQQQQQII', x, exp + i * 72)) for i in range(n)]
    return dict(head=(name, src, flags, cooked, no, ns, ho, hs, imp, exp, bun, gr, gs, pad), exports=ex, bundles=heads, entries=ents, graph=g, body=x[gr + gs:], pre=x[64:exp])
def fix(x):
    p = parse(x); h = list(p['head']); h[1] = h[0]; h[3] = -(-h[3] // 16) * 16; ents = p['entries']; at = h[3]
    for i, kind in ents:                                                       # data sits in the order the bundle serializes it
        if kind == 1: p['exports'][i][0] = at; at += p['exports'][i][1]
    assert at - h[3] == len(p['body']), (at - h[3], len(p['body']))
    for e in p['exports']:
        if not e[9] & 1: e[8] = 2**64 - 1                                      # not RF_Public
    exp = b''.join(struct.pack('<QQIIQQQQQII', *e) for e in p['exports']); bun = struct.pack('<II', 0, len(ents)) + b''.join(struct.pack('<II', *e) for e in ents)
    g = struct.pack('<i', len(p['graph'])) + b''.join(struct.pack('<Qiii', pid, 1, 0, 0) for pid, _ in sorted(p['graph'])); h[11] = h[10] + len(bun); g += bytes(-(h[11] + len(g)) % 16); h[12] = len(g)
    return struct.pack('<QQII10i', *h) + p['pre'] + exp + bun + g + p['body']

def names(x):
    """The name map: names and their hashes (the first hash slot is the algorithm's id)."""
    h = struct.unpack_from('<QQII10i', x, 0); at, end, o = h[4], h[4] + h[5], []
    while at < end:
        n, = struct.unpack_from('>H', x, at); at += 2; k = (n & 0x7fff) * (2 if n & 0x8000 else 1); o.append(x[at - 2:at + k]); at += k
    return o, x[h[6]:h[6] + h[7]]

def add_animation(x, name, clip, clip_id):
    """An EndAnimSet's packed file with one more entry, name -> the main export of the packed AnimSequence clip. Everything else stays as it is."""
    p, c = parse(x), parse(clip); h = list(p['head']); ns, hs = names(x); imports = x[h[8]:h[9]]; cn, ch = names(clip); raw = struct.pack('>H', len(name)) + name.encode()
    if raw not in ns: ns.append(raw); hs += ch[8 + 8 * cn.index(raw):][:8]
    main = next(e for e in c['exports'] if e[9] & 1); assert main[8] != 2**64 - 1; imports += struct.pack('<QQ', main[8], 2**64 - 1); idx = len(imports) // 8 - 1
    e, body = p['exports'][0], p['body']; assert len(p['exports']) == 1 and e[1] == len(body); at = 0
    while not struct.unpack_from('<H', body, at)[0] & 0x100: at += 2             # the property header's last word
    at += 2 + 8 + 4; n, = struct.unpack_from('<I', body, at); end = at + 4 + 12 * n; assert body[at - 4:at] == bytes(4) and len(body) - end in (4, 5) and body[-4:] == bytes(4), 'unexpected motion set layout'
    body = body[:at] + struct.pack('<I', n + 1) + body[at + 4:end] + struct.pack('<IIi', ns.index(raw), 0, -idx) + body[end:]; e[1] = len(body)
    blob = b''.join(ns); h[5] = len(blob); h[6] = -(-(64 + len(blob)) // 8) * 8; h[7] = len(hs); h[8] = h[6] + len(hs); h[9] = h[8] + len(imports); h[10] = h[9] + 72; h[11] = h[10] + (len(p['bundles']) + len(p['entries'])) * 8
    g = sorted(p['graph'] + [(clip_id, [(0, 0)])]); gb = struct.pack('<i', len(g)) + b''.join(struct.pack('<Qi', i, len(a)) + b''.join(struct.pack('<ii', *q) for q in a) for i, a in g); h[12] = len(gb)
    return struct.pack('<QQII10i', *h) + blob + bytes(h[6] - 64 - len(blob)) + hs + imports + struct.pack('<QQIIQQQQQII', *e) + b''.join(struct.pack('<II', *q) for q in p['bundles'] + p['entries']) + gb + body

def container_header(b):
    """{package id: [size, exports, bundles, load order, [imported ids]]} and the raw header fields. The size's top 4 bits are the exports' alignment."""
    cid, count, unk, names = struct.unpack_from('<QIII', b, 0); p = 20 + names; nh, = struct.unpack_from('<i', b, p); p += 4; algo = b[p:p + nh]; p += nh
    n, = struct.unpack_from('<i', b, p); p += 4; ids = struct.unpack_from(f'<{n}Q', b, p); p += 8 * n; size, = struct.unpack_from('<i', b, p); p += 4; out = {}
    for i, pid in enumerate(ids):
        s, ec, bc, lo, _, dn, do = struct.unpack_from('<QiiIIII', b, p + 32 * i); at = p + 32 * i + 24 + do; out[pid] = [s, ec, bc, lo, list(struct.unpack_from(f'<{dn}Q', b, at)) if dn else []]
    return out, dict(id=cid, count=count, unk=unk, names=names, algo=algo.hex(), tail=b[p + size:][:64].hex())

if __name__ == '__main__':
    a, b = (open(f, 'rb').read() for f in sys.argv[1:3]); b = fix(b); pa, pb = parse(a), parse(b); same = lambda k: pa[k] == pb[k]
    for e in pa['exports'] + pb['exports']: e[0] = 0
    print({k: same(k) for k in ('exports', 'bundles', 'entries', 'pre', 'body')}, 'graph (as a set):', sorted(map(str, pa['graph'])) == sorted(map(str, pb['graph'])), 'sizes', len(a), len(b), 'head', [(i, u, v) for i, (u, v) in enumerate(zip(pa['head'], pb['head'])) if u != v])
