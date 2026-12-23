"""Amphidex's Toadfrog Tune on a party member: python frog.py <config name...|all>    writes tracks/<who>-frog.npz
The frog has the party's own body bones, so this is a retarget: it leaps 3 m up in a spinning backflip, hangs head down to sing, and drops back on
its feet. Its limb directions are copied as they are; the leap is lowered to 60% and its 2 m drift backwards taken out, so the party lands
where it stood. Red XIII and the weapon hands: see settle and carry_turning."""
import sys
from doom import FINGERS, ss
from retarget import CFG, frame_from_x, leg_ik
from rig import *
from weapon import carry
SRC, LEAD, TAIL = 'frog-B_AtkFrogSing01', 7, 13
N, SING = LEAD + 65 + TAIL, LEAD + 34                                         # SING: the howl, head down
HIGH = .6

def perform(name):
    c = CFG[name]; tgt = Skel(c['cid']); ix = tgt.ix; red = bool(c.get('upright')); g = Skel('EN2233_00'); t = tracks(SRC); Q, T = g.fk(t, 65); at = np.clip(np.arange(N) - LEAD, 0, 64); f = np.arange(N)
    S = {b: Q[at, j] for b, j in g.ix.items()}; hip = T[at, g.ix['C_Hip_a']]; b0 = tracks(c['idle'] if red else c['base'][0]); f0 = 0 if red else c['base'][1]
    idle = {n: np.tile(v[f0], (N, 1)) for n, v in b0.items()}; idle['Trans'][:, 4:7] = 0; iq, it = tgt.fk(idle, N); h = ix['C_Hip_a']; w = ss((f - 1) / 7) * (1 - ss((f - (LEAD + 60)) / 14)); W = {}
    delta = lambda b: qmul(S[b], qinv(g.rq[g.ix[b]])); rest = lambda b: (iq[0] if red else tgt.rq)[ix[b]]
    spine = ['C_Spine_a', 'C_Spine_b', 'C_Spine_c'] + (['C_Spine_d'] if 'C_Spine_d' in ix else [])
    for b, s in [('C_Hip_a', 'C_Hip_a'), *((b, 'C_Spine_a' if i < 2 else 'C_Spine_b') for i, b in enumerate(spine)), ('C_Neck_a', 'C_Neck_a'), ('C_Neck_b', 'C_Neck_a'), ('C_Head_a', 'C_Head_a'), ('L_Shoulder_a', 'C_Spine_b'), ('R_Shoulder_a', 'C_Spine_b')]:
        if b in ix: W[b] = norm(qmul(delta(s if not red else 'C_Hip_a'), rest(b)))
    if not red:
        for s in 'LR':
            for b in ('UpperArm_a', 'Forearm_a', 'Hand_a', 'UpperLeg_a', 'Foreleg_a'): n = f'{s}_{b}'; W[n] = frame_from_x(qrot(S[n], np.array([1., 0, 0])), norm(qmul(delta('C_Hip_a'), rest(n))))
            for b in ('Foot_a', 'Toe_a'): W[f'{s}_{b}'] = norm(qmul(delta(f'{s}_Foot_a'), rest(f'{s}_{b}')))
    up = {n: v.copy() for n, v in idle.items()}; up['C_Hip_a'][:, :4] = W['C_Hip_a']
    for n in tgt.names:
        if n in W and n != 'C_Hip_a': up[n][:, :4] = norm(qmul(qinv(W[tgt.par(n)] if tgt.par(n) in W else iq[:, ix[tgt.par(n)]]), W[n]))
    r = {n: v.copy() for n, v in idle.items()}
    for n in idle:
        if n != 'Trans': r[n][:, :4] = slerp(idle[n][:, :4], up[n][:, :4], w)
    # turn the hips through the frog's own flips: blending an orientation that spins would cut corners, so only the ends are blended
    leg = np.linalg.norm(tgt.t[ix['L_Foreleg_a']]) + np.linalg.norm(tgt.t[ix['L_Foot_a']]); rise = np.maximum(hip[:, 2] - hip[0, 2], 0) * HIGH; air = ss((rise - 10) / 60)
    crouch = -leg * .3 * (ss((f - 1) / 4) * (1 - ss((f - LEAD) / 4)) + ss((f - LEAD - 60) / 5) * (1 - ss((f - LEAD - 67) / 9))); r['C_Hip_a'][:, 4:7] = it[:, h] + np.stack([0 * rise, 0 * rise, rise + crouch * (1 - air)], -1)
    q, t = tgt.fk(r, N)
    for s in 'LR':
        th, sh, ft, to = (ix[f'{s}_{x}'] for x in ('UpperLeg_a', 'Foreleg_a', 'Foot_a', 'Toe_a')); k = air[:, None]; goal = it[:, to] * (1 - k) + t[:, to] * k; foot = slerp(iq[:, ft], q[:, ft], air); toe = slerp(iq[:, to], q[:, to], air)
        A1, A2 = leg_ik(t[:, th], goal, q[:, th], q[:, sh], foot, tgt.t[to], np.linalg.norm(tgt.t[sh]), np.linalg.norm(tgt.t[ft]), t[:, sh] - (t[:, th] + t[:, ft]) / 2); A1, A2 = slerp(A1, q[:, th], air), slerp(A2, q[:, sh], air); foot, toe = slerp(foot, q[:, ft], air), slerp(toe, q[:, to], air)
        for n, p, x in ((f'{s}_UpperLeg_a', q[:, h], A1), (f'{s}_Foreleg_a', A1, A2), (f'{s}_Foot_a', A2, foot), (f'{s}_Toe_a', foot, toe)): r[n][:, :4] = norm(qmul(qinv(p), x))
        if red:                                                               # the front paws stay down too, until he is off the ground
            up_, fo, ha = (ix[f'{s}_{x}'] for x in ('UpperArm_a', 'Forearm_a', 'Hand_a')); goal = it[:, ha] * (1 - k) + t[:, ha] * k; A1, A2 = leg_ik(t[:, up_], goal, q[:, up_], q[:, fo], q[:, ha], np.zeros(3), np.linalg.norm(tgt.t[fo]), np.linalg.norm(tgt.t[ha]), t[:, fo] - (t[:, up_] + t[:, ha]) / 2)
            hand = slerp(iq[:, ha], q[:, ha], air); par = ix[tgt.par(f'{s}_UpperArm_a')]
            for n, p, x in ((f'{s}_UpperArm_a', q[:, par], slerp(A1, q[:, up_], air)), (f'{s}_Forearm_a', slerp(A1, q[:, up_], air), slerp(A2, q[:, fo], air)), (f'{s}_Hand_a', slerp(A2, q[:, fo], air), hand)): r[n][:, :4] = norm(qmul(qinv(p), x))
    if c.get('carry'): carry_turning(tgt, r, c, it[:, h])
    return tgt, signs(r)

def carry_turning(tgt, r, c, stand, lag=.2, down=.3, **more):
    """Place the weapon in the body's own frame, standing still: the flips would whip it round, and its rules about the floor make no sense in the air."""
    keep = r['C_Hip_a'].copy(); q0 = r['C_Hip_a'][0, :4]; r['C_Hip_a'][:, :4] = q0; r['C_Hip_a'][:, 4:7] = stand; carry(tgt, r, **{**c['carry'], 'lag': lag, 'down': down, **more}); r['C_Hip_a'] = keep

def signs(r):
    for v in r.values(): s = np.sign((v[1:, :4] * v[:-1, :4]).sum(1)); s[s == 0] = 1; v[1:, :4] *= np.cumprod(s)[:, None]
    return r

if __name__ == '__main__':
    for who in (CFG if sys.argv[1:] == ['all'] else sys.argv[1:]):
        t, o = perform(who); np.savez(f'{A}/tracks/{who}-frog.npz', **o); Q, T = t.fk(o, N); print(who, 'frames', N, 'highest hip %.0f cm' % T[:, t.ix['C_Hip_a'], 2].max(), 'lowest point %.0f' % min(T[:, t.ix[x], 2].min() for x in ('L_Toe_a', 'R_Toe_a', 'C_Head_a', 'L_Hand_a')))
