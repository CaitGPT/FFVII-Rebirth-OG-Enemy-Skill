"""Retarget Kid G's Goblin Punch onto a party member, by bone name, in game space.
python retarget.py <config name>    writes tracks/<out>.npz with the target clip's full track list.
Method: world orientations are copied bone by bone (both rigs run +X along the bone), the spine is spread over the target's extra vertebra,
hips and feet are scaled to the target's legs, planted feet are locked in the world, and the legs are solved with two-bone IK."""
import json, sys
from rig import *
from weapon import carry
SRC, N = 'B_AtkGoblinPunch01', 66
CFG = {
 # base: a clip of the target's own that supplies everything Kid G has no track for (grip, weapon, clothes); fist: (clip, frame, side)
 'cloud': dict(cid='PC0000_00', mirror=True, base=('B_Idle01_1', 0), fist=('B_Ability05_2_2', 56, 'L'), stop=178, dash=1.4, carry=dict(side='R', length=161, back=24)),
 'barret': dict(cid='PC0001_00', mirror=True, base=('Barret-idle', 0), fist=('Barret-B_Ability02_2', 22, 'L'), stop=128, dash=1.4),
 'tifa': dict(cid='PC0002_00', mirror=False, base=('Tifa-idle', 0), fist=('Tifa-B_Ability06_2', 28, 'R'), fist2=('Tifa-B_Ability04_2', 17, 'L'), stop=128, dash=1.4),
 'aerith': dict(cid='PC0003_00', mirror=True, base=('Aerith-idle', 0), fist=('Aerith-B_Ability01_0', 8, 'L'), stop=178, dash=1.4, carry=dict(side='R', length=83, back=83, down=.5)),
 'yuffie': dict(cid='PC0005_00', mirror=True, base=('Yuffie-idle', 0), fist=('Yuffie-B_Ability05_2_2', 7, 'L'), stop=158, dash=1.4, carry=dict(side='R', length=61, back=45)),
 'redxiii': dict(cid='PC0004_00', mirror=False, base=('Red-0_power', 113), upright=('Red-0_power', 113), idle='RedXIII-idle', rear=(0, 9, 44, 54), stop=131, dash=1.2),
 'caitsith': dict(cid='PC0007_00', mirror=True, base=('CaitSith-idle', 0), fist=('CaitSith-B_Idle01_0', 4, 'L'), stop=108, dash=1.0, carry=dict(side='R', length=28, back=0)),
 # guests that other mods put in the party; Sephiroth's sword is in his left hand, so he punches with the right, as Kid G does
 'zack': dict(cid='PC0009_00', mirror=True, base=('Zack-B_Idle01_1', 0), fist=('Zack-B_SAttack03_0', 23, 'L'), stop=178, dash=1.4, carry=dict(side='R', length=161, back=24)),
 'sephiroth': dict(cid='PC0010_00', mirror=False, base=('Sephiroth-B_Idle01_1', 0), fist=('Sephiroth-B_NAttack02_0', 7, 'R'), stop=178, dash=1.4, carry=dict(side='L', length=217, back=33, floor_cost=.2)),
}
M = np.array([1., -1, 1])
def mq(q): return np.asarray(q) * [-1, 1, -1, 1]                              # reflect a rotation across the left/right plane
def free(c): return 'R' if c.get('carry', {}).get('side') == 'L' else 'L'          # the hand without the weapon
def swap(n): return {'L_': 'R_', 'R_': 'L_'}.get(n[:2], n[:2]) + n[2:]

def source(mirror):
    s = Skel('EN0201_00'); t = tracks(SRC); Q, T = s.fk(t, N); out = {}
    for n in t:
        o = swap(n) if mirror else n; i, j = s.ix[o], s.ix[n]
        if mirror: c = qmul(qinv(mq(s.rq[i])), s.rq[j]); out[n] = (norm(qmul(mq(Q[:, i]), c)), T[:, i] * M)   # c: this bone's fixed left/right axis difference
        else: out[n] = (Q[:, i], T[:, i].copy())
    return s, out

def smooth(v, w=5):
    k = np.hanning(w + 2)[1:-1]; k /= k.sum(); p = np.pad(v, ((w // 2, w // 2), (0, 0)), 'edge'); return np.stack([np.convolve(p[:, i], k, 'valid') for i in range(v.shape[1])], 1)

def frame_from_x(x, up):
    """Rotation whose +X is x and whose remaining axes stay as close as possible to those of the reference rotation 'up'."""
    a = qrot(up, np.array([1., 0, 0])); c = np.cross(a, x); d = (a * x).sum(-1, keepdims=True); return norm(qmul(norm(np.concatenate([c, 1 + d], -1)), up))

def retarget(name):
    c = CFG[name]; tgt = Skel(c['cid']); g, S = source(c['mirror']); W = {}; ix = tgt.ix
    RQ, RT = tgt.rq, tgt.rt
    if c.get('upright'):                                                      # stand on his own upright pose instead of the bind pose, turned to face forward
        u = {n: v[[c['upright'][1]]] for n, v in tracks(c['upright'][0]).items()}; uq, ut = tgt.fk(u, 1, False); f = np.cross(ut[0, ix['R_UpperLeg_a']] - ut[0, ix['L_UpperLeg_a']], [0, 0, 1.])
        a = np.arctan2(f[1], f[0]); y = np.array([0, 0, np.sin(-a / 2), np.cos(-a / 2)]); RQ = norm(qmul(y, uq[0])); RT = qrot(y, ut[0]); print('upright reference turned by %.0f deg' % np.degrees(-a))
    delta = lambda b: qmul(S[b][0], qinv(g.rq[g.ix[b]])); rest = lambda b: RQ[ix[b]]
    chain = ['C_Spine_a', 'C_Spine_b', 'C_Spine_c'] + (['C_Spine_d'] if 'C_Spine_d' in ix else []); D = [delta(b) for b in ('C_Spine_a', 'C_Spine_b', 'C_Spine_c')]
    for i, b in enumerate(chain):                                             # rest-relative: anatomical differences stay with the target
        u = i * 2 / (len(chain) - 1); k = min(int(u), 1); W[b] = norm(qmul(slerp(D[k], D[k + 1], u - k), rest(b)))
    for b in ('C_Hip_a', 'C_Neck_a', 'C_Head_a', 'L_Shoulder_a', 'R_Shoulder_a', 'L_Foot_a', 'R_Foot_a', 'L_Toe_a', 'R_Toe_a'): W[b] = norm(qmul(delta(b), rest(b)))
    for s in 'LR':                                                            # limbs: the direction itself is the pose, so copy it as it is
        for b in ('UpperArm_a', 'Forearm_a', 'Hand_a', 'UpperLeg_a', 'Foreleg_a'):
            n = f'{s}_{b}'; W[n] = S[n][0]
            if c.get('upright'): W[n] = frame_from_x(qrot(S[n][0], np.array([1., 0, 0])), norm(qmul(delta(n), rest(n))))
        if c.get('upright'): W[s + '_Hand_a'] = norm(qmul(W[s + '_Forearm_a'], qmul(qinv(rest(s + '_Forearm_a')), rest(s + '_Hand_a'))))
    if 'C_Neck_b' in ix: W['C_Neck_b'] = norm(qmul(slerp(delta('C_Neck_a'), delta('C_Head_a'), .5), rest('C_Neck_b')))
    # legs and root
    toe0 = {s: RT[ix[s + '_Toe_a']] for s in 'LR'}; gtoe0 = {s: g.rt[g.ix[s + '_Toe_a']] for s in 'LR'}
    k = (RT[ix['C_Hip_a'], 2] - toe0['L'][2]) / (g.rt[g.ix['C_Hip_a'], 2] - gtoe0['L'][2]); root, hip = S['Trans'][1], S['C_Hip_a'][1]
    pivot = np.zeros((N, 3)); a, b = root[20, 0], root[30, 0]                 # the dash (frames 20-30, both feet off their marks) is scaled on its own
    pivot[:, 0] = np.clip((root[:, 0] - a) / (b - a), 0, 1) * 357.4; pivot[:20, 0] = 0; pivot[30:, 0] = 357.4
    base = pivot * c['dash']; P = lambda v: (v - pivot) * k + base
    HIP = P(hip); HIP[:, 2] = toe0['L'][2] + k * (hip[:, 2] - gtoe0['L'][2]); TOE = {}
    for s in 'LR':
        toe, ul = S[s + '_Toe_a'][1], g.t[g.ix[s + '_UpperLeg_a']]
        off = qrot(W['C_Hip_a'], tgt.t[ix[s + '_UpperLeg_a']] - k * ul); off[:, 2] = 0
        v = np.linalg.norm(np.gradient(toe - pivot, axis=0), axis=1); down = (v < 1.6) & (toe[:, 2] < gtoe0[s][2] + 3.5); o = off.copy(); runs = []; i = 0
        while i < N:                                                          # hold the sideways offset still while the foot is planted
            if down[i]:
                j = i
                while j + 1 < N and down[j + 1]: j += 1
                if j - i >= 3: runs.append((i, j)); o[i:j + 1] = off[i:j + 1].mean(0)
                i = j
            i += 1
        q = P(S[s + '_Foot_a'][1]) + smooth(o, 7) + qrot(W[s + '_Foot_a'], tgt.t[ix[s + '_Toe_a']])   # scaled from the ankles: Kid G's shoes are huge
        q[:, 2] = toe0[s][2] + np.maximum(0, toe[:, 2] - gtoe0[s][2]) * k * .8
        fix = np.zeros((N, 3)); known = np.zeros(N, bool)
        for i, j in runs: m = q[i:j + 1].mean(0); fix[i:j + 1, :2] = (m - q[i:j + 1])[:, :2]; known[i:j + 1] = True
        if runs:                                                              # fade the correction in and out between plants
            for a_ in range(2): fix[:, a_] = np.interp(np.arange(N), np.arange(N)[known], fix[known, a_])
        q += fix
        TOE[s] = q; print(s, 'foot planted in frames', runs)
    reach = {}
    for s in 'LR':
        toe_local = tgt.t[ix[s + '_Toe_a']]; ank = TOE[s] - qrot(W[s + '_Foot_a'], toe_local); reach[s] = ank
    l1, l2 = np.linalg.norm(tgt.t[ix['L_Foreleg_a']]), np.linalg.norm(tgt.t[ix['L_Foot_a']])
    HIP0 = HIP[:, 2].copy()
    for _ in range(20):                                                       # lower the hips where a leg can't reach its mark
        drop = np.zeros(N)
        for s in 'LR':
            hj = HIP + qrot(W['C_Hip_a'], tgt.t[ix[s + '_UpperLeg_a']]); d = np.linalg.norm(reach[s] - hj, axis=1); drop = np.maximum(drop, d - (l1 + l2) * .995)
        if drop.max() < .05: break
        HIP[:, 2] -= np.maximum(smooth(drop[:, None], 5)[:, 0], drop) + (drop > .05) * .3
    print('hips lowered for reach by at most', round(float((HIP0 - HIP[:, 2]).max()), 1), 'cm')
    for s in 'LR':
        hj = HIP + qrot(W['C_Hip_a'], tgt.t[ix[s + '_UpperLeg_a']]); v = reach[s] - hj; d = np.linalg.norm(v, axis=1, keepdims=True); d_ = np.clip(d, abs(l1 - l2) + 1, (l1 + l2) * .999); n = v / d
        th = qrot(W[s + '_UpperLeg_a'], np.array([1., 0, 0])); sh = qrot(W[s + '_Foreleg_a'], np.array([1., 0, 0])); knee = th * l1 - n * ((th * l1) * n).sum(-1, keepdims=True)
        w = np.linalg.norm(knee, axis=1, keepdims=True); fwd = qrot(W['C_Hip_a'], qrot(qinv(rest('C_Hip_a')), np.array([1., 0, 0]))); fwd = fwd - n * (fwd * n).sum(-1, keepdims=True)
        pole = knee + fwd * np.clip(4 - w, 0, 4); pole /= np.linalg.norm(pole, axis=1, keepdims=True)
        ca = (l1**2 + d_**2 - l2**2) / (2 * l1 * d_); x1 = n * ca + pole * np.sqrt(np.clip(1 - ca**2, 0, 1)); x2 = n * d_ - x1 * l1; x2 /= np.linalg.norm(x2, axis=1, keepdims=True)
        W[s + '_UpperLeg_a'] = frame_from_x(x1, W[s + '_UpperLeg_a']); W[s + '_Foreleg_a'] = frame_from_x(x2, W[s + '_Foreleg_a'])
    # to local tracks
    ROOT = P(root); ROOT[:, 2] = 0; ROOT -= ROOT[0] * [1, 0, 0]; HIP -= P(root)[0] * [1, 0, 0]
    b0 = tracks(c['base'][0]); out = {n: np.tile(v[c['base'][1]], (N, 1)) for n, v in b0.items()}
    for ff in (c.get('fist'), c.get('fist2')):
        if not ff: continue
        f = tracks(ff[0]); out.update({n: np.tile(v[ff[1]], (N, 1)) for n, v in f.items() if n[:2] == ff[2] + '_' and any(x in n for x in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb'))})
    out['Trans'][:, 4:7] = ROOT; out['C_Hip_a'][:, :4] = W['C_Hip_a']; out['C_Hip_a'][:, 4:7] = HIP - ROOT
    for n in tgt.names:
        if n in W and n != 'C_Hip_a':
            p = tgt.par(n); assert p in W, (n, p); out[n][:, :4] = norm(qmul(qinv(W[p]), W[n])); out[n][:, 4:7] = tgt.t[ix[n]]; out[n][:, 7:] = 1
    if c.get('carry'): carry(tgt, out, **c['carry'])
    for v in out.values():                                                    # keep quaternion signs continuous
        s = np.sign((v[1:, :4] * v[:-1, :4]).sum(1)); s[s == 0] = 1; v[1:, :4] *= np.cumprod(s)[:, None]
    if c.get('upright'): out = on_fours(tgt, c, out, W, l1, l2)
    lunge(out); lean(tgt, out, c)
    o = f'{A}/tracks/{name}-punch.npz'; np.savez(o, **out); print(o, 'scale', round(k, 2), 'tracks', len(out), 'root travel', ROOT[-1].round(0), 'max', ROOT.max(0).round(0)); return tgt, out

def lunge(out, back=.6, dash=100., ease=.4):
    """Carry the punch to the target. Kid G hops back, then a "distance correction" marker pulls him up to his target; the game skips that marker
    for party members, so on them the fist would only be 1 m from where they stood when the hit comes (True Strike's clip moves 1 m before its hit,
    Infinity's End 3 m). So the hop back is shortened (frames 1-11), the dash gains 1 m before the hit (frames 19-23), and part of it is given back in the
    rest of the dash (frames 25-30). Only the root moves, and only while the feet do, so the poses and the planted feet stay as they are."""
    x = out['Trans'][:, 4].copy(); f = np.arange(N); ss = lambda a, b: np.clip((f - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((f - a) / (b - a), 0, 1))
    b = -back * min(x[11:20].mean(), 0); add = b * ss(1, 11) + dash * ss(19, 23) - ease * (b + dash) * ss(25, 30); out['Trans'][:, 4] = x + add
    assert (np.diff(out['Trans'][19:33, 4]) > -.5).all(), 'the dash runs backwards'
    print('lunge: hop back', round(-(x + add)[11:20].mean()), 'cm, at the hit', (x + add)[23].round(), 'end', (x + add)[-1].round())

def lean(tgt, out, c, deep=35):
    """Let the fist reach a target the game keeps the character away from. It stops each party member's root a fixed distance (stop, cm, measured in game)
    from a human-sized enemy: 180 for Cloud and Aerith, who hold long weapons. Kid G's fist is only 80 cm ahead of his root, so the burst showed on the
    target while the fist was half a metre short. Around the hit the root now keeps a steady distance behind the hips, enough to bring the knuckles to
    `deep` cm from the target's middle. The body's path is unchanged; only where the root is on it. The game's own clips lean up to 32 cm the same way."""
    f = np.arange(N); hit = 23; ss = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1)); _, T = tgt.fk(out, N); x = out['Trans'][:, 4].copy()
    hip = T[:, tgt.ix['C_Hip_a'], 0]; h = c['fist'][2] if c.get('fist') else 'R'; fist = T[hit, tgt.ix.get(h + '_Middle_b', tgt.ix[h + '_Hand_a']), 0] - hip[hit]
    lead = max(c['stop'] - deep - fist, hip[hit] - x[hit]); g = ss((f - 18) / 4) * (1 - ss((f - 27) / 11)); new = x + g * (hip - lead - x)
    new[14:] = np.maximum.accumulate(new[14:])                                # Kid G's hips sway back a little after the hit; the root waits instead
    out['Trans'][:, 4] = new; out['C_Hip_a'][:, 4] += x - new
    print('lean: hips %.0f cm ahead of the root at the hit (%.0f before), fist %.0f, target at %d' % (lead, hip[hit] - x[hit], fist + lead, c['stop']))

def leg_ik(hj, toe_w, thigh, shin, foot, toe_local, l1, l2, pole):
    """Thigh and shin world rotations that put the ball of the foot on toe_w, bending towards pole."""
    v = toe_w - qrot(foot, toe_local) - hj; d = np.linalg.norm(v, axis=1, keepdims=True); n = v / d; d = np.clip(d, abs(l1 - l2) + 1, (l1 + l2) * .999); p = pole - n * (pole * n).sum(-1, keepdims=True); p /= np.linalg.norm(p, axis=1, keepdims=True)
    ca = (l1**2 + d**2 - l2**2) / (2 * l1 * d); x1 = n * ca + p * np.sqrt(np.clip(1 - ca**2, 0, 1)); x2 = n * d - x1 * l1; x2 /= np.linalg.norm(x2, axis=1, keepdims=True); return frame_from_x(x1, thigh), frame_from_x(x2, shin)

def on_fours(tgt, c, out, W, l1, l2):
    """Red XIII: start on all fours in his battle stance, rear up into the wind-up, and drop back where Kid G squats."""
    ix = tgt.ix; idle = {n: np.tile(v[0], (N, 1)) for n, v in tracks(c['idle']).items()}; up = {n: out.get(n, idle[n]).copy() for n in idle}
    a, b, d, e = c['rear']; f = np.arange(N); ss = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1)); w = ss((f - a) / (b - a)) * (1 - ss((f - d) / (e - d)))
    R = up['Trans'][:, 4:7].copy(); end = R[50]; idle['Trans'][:, 4:7] = np.where(f[:, None] < 20, R[0], end); R2 = R.copy(); h = ss((f - d) / 6)[:, None]; R2 = R * (1 - h) + end * h   # stand still once he is on all fours
    iq, it = tgt.fk(idle, N); uq, ut = tgt.fk(up, N); toes = lambda T, i: (T[i, ix['L_Toe_a']] + T[i, ix['R_Toe_a']]) / 2
    s0, s1 = (toes(it, 0) - toes(ut, a)) * [1, 1, 0], (toes(it, N - 1) - toes(ut, 50)) * [1, 1, 0]; m = ss((f - 20) / 10)[:, None]; shift = s0 * (1 - m) + s1 * m   # step off from, and land on, his own hind footprints
    up['C_Hip_a'][:, 4:7] += shift; uq, ut = tgt.fk(up, N); r = {n: up[n].copy() for n in idle}
    for n in idle:
        if n == 'Trans': continue
        r[n][:, :4] = slerp(idle[n][:, :4], up[n][:, :4], w); r[n][:, 4:] = idle[n][:, 4:] * (1 - w)[:, None] + up[n][:, 4:] * w[:, None]
    hip = ix['C_Hip_a']; r['Trans'] = idle['Trans'].copy(); r['Trans'][:, 4:7] = R2; r['C_Hip_a'][:, 4:7] = it[:, hip] * (1 - w)[:, None] + ut[:, hip] * w[:, None] - R2
    q, t = tgt.fk(r, N)
    for s in 'LR':
        th, sh, ft, to = (ix[f'{s}_{x}'] for x in ('UpperLeg_a', 'Foreleg_a', 'Foot_a', 'Toe_a')); goal = it[:, to] * (1 - w)[:, None] + ut[:, to] * w[:, None]
        foot = slerp(iq[:, ft], uq[:, ft], w); pole = qrot(slerp(iq[:, th], uq[:, th], w), np.array([1., 0, 0])) * 0 + (t[:, sh] - (t[:, th] + t[:, ft]) / 2)
        A1, A2 = leg_ik(t[:, th], goal, q[:, th], q[:, sh], foot, tgt.t[to], l1, l2, pole); toe = slerp(iq[:, to], uq[:, to], w)
        r[f'{s}_UpperLeg_a'][:, :4] = norm(qmul(qinv(q[:, ix['C_Hip_a']]), A1)); r[f'{s}_Foreleg_a'][:, :4] = norm(qmul(qinv(A1), A2)); r[f'{s}_Foot_a'][:, :4] = norm(qmul(qinv(A2), foot)); r[f'{s}_Toe_a'][:, :4] = norm(qmul(qinv(foot), toe))
    q, t = tgt.fk(r, N); print('lowest paw or foot %.1f cm; idle paws at %.1f' % (min(t[:, ix[x], 2].min() for x in ('L_Hand_a', 'R_Hand_a', 'L_Toe_a', 'R_Toe_a')), it[0, ix['L_Hand_a'], 2]), 'upright weight', w[::5].round(2)); return r

if __name__ == '__main__':
    np.set_printoptions(precision=1, suppress=True, linewidth=150)
    for name in sys.argv[1:]:
        t, o = retarget(name); Q, T = t.fk(o, N); h = CFG[name]['fist'][2] if CFG[name].get('fist') else 'R'
        for f in range(0, N, 5): print(f, 'root', T[f, 0], 'hip', T[f, t.ix['C_Hip_a']], 'toeL', T[f, t.ix['L_Toe_a']], 'toeR', T[f, t.ix['R_Toe_a']], 'fist', T[f, t.ix[h + '_Hand_a']])
