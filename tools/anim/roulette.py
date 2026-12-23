"""Two Face's Roulette on a party member: python roulette.py <config name...|all>    writes tracks/<who>-smile.npz and -scowl.npz
Two Face is a mask with wings and no body: Roulette turns it round its upright axis, a full turn in 4 frames, until one of its two faces is in front. The
party member takes the mask's part: arms out like its wings, the whole body turns as one, slows like a roulette wheel, and stops with the
face towards the enemy (smile) or with the back to it and a look over the shoulder (scowl)."""
import sys
from doom import FINGERS, frame_from_x, leg_ik, norm3, ss
from retarget import CFG
from rig import *
from weapon import carry
TURNS, SPIN = 3, (7, 43)                                                      # full turns, and the frames they take; the scowl stops half a turn earlier
N, STOP = 76, 43                                                              # STOP: the face shows and its outcome comes
OUT = (60, 75)

def yaw(face):
    """Degrees turned at each frame: up to speed at once, then slowing to the stop as a wheel does."""
    f = np.arange(N); total = 360 * TURNS - (180 if face == 'scowl' else 0); u = np.clip((f - SPIN[0]) / (SPIN[1] - SPIN[0]), 0, 1); a = (1 - (1 - u) ** 1.9) * total
    a = np.where(f < SPIN[0], -28 * ss(f / SPIN[0]), a - 28 * (1 - ss((f - SPIN[0]) / 5)))     # wind up a little the other way first
    if face == 'scowl': a = a + 180 * ss((f - OUT[0] + 3) / (OUT[1] - OUT[0] - 3))              # and turn on round to the enemy
    return np.radians(a)

def about(v): return np.stack([0 * v, 0 * v, np.sin(v / 2), np.cos(v / 2)], -1)

def perform(name, face):
    c = CFG[name]; tgt = Skel(c['cid']); ix = tgt.ix; red = bool(c.get('upright')); b0 = tracks(c['idle'] if red else c['base'][0]); f0 = 0 if red else c['base'][1]
    idle = {n: np.tile(v[f0], (N, 1)) for n, v in b0.items()}; idle['Trans'][:, 4:7] = 0; iq, it = tgt.fk(idle, N); f = np.arange(N); a = yaw(face); w = ss(f / 7) * (1 - ss((f - OUT[0]) / (OUT[1] - OUT[0])))
    out = {n: v.copy() for n, v in idle.items()}; h = ix['C_Hip_a']; mid = (it[0, ix['L_Toe_a']] + it[0, ix['R_Toe_a']]) / 2 * [1, 1, 0]
    if red: return leap(tgt, idle, iq, it, a, f, mid)
    # the standing pose: straight, on the left foot, the right one drawn up, arms out as the mask's wings
    size = np.linalg.norm(tgt.t[ix['L_Forearm_a']]) + np.linalg.norm(tgt.t[ix['L_Hand_a']]); l1, l2 = np.linalg.norm(tgt.t[ix['L_Foreleg_a']]), np.linalg.norm(tgt.t[ix['L_Foot_a']]); W = {}
    show = ss((f - STOP + 3) / 8); one = lambda v: np.tile(norm3(v), (N, 1)); X = np.array([1., 0, 0])
    for b in ('C_Hip_a', 'C_Spine_a', 'C_Spine_b', 'C_Spine_c', 'C_Spine_d', 'C_Neck_a', 'C_Neck_b', 'C_Head_a', 'L_Shoulder_a', 'R_Shoulder_a'):
        if b in ix: W[b] = np.tile(tgt.rq[ix[b]], (N, 1))
    tilt = lambda deg, axis: np.stack([np.sin(np.radians(deg) / 2) * axis[0], np.sin(np.radians(deg) / 2) * axis[1], np.sin(np.radians(deg) / 2) * axis[2], np.cos(np.radians(deg) / 2)], -1)
    chest = [b for b in ('C_Spine_b', 'C_Spine_c', 'C_Spine_d', 'C_Neck_a', 'C_Neck_b', 'C_Head_a', 'L_Shoulder_a', 'R_Shoulder_a') if b in W]
    lift = -9. * show if face == 'smile' else 14. * show                      # smile: chest up and arms open; scowl: hunched, and the head turned to look back
    for b in chest: W[b] = norm(qmul(tilt(lift, (0, 1, 0)), W[b]))
    if face == 'scowl':
        for b, d in (('C_Spine_c', 18), ('C_Spine_d', 26), ('L_Shoulder_a', 26), ('R_Shoulder_a', 26), ('C_Neck_a', 50), ('C_Neck_b', 66), ('C_Head_a', 84)):
            if b in W: W[b] = norm(qmul(tilt(d * show, (0, 0, 1)), W[b]))
    for s, m in (('L', -1), ('R', 1)):                                        # +Y is the character's right
        wing, bent = one([.12, m, .12]), one([.3, m, .3]); arms = {'smile': (one([.45, m, .05]), one([.75, .75 * m, .55])), 'scowl': (one([-.35, m * .8, -.75]), one([.45, m * .55, -.6]))}[face]
        for b, x0, x1 in (('UpperArm_a', wing, arms[0]), ('Forearm_a', bent, arms[1]), ('Hand_a', bent, arms[1])):
            d = x0 * (1 - show)[:, None] + x1 * show[:, None]; d /= np.linalg.norm(d, axis=1, keepdims=True); W[f'{s}_{b}'] = frame_from_x(d, np.tile(tgt.rq[ix[f'{s}_{b}']], (N, 1)))
    if face == 'scowl':                                                       # the arms belong to the turned chest
        for s in 'LR':
            for b in ('UpperArm_a', 'Forearm_a', 'Hand_a'): W[f'{s}_{b}'] = norm(qmul(tilt(26 * show, (0, 0, 1)), W[f'{s}_{b}']))
    leg = l1 + l2; hipz = it[0, ix['L_Toe_a'], 2] + tgt.rt[h, 2] - tgt.rt[ix['L_Toe_a'], 2]; HIP = np.tile([0., 0, hipz], (N, 1)); planted = ss((f - STOP + 4) / 7)   # the drawn-up foot comes down as the turn ends
    up = {n: out[n].copy() for n in out}; up['C_Hip_a'][:, :4] = W['C_Hip_a']; up['C_Hip_a'][:, 4:7] = HIP
    for n in tgt.names:
        if n in W and n != 'C_Hip_a': up[n][:, :4] = norm(qmul(qinv(W[tgt.par(n)]), W[n]))
    # blend with the stance, then turn everything about the middle of the feet
    r = {n: v.copy() for n, v in idle.items()}
    for n in idle:
        if n != 'Trans': r[n][:, :4] = slerp(idle[n][:, :4], up[n][:, :4], w)
    r['C_Hip_a'][:, 4:7] = it[:, h] * (1 - w)[:, None] + (HIP + mid) * w[:, None] - [0, 0, 3] * w[:, None]
    q, t = tgt.fk(r, N); y = about(a); goals = {}
    for s, m in (('L', -1), ('R', 1)):
        th, sh, ft, to = (ix[f'{s}_{x}'] for x in ('UpperLeg_a', 'Foreleg_a', 'Foot_a', 'Toe_a')); rest = lambda b: np.tile(tgt.rq[ix[f'{s}_{b}']], (N, 1)); stand = np.tile(mid + [4 if s == 'L' else -4, m * leg * .09, it[0, to, 2]], (N, 1))
        wide = np.tile(mid + [0, m * leg * .2, it[0, to, 2]], (N, 1)); stand = stand * (1 - planted)[:, None] + wide * planted[:, None]
        flat = slerp(np.tile(iq[0, ft], (N, 1)), rest('Foot_a'), w); toe = slerp(np.tile(iq[0, to], (N, 1)), rest('Toe_a'), w); goal = it[:, to] * (1 - w)[:, None] + stand * w[:, None]
        if s == 'R':                                                          # the free foot, drawn up beside the other knee (Aerith's less far: her skirt)
            k = (ss((f - 3) / 5) * (1 - planted))[:, None]; raised = np.tile(mid + [leg * .05, m * leg * .1, leg * (.42 if name != 'aerith' else .2)], (N, 1)); goal = goal * (1 - k) + raised * k; point = norm(qmul(tilt(np.full(N, 40.), (0, 1, 0)), flat)); flat = slerp(flat, point, k[:, 0])
        pole = np.tile([1., m * .25, 0], (N, 1)); A1, A2 = leg_ik(t[:, th], goal, q[:, th], q[:, sh], flat, tgt.t[to], l1, l2, pole); goals[s] = (A1, A2, flat, toe)
    for s in 'LR':
        A1, A2, foot, toe = goals[s]
        for n, p, x in (('UpperLeg_a', q[:, h], A1), ('Foreleg_a', A1, A2), ('Foot_a', A2, foot), ('Toe_a', foot, toe)): r[f'{s}_{n}'][:, :4] = norm(qmul(qinv(p), x))
    r['C_Hip_a'][:, 4:7] = mid + qrot(y, r['C_Hip_a'][:, 4:7] - mid); r['C_Hip_a'][:, :4] = norm(qmul(y, r['C_Hip_a'][:, :4]))
    if c.get('carry'): r = turn_weapon(tgt, r, c, y, mid, carry)
    return tgt, signs(r)

def signs(r):
    for v in r.values(): s = np.sign((v[1:, :4] * v[:-1, :4]).sum(1)); s[s == 0] = 1; v[1:, :4] *= np.cumprod(s)[:, None]
    return r

def turn_weapon(tgt, r, c, y, mid, carry):
    """The weapon is placed in the turning body's own frame: there it is nearly still, so it stays out along the arm for the whole spin."""
    h = r['C_Hip_a'].copy(); r['C_Hip_a'][:, 4:7] = mid + qrot(qinv(y), h[:, 4:7] - mid); r['C_Hip_a'][:, :4] = norm(qmul(qinv(y), h[:, :4])); carry(tgt, r, **{**c['carry'], 'lag': .2, 'down': .25}); r['C_Hip_a'] = h; return r

def leap(tgt, idle, iq, it, a, f, mid):
    """Red XIII has four feet on the ground, so he leaps and turns in the air, once less than the others."""
    r = {n: v.copy() for n, v in idle.items()}; h = 'C_Hip_a'; u = np.clip((f - SPIN[0] - 1) / (STOP - SPIN[0] - 1), 0, 1); high = 4 * u * (1 - u) * 95; crouch = -16 * (ss(f / 5) * (1 - ss((f - 6) / 4)) + ss((f - STOP + 1) / 3) * (1 - ss((f - STOP - 3) / 8))); body = it[0, tgt.ix[h]]
    centre = (it[0, tgt.ix['L_Toe_a']] + it[0, tgt.ix['R_Toe_a']] + it[0, tgt.ix['L_Hand_a']] + it[0, tgt.ix['R_Hand_a']]) / 4 * [1, 1, 0]; a = np.where(a > 0, a * (1 - 360 * np.pi / 180 / max(a[STOP], 1e-6) * (f <= STOP)) - 2 * np.pi * (f > STOP), a * 0); y = about(a)
    p = it[:, tgt.ix[h]].copy(); r[h][:, 4:7] = centre + qrot(y, p - centre) + np.stack([0 * high, 0 * high, high + crouch], -1); r[h][:, :4] = norm(qmul(y, r[h][:, :4]))
    tuck = ss((f - 8) / 6) * (1 - ss((f - STOP + 7) / 6)); q, t = tgt.fk(r, N)
    for s in 'LR':
        for x, y_, z, e, k in (('UpperLeg_a', 'Foreleg_a', 'Foot_a', 'Toe_a', .3), ('UpperArm_a', 'Forearm_a', 'Hand_a', None, .3)):
            th, sh, ft = (tgt.ix[f'{s}_{v}'] for v in (x, y_, z)); goal = t[:, ft] + (t[:, th] - t[:, ft]) * (k * tuck)[:, None] + np.stack([0 * high, 0 * high, -crouch], -1)
            A1, A2 = leg_ik(t[:, th], goal, q[:, th], q[:, sh], q[:, ft], np.zeros(3), np.linalg.norm(tgt.t[sh]), np.linalg.norm(tgt.t[ft]), t[:, sh] - (t[:, th] + t[:, ft]) / 2); par = tgt.ix[tgt.par(f'{s}_{x}')]
            for n, pq, v in ((x, q[:, par], A1), (y_, A1, A2), (z, A2, q[:, ft])): r[f'{s}_{n}'][:, :4] = norm(qmul(qinv(pq), v))
    return tgt, signs(r)

if __name__ == '__main__':
    np.set_printoptions(precision=0, suppress=True, linewidth=150)
    for who in (CFG if sys.argv[1:] == ['all'] else sys.argv[1:]):
        for face in ('smile', 'scowl'):
            t, o = perform(who, face); np.savez(f'{A}/tracks/{who}-{face}.npz', **o); Q, T = t.fk(o, N); lo = min(T[:, t.ix[x], 2].min() for x in ('L_Toe_a', 'R_Toe_a')); print(who, face, 'lowest toe %.0f, highest hip %.0f' % (lo, T[:, t.ix['C_Hip_a'], 2].max()))
