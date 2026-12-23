"""Attacks of enemies without a person's body, on a party member: python beast.py <config name...|all> [fire trine beta matra]  -> tracks/<who>-<move>.npz
There are no limbs to copy, so each attack is played as what its trunk, neck and height do, at the times the enemy's clip does them:
 fire   the Dragon's Incinerate: a dip, the neck reared back and turned to breathe in, thrown forward low, the breath swept from one side to the other
 trine  the Materia Guardian's Trine: right down on its legs, reared up to gather the lightning in its horn, slammed down
 beta   Midgardsormr's Beta: coiled low, risen to its full height, held there while the fire builds, the head snapped forward for the beam
 matra  the Modded Sweeper's Saturation Attack: body dropped and guns forward, shaking with every missile
Keys: frame: crouch (of the leg), pitch of the trunk (degrees, + forward), yaw (+ to the left), head pitch on top, then the left arm: upper and fore
direction (x forward, y out to the side, z up; the right arm mirrors it)."""
import sys
from doom import ss
from frog import carry_turning, signs
from retarget import CFG, frame_from_x, leg_ik
from rig import *
DOWN, FOLD = ((.1, .35, -.9), (.6, .1, -.6)), ((.55, .1, -.75), (.5, -.75, .35))
MOVES = {
 'fire': (84, {0: (0, 0, 0, 0, *DOWN), 9: (.1, 14, -14, 4, *DOWN), 25: (.16, -20, 26, -26, (-.55, .8, -.15), (-.2, .8, .4)), 33: (.5, 36, 18, -34, (-.75, .6, .25), (-.7, .65, .2)), 48: (.52, 38, 0, -34, (-.75, .62, .3), (-.7, .65, .25)),
   62: (.48, 35, -20, -32, (-.72, .62, .22), (-.65, .65, .15)), 72: (.2, 12, -6, -6, *DOWN), 83: (0, 0, 0, 0, *DOWN)}),
 'trine': (90, {0: (0, 0, 0, 0, *DOWN), 12: (.55, 34, 0, 6, *FOLD), 20: (.62, 38, 0, 8, *FOLD), 31: (0, -14, 0, -18, (.15, .55, .85), (.1, -.1, 1.)), 48: (0, -18, 0, -22, (.05, .55, .88), (0, -.12, 1.)),
   55: (.55, 42, 0, -26, (.75, .35, -.55), (.9, .1, -.4)), 66: (.5, 38, 0, -24, (.72, .35, -.6), (.85, .1, -.45)), 89: (0, 0, 0, 0, *DOWN)}),
 'beta': (108, {0: (0, 0, 0, 0, *DOWN), 14: (.62, 42, 8, 14, *FOLD), 32: (0, -4, 0, 12, (-.2, .8, -.55), (.15, .85, -.45)), 44: (0, -10, 0, 4, (-.25, .88, -.35), (.1, .95, -.2)), 55: (.02, -22, 0, -20, (-.35, .92, -.05), (-.1, .95, .2)),
   62: (.34, 30, 0, -30, (-.7, .65, -.2), (-.6, .7, -.3)), 74: (.3, 24, 0, -25, (-.68, .68, -.15), (-.55, .72, -.25)), 84: (.36, 30, 0, -30, (-.7, .65, -.25), (-.6, .7, -.35)), 107: (0, 0, 0, 0, *DOWN)}),
 'matra': (84, {0: (0, 0, 0, 0, *DOWN), 8: (.05, -8, 0, 0, (-.2, .45, -.85), (.5, .2, .4)), 18: (.5, 24, 0, -18, (.8, .3, -.35), (1., .02, -.05)), 54: (.52, 26, 0, -20, (.82, .28, -.32), (1., .02, -.02)), 64: (.3, 10, 0, -8, (.4, .35, -.75), (.8, .1, -.3)), 83: (0, 0, 0, 0, *DOWN)}),
}
SHAKE = {'matra': (22, 52, 2.5, 2.6), 'beta': (62, 84, 3., .9), 'trine': (36, 50, 3., .7), 'fire': (34, 62, 3., .6)}   # from, to, frames per kick, degrees
AXES = np.array([0, 1., 0]), np.array([0, 0, 1.])

def turn(deg, axis): a = np.radians(deg) / 2; return np.concatenate([np.sin(a)[:, None] * axis, np.cos(a)[:, None]], 1)

def curves(move):
    """The keyed values at every frame: eased between keys, and at rest on them where the next key moves on."""
    n, keys = MOVES[move]; at = np.array(sorted(keys)); v = np.array([np.concatenate([np.ravel(x) for x in keys[k]]) for k in at], float); f = np.arange(n); i = np.clip(np.searchsorted(at, f, 'right') - 1, 0, len(at) - 2); u = ss((f - at[i]) / (at[i + 1] - at[i]))[:, None]; o = v[i] * (1 - u) + v[i + 1] * u
    k = np.array([.08, .24, .36, .24, .08]); o = np.stack([np.convolve(np.pad(o[:, j], 2, 'edge'), k, 'valid') for j in range(o.shape[1])], 1); a, b, every, size = SHAKE[move]; o[:, 1] += -size * np.maximum(0, np.cos((f - a) / every * 2 * np.pi)) * ss((f - a) / 3) * (1 - ss((f - b) / 3)); return n, o

def perform(name, move):
    c = CFG[name]; tgt = Skel(c['cid']); ix = tgt.ix; red = bool(c.get('upright')); N, o = curves(move); f = np.arange(N); crouch, pitch, yaw, head = o[:, 0], o[:, 1], o[:, 2], o[:, 3]; arm = o[:, 4:7], o[:, 7:10]
    b0 = tracks(c['idle'] if red else c['base'][0]); f0 = 0 if red else c['base'][1]; idle = {n: np.tile(v[f0], (N, 1)) for n, v in b0.items()}; idle['Trans'][:, 4:7] = 0; iq, it = tgt.fk(idle, N); w = ss(f / 8) * (1 - ss((f - N + 16) / 15)); h = ix['C_Hip_a']; W = {}
    spine = ['C_Spine_a', 'C_Spine_b', 'C_Spine_c'] + (['C_Spine_d'] if 'C_Spine_d' in ix else []); share = {'C_Hip_a': .3 if not red else .12}; share.update({b: (.45 if not red else .25) + (.55 if not red else .4) * (i + 1) / len(spine) for i, b in enumerate(spine)}); rest = lambda b: (iq[0] if red else tgt.rq)[ix[b]]
    for b, k in share.items(): W[b] = norm(qmul(turn(yaw * k, AXES[1]), qmul(turn(pitch * k, AXES[0]), rest(b))))
    top = share[spine[-1]]
    for b, k in (('L_Shoulder_a', 0), ('R_Shoulder_a', 0), ('C_Neck_a', .4), ('C_Neck_b', .7), ('C_Head_a', 1.)):
        if b in ix: W[b] = norm(qmul(turn(yaw * (top + .25 * k), AXES[1]), qmul(turn(pitch * top + head * k * (1.5 if red else 1), AXES[0]), rest(b))))
    if not red:
        for s, m in (('L', -1), ('R', 1)):
            for b, d in (('UpperArm_a', arm[0]), ('Forearm_a', arm[1]), ('Hand_a', arm[1])):
                d = d * [1, m, 1]; d = d / np.linalg.norm(d, axis=1, keepdims=True); d = qrot(turn(yaw * top, AXES[1]), qrot(turn(pitch * top * .45, AXES[0]), d)); n = f'{s}_{b}'; W[n] = frame_from_x(d, norm(qmul(turn(yaw * top, AXES[1]), np.tile(rest(n), (N, 1)))))
    up = {n: v.copy() for n, v in idle.items()}; up['C_Hip_a'][:, :4] = W['C_Hip_a']
    for n in tgt.names:
        if n in W and n != 'C_Hip_a': up[n][:, :4] = norm(qmul(qinv(W[tgt.par(n)] if tgt.par(n) in W else iq[:, ix[tgt.par(n)]]), W[n]))
    r = {n: v.copy() for n, v in idle.items()}
    for n in idle:
        if n != 'Trans': r[n][:, :4] = slerp(idle[n][:, :4], up[n][:, :4], w)
    leg = np.linalg.norm(tgt.t[ix['L_Foreleg_a']]) + np.linalg.norm(tgt.t[ix['L_Foot_a']]); mid = (it[0, ix['L_Toe_a']] + it[0, ix['R_Toe_a']]) / 2; tall = it[0, ix['L_Toe_a'], 2] + leg * .99 + abs(tgt.t[ix['L_Foot_a']][2])
    stand = it[:, h] + np.stack([-pitch * leg * .0022, 0 * f, -crouch * leg * (.42 if not red else .3)], -1); r['C_Hip_a'][:, 4:7] = it[:, h] * (1 - w)[:, None] + stand * w[:, None]; q, t = tgt.fk(r, N)
    if red and pitch.min() < -8: lift = np.maximum(0, -pitch - 6) / 14 * leg * .22 * w                                                            # rearing takes his front paws off the ground
    else: lift = 0 * f
    for s in 'LR':
        th, sh, ft, to = (ix[f'{s}_{x}'] for x in ('UpperLeg_a', 'Foreleg_a', 'Foot_a', 'Toe_a')); A1, A2 = leg_ik(t[:, th], it[:, to], q[:, th], q[:, sh], iq[:, ft], tgt.t[to], np.linalg.norm(tgt.t[sh]), np.linalg.norm(tgt.t[ft]), t[:, sh] - (t[:, th] + t[:, ft]) / 2 + [20., 0, 0])
        for n, p, x in ((f'{s}_UpperLeg_a', q[:, h], A1), (f'{s}_Foreleg_a', A1, A2), (f'{s}_Foot_a', A2, iq[:, ft]), (f'{s}_Toe_a', iq[:, ft], iq[:, to])): r[n][:, :4] = norm(qmul(qinv(p), x))
        if red:
            ua, fo, ha = (ix[f'{s}_{x}'] for x in ('UpperArm_a', 'Forearm_a', 'Hand_a')); goal = it[:, ha] + np.stack([lift * .5, 0 * f, lift], -1); A1, A2 = leg_ik(t[:, ua], goal, q[:, ua], q[:, fo], iq[:, ha], np.zeros(3), np.linalg.norm(tgt.t[fo]), np.linalg.norm(tgt.t[ha]), t[:, fo] - (t[:, ua] + t[:, ha]) / 2)
            for n, p, x in ((f'{s}_UpperArm_a', q[:, ix[tgt.par(f'{s}_UpperArm_a')]], A1), (f'{s}_Forearm_a', A1, A2), (f'{s}_Hand_a', A2, iq[:, ha])): r[n][:, :4] = norm(qmul(qinv(p), x))
    if c.get('carry'):
        from weapon import carry; carry(tgt, r, **{**c['carry'], 'lag': .25, 'down': .4, 'front': np.array([1.6, 0, .2]) if move == 'matra' else None})
    return tgt, signs(r)

if __name__ == '__main__':
    moves = [a for a in sys.argv[1:] if a in MOVES] or list(MOVES)
    for who in [a for a in sys.argv[1:] if a in CFG] or list(CFG):
        for v in moves:
            t, o = perform(who, v); np.savez(f'{A}/tracks/{who}-{v}.npz', **o); N = len(o['Trans']); Q, T = t.fk(o, N); print(who, v, N, 'hip %.0f..%.0f' % (T[:, t.ix['C_Hip_a'], 2].min(), T[:, t.ix['C_Hip_a'], 2].max()), 'toe %.0f..%.0f' % (T[:, t.ix['L_Toe_a'], 2].min(), T[:, t.ix['L_Toe_a'], 2].max()))
