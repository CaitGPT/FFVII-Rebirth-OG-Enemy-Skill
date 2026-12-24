"""blender -b -P render_clip.py -- <out prefix> <step or frame list> <views: yaw:pitch:dist,...> <WxH> <cid:npz:y offset[:x offset[:weapon id]]>...
Renders every <step>th frame of the clips side by side, from each view. The camera follows the first character's root."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_lib import *
a = sys.argv[sys.argv.index('--') + 1:]; out = a[0]; pick = [int(x) for x in a[1].split(',')] if ',' in a[1] else None; step = int(a[1]) if not pick else 1; views = [tuple(map(float, v.split(':'))) for v in a[2].split(',')]; w, h = map(int, a[3].split('x'))
clear(); acts = []
for spec in a[4:]:
    p = spec.split(':'); r = Rig(p[0]); r.arm.location.y = float(p[2]); r.arm.location.x = float(p[3]) if len(p) > 3 and p[3] else 0
    if len(p) > 4: weapon(r, p[4], 'L_Weapon_a' if p[0] == 'PC0010_00' else 'R_Weapon_a')      # Sephiroth is left-handed
    z = np.load(f'{A}/tracks/{p[1]}.npz'); acts.append((r, {k: z[k] for k in z.files}))
cam = stage(w, h); n = max(len(next(iter(t.values()))) for _, t in acts); os.makedirs(os.path.dirname(out), exist_ok=True)
mid = sum(r.arm.location.y for r, _ in acts) / len(acts); high = float(os.environ.get('AIM_Z', .8))
for f in pick or range(0, n, step):
    for r, t in acts: r.pose({k: v[min(f, len(v) - 1)] for k, v in t.items()})
    x = np.mean([t['Trans'][min(f, len(t['Trans']) - 1)][4] * .01 for _, t in acts])
    for i, (yaw, pitch, dist) in enumerate(views): look(cam, (x, mid, high), dist, yaw, pitch); shot(f'{out}-v{i}-{f:03d}.jpg')
print('frames', n)
