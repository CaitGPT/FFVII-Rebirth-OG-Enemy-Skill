"""Find the most clenched hand poses in a character's own clips: fists.py <cid> <legacy folder of clips>"""
import glob, os, sys
from rig import *
from tracks import tracks as decode
cid, folder = sys.argv[1:3]; s = Skel(cid); rows = []
for f in sorted(glob.glob(folder + '/*.uexp')):
    if os.path.basename(f)[:-5] == os.path.basename(folder): continue
    try: t, c = decode(f[:-5], cid)
    except Exception as e: print(os.path.basename(f), repr(e)[:60]); continue
    n = c.frames; Q, T = s.fk(t, n)
    for side in 'LR':
        if side + '_Hand_a' not in t: continue
        curl = np.zeros(n)
        for fin in ('Index', 'Middle', 'Ring', 'Pinky'):
            ends = [T[:, s.ix[f'{side}_{fin}_{j}']] for j in 'abc']; q = Q[:, s.ix[f'{side}_{fin}_c']]
            h = qrot(Q[:, s.ix[side + '_Hand_a']], np.array([1., 0, 0])); d = qrot(q, np.array([1., 0, 0])); curl += np.degrees(np.arccos(np.clip((h * d).sum(-1), -1, 1))) / 4
        i = int(curl.argmax()); rows.append((curl[i], side, os.path.basename(f)[:-5], i, curl.min()))
for side in 'LR':
    print(side, 'most curled (average angle of fingertips to palm axis):')
    for r in sorted([r for r in rows if r[1] == side], reverse=True)[:8]: print('   %.0f deg  %s frame %d  (min %.0f)' % (r[0], r[2], r[3], r[4]))
