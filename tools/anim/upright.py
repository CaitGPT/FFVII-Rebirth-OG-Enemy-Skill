"""List the clips where Red XIII stands most upright, with his hips-to-chest elevation and foot heights."""
import glob, os; from rig import *; from tracks import tracks as dec
r = Skel('PC0004_00'); rows = []
for f in glob.glob(A + '/legacy/red*/**/*.uexp', recursive=True):
    try: t, c = dec(f[:-5], 'PC0004_00')
    except Exception as e: print(os.path.basename(f), repr(e)[:70]); continue
    n = c.frames; Q, T = r.fk(t, n); v = T[:, r.ix['C_Spine_d']] - T[:, r.ix['C_Hip_a']]; el = np.degrees(np.arcsin(v[:, 2] / np.linalg.norm(v, axis=1))); i = int(el.argmax())
    rows.append((el[i], np.median(el), os.path.basename(f)[:-5], i, n, len(t), T[i, r.ix['C_Hip_a'], 2] - min(T[i, r.ix['L_Toe_a'], 2], T[i, r.ix['R_Toe_a'], 2]), f))
for x in sorted(rows, reverse=True)[:14]: print('%.0f deg (median %.0f)  %s frame %d/%d tracks %d hips above toes %.0f' % x[:7])
