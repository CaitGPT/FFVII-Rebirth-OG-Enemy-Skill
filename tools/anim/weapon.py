"""Pose the hand that carries a weapon while the other hand punches: pick the weapon's direction for each frame so it trails the motion,
clears the body and floor, stays within the wrist's range and moves smoothly (dynamic programming over directions)."""
from rig import *
def sphere(n=900):
    i = np.arange(n) + .5; z = 1 - 2 * i / n; a = np.pi * (1 + 5 ** .5) * i; r = np.sqrt(1 - z * z); return np.stack([r * np.cos(a), r * np.sin(a), z], 1)
def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def from_axes(x, z):
    """Rotation (N,4) whose local X and Z point along x and z (z is kept exact)."""
    x = unit(x - z * (x * z).sum(-1, keepdims=True)); y = np.cross(z, x); m = np.stack([x, y, z], -1); q = np.zeros(x.shape[:-1] + (4,)); K = np.zeros(m.shape[:-2] + (4, 4))
    a, b, c, d, e, f, g, h, i = (m[..., r, s] for r in range(3) for s in range(3))
    K[..., 0, :] = np.stack([a - e - i, b + d, c + g, h - f], -1); K[..., 1, :] = np.stack([b + d, e - a - i, f + h, c - g], -1); K[..., 2, :] = np.stack([c + g, f + h, i - a - e, d - b], -1); K[..., 3, :] = np.stack([h - f, c - g, d - b, a + e + i], -1)
    w, v = np.linalg.eigh(K / 3); return v[..., -1]
def segdist(p, a, b):
    ab = b - a; t = np.clip(((p - a) * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-6), 0, 1); return np.linalg.norm(p - a - ab * t[..., None], axis=-1)

def carry(tgt, out, side='R', length=161, back=24, clear=9, down=.3, lag=.9, bend_max=50, ahead=None, front=None, floor_cost=.02):
    N = len(out['Trans']); Q, T = tgt.fk(out, N); ix = tgt.ix; P = lambda n: T[:, ix[n]]; o = 'L' if side == 'R' else 'R'
    top = 'C_Spine_d' if 'C_Spine_d' in ix else 'C_Spine_c'; hand, fore, wpn = ix[side + '_Hand_a'], ix[side + '_Forearm_a'], ix[side + '_Weapon_a']
    axis = unit(qrot(qinv(Q[0, hand]), qrot(Q[0, wpn], np.array([1., 0, 0]))))                 # the weapon's long axis in the hand, from the character's own grip
    H = T[:, hand]; fx = qrot(Q[:, fore], np.array([1., 0, 0])); mid = (P('C_Hip_a') + P(top)) / 2; r = H - mid; r[:, 2] = 0; r = unit(r)
    vel = np.gradient(H, axis=0); vel = vel / 25; want = r - lag * vel + np.array([0, 0, -down]); 
    if front is not None: want = want + front
    want = unit(want); D = sphere(); M = len(D)
    caps = [('C_Hip_a', top, 15), (top, 'C_Head_a', 13)] + [(f'{s}_UpperLeg_a', f'{s}_Foreleg_a', 11) for s in 'LR'] + [(f'{s}_Foreleg_a', f'{s}_Foot_a', 9) for s in 'LR'] + [(f'{s}_Foot_a', f'{s}_Toe_a', 7) for s in 'LR'] + [(f'{o}_UpperArm_a', f'{o}_Forearm_a', 7), (f'{o}_Forearm_a', f'{o}_Hand_a', 6), (f'{side}_UpperArm_a', f'{side}_Forearm_a', 7)]
    head = P('C_Head_a') + qrot(Q[:, ix['C_Head_a']], np.array([10., 0, 0])); s = np.concatenate([np.linspace(-back, -8, 3) if back else [], np.linspace(18, length, 14)])
    def cost(d):                                                                               # d: (N, K, 3)
        pts = H[:, None, None] + d[:, :, None] * s[None, None, :, None]; c = 1.6 * np.arccos(np.clip((d * want[:, None]).sum(-1), -1, 1)) ** 2; near = np.full(d.shape[:2], 1e9)
        for a, b, rad in caps: near = np.minimum(near, (segdist(pts, P(a)[:, None, None], P(b)[:, None, None]) - rad).min(-1))
        near = np.minimum(near, (np.linalg.norm(pts - head[:, None, None], axis=-1) - 13).min(-1)); floor = pts[..., 2].min(-1)
        bend = np.degrees(np.arcsin(np.clip(np.abs((d * fx[:, None]).sum(-1) - axis @ np.array([1., 0, 0])), 0, 1)))
        return c + .02 * np.maximum(0, clear - near) ** 2 + floor_cost * np.maximum(0, 6 - floor) ** 2 + .01 * np.maximum(0, bend - bend_max) ** 2, near, floor, bend
    E = cost(np.broadcast_to(D, (N, M, 3)))[0]; step = np.degrees(np.arccos(np.clip(D @ D.T, -1, 1))); S = (step / 14) ** 2 * .5 + (step > 45) * 1e3
    best, prev = E[0].copy(), np.zeros((N, M), int)
    for f in range(1, N): t = best[:, None] + S; prev[f] = t.argmin(0); best = t.min(0) + E[f]
    k = [int(best.argmin())]
    for f in range(N - 1, 0, -1): k.append(int(prev[f, k[-1]]))
    d = D[k[::-1]]
    for _ in range(3): d = unit(np.stack([np.convolve(np.pad(d[:, i], 2, 'edge'), [.1, .22, .36, .22, .1], 'valid') for i in range(3)], 1))
    _, near, floor, bend = cost(d[:, None]); print('weapon: least clearance to body %.0f cm (frame %d), to floor %.0f cm, wrist bend up to %.0f deg, turns up to %.0f deg/frame' % (near.min(), near.argmin(), floor.min(), bend.max(), np.degrees(np.arccos(np.clip((d[1:] * d[:-1]).sum(-1), -1, 1))).max()))
    # hand: weapon axis on d, palm as close to the forearm's line as that allows; then the forearm takes half of the twist
    base = from_axes(np.array([[1., 0, 0]]), axis[None])[0]; world = from_axes(fx, d); W = norm(qmul(world, qinv(base)))
    flip = qrot(W, np.array([1., 0, 0])); assert ((flip * fx).sum(-1) > -.2).all()
    rel = qmul(qinv(Q[:, fore]), W); tw = 2 * np.arctan2(rel[:, 0], rel[:, 3]); r0 = qmul(qinv(tgt.rq[fore]), tgt.rq[hand]); tw0 = 2 * np.arctan2(r0[0], r0[3]); tw = np.unwrap((tw - tw0 + np.pi) % (2 * np.pi) - np.pi) * .5
    F = norm(qmul(Q[:, fore], np.stack([np.sin(tw / 2), 0 * tw, 0 * tw, np.cos(tw / 2)], -1))); up = ix[side + '_UpperArm_a']
    out[side + '_Forearm_a'][:, :4] = norm(qmul(qinv(Q[:, up]), F)); out[side + '_Hand_a'][:, :4] = norm(qmul(qinv(F), W)); return out
