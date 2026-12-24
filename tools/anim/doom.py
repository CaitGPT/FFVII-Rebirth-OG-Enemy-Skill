"""Gi Nattak's Doom on a party member: python doom.py <config name...|all>    writes tracks/<who>-doom.npz
He floats, has no legs and takes 7.1 s: mask to the face, arms flung wide in a roar, left hand raised, thrust at the victim, where Doom lands (frame 172).
The party plays the same beats in 2.6 s (PLAN), standing on their own feet: his spine, neck, head, arms and fingers by bone name, a part of his hips'
turn and travel, and legs solved to the character's own battle stance. He points with the left hand, the one no party member holds a weapon in;
for Sephiroth, who does, the whole move is mirrored."""
import sys
from retarget import CFG, M, frame_from_x, free, leg_ik, mq, swap
from rig import *
from weapon import carry
SRC = 'B_AtkDoom01'
#        frame of ours: frame of his
PLAN = [(0, 38), (9, 56), (15, 64), (27, 92), (36, 116), (48, 152), (55, 171), (62, 178), (78, 205)]
N, LAND = 79, 55                                                              # LAND: his hand is out and Doom lands
IN, OUT = (0, 8), (62, 78)                                                    # blend from, and back to, the battle stance
FINGERS = [f'{f}_{j}' for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky') for j in 'abc']
ss = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))

def source(mirror=False):
    """His world rotations and hip path, sampled at our frames; mirrored if asked, as in retarget.source."""
    g = Skel('EB2140_00'); t = tracks(SRC); n = len(next(iter(t.values()))); Q, T = g.fk(t, n)
    if mirror: other = [g.ix.get(swap(b), j) for b, j in g.ix.items()]; Q = norm(qmul(mq(Q[:, other]), qmul(qinv(mq(g.rq[other])), g.rq))); T = T[:, other] * M
    x = np.interp(np.arange(N), *zip(*PLAN)); k = np.convolve(np.pad(x, 2, 'edge'), [.1, .2, .4, .2, .1], 'valid'); i = np.clip(np.floor(k).astype(int), 0, n - 2); u = k - i
    S = {b: slerp(Q[i, j], Q[i + 1, j], u) for b, j in g.ix.items()}; hip = T[:, g.ix['C_Hip_a']]; return g, S, hip[i] * (1 - u)[:, None] + hip[i + 1] * u[:, None]

def stance(tgt, c):
    """The pose the move is played from: the battle stance; for Red XIII an upright one on his hind legs."""
    b = tracks(c['base'][0]); return {n: np.tile(v[c['base'][1]], (N, 1)) for n, v in b.items()}

def perform(name, bend=.8, hipturn=.3, sway=.1):
    c = CFG[name]; tgt = Skel(c['cid']); ix = tgt.ix; g, S, ghip = source(free(c) == 'R'); red = bool(c.get('upright')); up = stance(tgt, c); up['Trans'][:, 4:7] = 0
    if red:                                                                   # the cutscene pose faces another way: turn it to the front
        q, t = tgt.fk(up, N); f = np.cross(t[0, ix['R_UpperLeg_a']] - t[0, ix['L_UpperLeg_a']], [0, 0, 1.]); a = np.arctan2(f[1], f[0]); y = np.array([0, 0, np.sin(-a / 2), np.cos(-a / 2)])
        h = ix['C_Hip_a']; up['C_Hip_a'][:, :4] = norm(qmul(y, q[:, h])); up['C_Hip_a'][:, 4:7] = qrot(y, t[:, h])
    uq, ut = tgt.fk(up, N); RQ = uq[0] if red else tgt.rq; rest = lambda b: RQ[ix[b]]; delta = lambda b: qmul(S[b], qinv(g.rq[g.ix[b]])); one = np.array([0, 0, 0, 1.]); W = {}
    part = lambda b, k: slerp(np.tile(one, (N, 1)), delta(b), k)
    W['C_Hip_a'] = norm(qmul(slerp(np.tile(one, (N, 1)), delta('C_Hip_a'), hipturn), uq[:, ix['C_Hip_a']]))
    chain = ['C_Spine_a', 'C_Spine_b', 'C_Spine_c'] + (['C_Spine_d'] if 'C_Spine_d' in ix else [])
    for i, b in enumerate(chain): W[b] = norm(qmul(part(('C_Spine_a', 'C_Spine_b', 'C_Spine_c', 'C_Spine_d')[round(i * 3 / (len(chain) - 1))], bend * (.5 + .5 * i / (len(chain) - 1))), rest(b)))
    for b in ('C_Neck_a', 'C_Head_a', 'L_Shoulder_a', 'R_Shoulder_a'): W[b] = norm(qmul(part(b, bend), rest(b)))
    if 'C_Neck_b' in ix: W['C_Neck_b'] = slerp(W['C_Neck_a'], W['C_Head_a'], .5) if red else norm(qmul(part('C_Neck_a', bend), rest('C_Neck_b')))
    for s in 'LR':
        for b in ('UpperArm_a', 'Forearm_a', 'Hand_a'):
            n = f'{s}_{b}'; W[n] = S[n] if not red else frame_from_x(qrot(S[n], np.array([1., 0, 0])), norm(qmul(delta(n), rest(n))))
        if red: W[s + '_Hand_a'] = norm(qmul(W[s + '_Forearm_a'], qmul(qinv(rest(s + '_Forearm_a')), rest(s + '_Hand_a'))))
    out = {n: v.copy() for n, v in up.items()}; move = (ghip - ghip[0]) * sway; move[:, 2] = np.minimum(move[:, 2], 0); move[:, 0] = np.clip(move[:, 0] - move[LAND, 0] + 14, -12, 16); out['C_Hip_a'][:, 4:7] += move
    out['C_Hip_a'][:, :4] = W['C_Hip_a']
    for n in tgt.names:
        if n in W and n != 'C_Hip_a': out[n][:, :4] = norm(qmul(qinv(W[tgt.par(n)]), W[n]))
    if not red:                                                               # his fingers: they claw, spread and point; the weapon hand keeps its grip
        for s in free(c) if c.get('carry') or name == 'barret' else 'LR':
            for f in FINGERS:
                n, p = f'{s}_{f}', tgt.par(f'{s}_{f}')
                if n in out and n in S and f'{s}_{f[:-1]}a' in g.ix:
                    gp = g.par(n); l = norm(qmul(qinv(S[gp]), S[n])); l0 = norm(qmul(qinv(g.rq[g.ix[gp]]), g.rq[g.ix[n]])); r0 = norm(qmul(qinv(tgt.rq[ix[p]]), tgt.rq[ix[n]])); out[n][:, :4] = norm(qmul(qmul(l, qinv(l0)), r0))
    out = settle(tgt, c, out, ut, red)
    mask(tgt, out, name, free(c))
    if c.get('carry'): carry(tgt, out, **{**c['carry'], 'lag': .3, 'down': .45})   # the arms sweep fast; a weapon that trailed them as in the punch would whip about
    for v in out.values(): s = np.sign((v[1:, :4] * v[:-1, :4]).sum(1)); s[s == 0] = 1; v[1:, :4] *= np.cumprod(s)[:, None]
    np.savez(f'{A}/tracks/{name}-doom.npz', **out); return tgt, out

def mask(tgt, out, name, hand='L', a=5, b=10, c=17, d=24):
    """He takes his mask in his left hand and presses it on. Smaller arms end at the chest, so bring the hand up to the character's own face."""
    ix = tgt.ix; f = np.arange(N); w = ss((f - a) / (b - a)) * (1 - ss((f - c) / (d - c))); q, t = tgt.fk(out, N); names = [f'{hand}_{x}' for x in ('UpperArm_a', 'Forearm_a', 'Hand_a')]; up, fo, ha, hd = (ix[x] for x in (*names, 'C_Head_a')); m = 1 if hand == 'L' else -1
    size = np.linalg.norm(tgt.t[ha]); fwd = np.array([1., 0, 0]); goal = t[:, hd] + fwd * size * (.75 if name != 'redxiii' else 1.1) + np.array([0, .12 * m, .02]) * size; goal = t[:, ha] + (goal - t[:, ha]) * w[:, None]
    A1, A2 = leg_ik(t[:, up], goal, q[:, up], q[:, fo], q[:, ha], np.zeros(3), np.linalg.norm(tgt.t[fo]), size, t[:, fo] - (t[:, up] + t[:, ha]) / 2)
    A1, A2 = slerp(q[:, up], A1, w), slerp(q[:, fo], A2, w); palm = frame_from_x(np.tile(norm3([-.15, -.35 * m, 1.]), (N, 1)), q[:, ha]); turned = slerp(q[:, ha], palm, w * (name != 'redxiii') * .7)
    for n, p, x in ((names[0], q[:, ix[tgt.par(names[0])]], A1), (names[1], A1, A2), (names[2], A2, turned)): out[n][:, :4] = norm(qmul(qinv(p), x))
norm3 = lambda v: np.array(v) / np.linalg.norm(v)

def settle(tgt, c, up, ut, red):
    """Blend from and to the battle stance, and put the feet (Red XIII: the hind paws) where the stance has them."""
    ix = tgt.ix; idle = {n: np.tile(v[0], (N, 1)) for n, v in tracks(c['idle'] if red else c['base'][0]).items()}; f = np.arange(N); w = ss((f - IN[0]) / (IN[1] - IN[0])) * (1 - ss((f - OUT[0]) / (OUT[1] - OUT[0])))
    if not red: idle = {n: np.tile(tracks(c['base'][0])[n][c['base'][1]], (N, 1)) for n in idle}
    idle['Trans'][:, 4:7] = 0; iq, it = tgt.fk(idle, N); up = {n: up.get(n, idle[n]) for n in idle}
    toes = lambda T: (T[0, ix['L_Toe_a']] + T[0, ix['R_Toe_a']]) / 2; up['C_Hip_a'][:, 4:7] += (toes(it) - toes(ut)) * [1, 1, 0]; uq, ut2 = tgt.fk(up, N); r = {n: up[n].copy() for n in idle}
    for n in idle:
        if n != 'Trans': r[n][:, :4] = slerp(idle[n][:, :4], up[n][:, :4], w); r[n][:, 4:] = idle[n][:, 4:] * (1 - w)[:, None] + up[n][:, 4:] * w[:, None]
    r['Trans'] = idle['Trans'].copy(); q, t = tgt.fk(r, N); l1, l2 = np.linalg.norm(tgt.t[ix['L_Foreleg_a']]), np.linalg.norm(tgt.t[ix['L_Foot_a']]); shift = (toes(it) - toes(ut)) * [1, 1, 0]
    for s in 'LR':
        th, sh, ft, to = (ix[f'{s}_{x}'] for x in ('UpperLeg_a', 'Foreleg_a', 'Foot_a', 'Toe_a')); stand = (ut[:, to] + shift) if red else it[:, to]; goal = it[:, to] * (1 - w)[:, None] + stand * w[:, None]
        foot = slerp(iq[:, ft], uq[:, ft] if red else iq[:, ft], w); toe = slerp(iq[:, to], uq[:, to] if red else iq[:, to], w); pole = t[:, sh] - (t[:, th] + t[:, ft]) / 2
        a, b = leg_ik(t[:, th], goal, q[:, th], q[:, sh], foot, tgt.t[to], l1, l2, pole)
        for n, p, x in ((f'{s}_UpperLeg_a', q[:, ix['C_Hip_a']], a), (f'{s}_Foreleg_a', a, b), (f'{s}_Foot_a', b, foot), (f'{s}_Toe_a', foot, toe)): r[n][:, :4] = norm(qmul(qinv(p), x))
    return r

if __name__ == '__main__':
    np.set_printoptions(precision=0, suppress=True, linewidth=150)
    for who in (CFG if sys.argv[1:] == ['all'] else sys.argv[1:]):
        t, o = perform(who); Q, T = t.fk(o, N); h = T[:, t.ix[free(CFG[who]) + '_Hand_a']]; v = np.linalg.norm(np.diff(h, axis=0), axis=1) * .3
        print(who, 'free hand at the thrust', h[LAND], 'fastest %.0f m/s at frame %d' % (v.max(), v.argmax()), 'lowest toe %.0f..%.0f' % (T[:, t.ix['L_Toe_a'], 2].min(), T[:, t.ix['L_Toe_a'], 2].max()))
