"""Pack everything into one ~mods container Rebirth loads, new packages included (Junon Colosseum's recipe).
python pack.py <tables staging, or -> <work folder, emptied> <out folder> <container name>
From AnimWork: build/ (the clips and the ability resources as .uasset/.uexp, make_clip.py and make_set.py) and vanilla/ (game_files.py).
tables: DataBuilder's output, already packed files. Writes <name>.pak/.utoc/.ucas."""
import glob, hashlib, json, os, shutil, struct, subprocess, sys
from zen import add_animation, container_header, fix, names, parse
from cityhash import cityhash64
from paths import GAME, RETOC as R, WORK
CLIPS = ('B_AtkGoblinPunch01', 'B_AtkGiDoom01', 'B_AtkRouletteSmile01', 'B_AtkRouletteScowl01', 'B_AtkFrogTune01', 'B_AtkIncinerate01', 'B_AtkTrine01', 'B_AtkBeta01', 'B_AtkSaturation01')   # make_clip.py's MOVES
def run(*a): r = subprocess.run([R, *a], capture_output=True, text=True); assert r.returncode == 0, r.stdout + r.stderr; return r.stdout
idof = lambda chunk: int.from_bytes(bytes.fromhex(chunk[:16]), 'little'); chunkof = lambda i, kind=2: i.to_bytes(8, 'little').hex() + '000000%02x' % kind

def main(tables, w, out, name):
    build, sets, headers = WORK + '/build', WORK + '/vanilla/sets', WORK + '/vanilla/headers'; shutil.rmtree(w, ignore_errors=True); os.makedirs(w); os.makedirs(out, exist_ok=True); stage = w + '/legacy'; clips = [f for f in glob.glob(build + '/End/**/*.uasset', recursive=True) if not f.endswith('Battle00.uasset')]
    for f in clips:
        for x in ('.uasset', '.uexp'): t = os.path.join(stage, os.path.relpath(f[:-7] + x, build)); os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copy(f[:-7] + x, t)
    run('to-zen', '--version', 'UE4_26', stage, w + '/z.utoc'); run('unpack-raw', w + '/z.utoc', w + '/z'); paths = json.load(open(w + '/z/manifest.json'))['chunk_paths']; data = {c: fix(open(f'{w}/z/chunks/{c}', 'rb').read()) for c in paths}; mine, info = container_header(open(glob.glob(w + '/z/chunks/*0000000a')[0], 'rb').read())
    vanilla = {}
    for f in glob.glob(headers + '/*.bin'): vanilla.update(container_header(open(f, 'rb').read())[0])
    entries = {idof(c): [listed_size(data[c]), len(parse(data[c])['exports']), 1, 0, mine[idof(c)][4]] for c in paths}; assert not set(entries) & set(vanilla), 'a new package has the name of one of the game\'s'
    for f in glob.glob(sets + '/*.bin'):
        x = open(f, 'rb').read(); ns, _ = names(x); pkg = ns[struct.unpack_from('<I', x)[0]][2:].decode(); new = {n: next((c for c, p in paths.items() if p.endswith(pkg.replace('/Game', 'Content') + f'/{n}.uasset')), None) for n in CLIPS}; assert all(new.values()), (pkg, new)
        sid = int.from_bytes(bytes.fromhex(os.path.basename(f)[:16]), 'little'); y = x; s, e, b, order, imp = vanilla[sid]; assert s == len(x)
        for n, c in new.items(): y = add_animation(y, n, data[c], idof(c)); entries[idof(c)][3] = order - 1
        data[chunkof(sid)] = y; paths[chunkof(sid)] = '../../../End/Content' + pkg[5:] + '.uasset'; entries[sid] = [len(y), e, b, order, imp + [idof(c) for c in new.values()]]; print('set', pkg, len(x), '->', len(y))
    if tables != '-':
        for f in glob.glob(tables + '/End/**/*.uasset', recursive=True):
            x = open(f, 'rb').read(); ns, _ = names(x); rel = os.path.relpath(f, tables).replace('\\', '/'); pkg = '/Game/' + rel[12:-7]; assert ns[struct.unpack_from('<I', x)[0]][2:].decode().lower() == pkg.lower()
            i = package_id(pkg); assert i in vanilla, 'not one of the game\'s tables: ' + pkg; data[chunkof(i)] = x; paths[chunkof(i)] = '../../../' + rel
    write(w, out, name, data, paths, entries, info['algo'])

def listed_size(x):
    """A package's size as the container header lists it: the top 4 bits are the alignment of its exports (4: 16 bytes). The game rounds its read
    position up to that after each export; without it, every export after the first is read from the wrong place and the game crashes on load."""
    p = parse(x); aligned = p['head'][2] & 0x800000 and len(p['exports']) > 1
    assert not aligned or all(e[0] % 16 == e[1] % 16 == 0 for e in p['exports']), 'an export is not 16-aligned'
    return len(x) | (4 << 60 if aligned else 0)

def package_id(path):
    return cityhash64(path.lower().encode('utf-16le'))

def write(w, out, name, data, paths, entries, algo):
    """Raw chunks -> container; only packages that are new or whose references changed are registered."""
    ids = sorted(entries); cid = package_id(name); store, deps, at = b'', b'', 32 * len(ids)
    for n, i in enumerate(ids): s, e, b, order, imp = entries[i]; store += struct.pack('<QiiIiII', s, e, b, order, -1, len(imp), at + len(deps) - 32 * n - 24 if imp else 0); deps += struct.pack(f'<{len(imp)}Q', *imp)
    h = struct.pack('<QIII', cid, len(ids), 0, 0) + struct.pack('<i', len(algo) // 2) + bytes.fromhex(algo) + struct.pack('<i', len(ids)) + struct.pack(f'<{len(ids)}Q', *ids) + struct.pack('<i', len(store + deps)) + store + deps + bytes(8); h += bytes(-len(h) % 16)
    back, _ = container_header(h); assert back == entries; data[chunkof(cid, 10)] = h; raw = w + '/raw'; os.makedirs(raw + '/chunks')
    for c, b in data.items(): open(f'{raw}/chunks/{c}', 'wb').write(b)
    json.dump(dict(chunk_paths=paths, version='DirectoryIndex', mount_point='../../../'), open(raw + '/manifest.json', 'w'), indent=1); os.makedirs(w + '/packed'); run('pack-raw', raw, f'{w}/packed/{name}.utoc')
    toc, cas = bytearray(open(f'{w}/packed/{name}.utoc', 'rb').read()), open(f'{w}/packed/{name}.ucas', 'rb').read(); n, blocks = struct.unpack_from('<II', toc, 24); assert toc[:16] == b'-==-' * 4 and toc[16] == 2 and n == len(data)
    for i in range(blocks): p = 144 + 22 * n + 12 * i; toc[p:p + 5] = (int.from_bytes(toc[p:p + 5], 'little') + 16).to_bytes(5, 'little')
    prefix = open(GAME + '/pakchunk4optional-WindowsNoEditor.ucas', 'rb').read(10) + bytes(6); assert prefix[:4].hex() == '8c060097', 'unknown game build'
    open(f'{out}/{name}.pak', 'wb').write(empty_pak()); open(f'{out}/{name}.utoc', 'wb').write(toc); open(f'{out}/{name}.ucas', 'wb').write(prefix + cas); run('verify', f'{out}/{name}.utoc'); run('unpack-raw', f'{out}/{name}.utoc', w + '/readback')
    assert json.load(open(w + '/readback/manifest.json'))['chunk_paths'] == paths and all(open(f'{w}/readback/chunks/{c}', 'rb').read() == b for c, b in data.items()); print(f'{name}: {len(paths)} packages, {len(ids)} registered, {len(cas) + 16} bytes; read back chunk by chunk: same')

def empty_pak():
    """The .pak a container needs beside it: version 11, no files."""
    i = struct.pack('<i', 10) + b'../../../\0' + bytes(12) + struct.pack('<iQQ', 1, 114, 8) + hashlib.sha1(bytes(8)).digest() + struct.pack('<iQQ', 1, 122, 4) + hashlib.sha1(bytes(4)).digest() + bytes(8)
    return i + bytes(12) + bytes(17) + struct.pack('<IIQQ', 0x5A6F12E1, 11, 0, len(i)) + hashlib.sha1(i).digest() + bytes(160)

if __name__ == '__main__': main(*sys.argv[1:5])
