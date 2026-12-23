"""Skeleton maths in game space (cm, Z up, quats xyzw)."""
import json
import numpy as np
from paths import WORK as A
def qmul(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float); x1, y1, z1, w1 = np.moveaxis(a, -1, 0); x2, y2, z2, w2 = np.moveaxis(b, -1, 0)
    return np.stack([w1*x2 + x1*w2 + y1*z2 - z1*y2, w1*y2 - x1*z2 + y1*w2 + z1*x2, w1*z2 + x1*y2 - y1*x2 + z1*w2, w1*w2 - x1*x2 - y1*y2 - z1*z2], -1)
def qinv(q): return np.asarray(q, float) * [-1, -1, -1, 1]
def qrot(q, v):
    q, v = np.asarray(q, float), np.asarray(v, float); u, w = q[..., :3], q[..., 3:]; t = 2 * np.cross(u, v); return v + w * t + np.cross(u, t)
def norm(q): return q / np.linalg.norm(q, axis=-1, keepdims=True)
def slerp(a, b, t):
    a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); d = (a * b).sum(-1, keepdims=True); b = np.where(d < 0, -b, b); d = np.clip(np.abs(d), 0, 1)
    th = np.arccos(d); s = np.sin(th); t = np.asarray(t, float)[..., None] if np.ndim(t) else t
    return norm(np.where(s < 1e-5, a + (b - a) * t, (np.sin((1 - t) * th) * a + np.sin(t * th) * b) / np.where(s < 1e-5, 1, s)))
def angle(a, b): return 2 * np.degrees(np.arccos(np.clip(np.abs((np.asarray(a) * np.asarray(b)).sum(-1)), 0, 1)))
class Skel:
    def __init__(self, cid, kind='_Skeleton'):
        b = json.load(open(f'{A}/export/{cid}{kind}.bones.json')); self.names = [x['name'] for x in b]; self.ix = {n: i for i, n in enumerate(self.names)}
        self.parent = [x['parent'] for x in b]; self.q = norm(np.array([x['q'] for x in b], float)); self.t = np.array([x['t'] for x in b], float)
        self.rq, self.rt = self.fk({}, 1); self.rq, self.rt = self.rq[0], self.rt[0]
    def par(self, n): p = self.parent[self.ix[n]]; return self.names[p] if p >= 0 else None
    def fk(self, tr, n, root_motion=True):
        """World rotations and positions for tracks {bone: (frames, >=7)}; the root's constant rotation is dropped, as the game does."""
        Q = np.zeros((n, len(self.names), 4)); T = np.zeros((n, len(self.names), 3))
        for i, name in enumerate(self.names):
            v = tr.get(name); q = np.tile(self.q[i], (n, 1)) if v is None else v[:, :4]; t = np.tile(self.t[i], (n, 1)) if v is None else v[:, 4:7]
            if name == 'Trans': q = np.tile([0, 0, 0, 1.], (n, 1)); t = t if root_motion else t * 0
            p = self.parent[i]
            if p < 0: Q[:, i], T[:, i] = q, t
            else: Q[:, i] = norm(qmul(Q[:, p], q)); T[:, i] = T[:, p] + qrot(Q[:, p], t)
        return Q, T
def tracks(name): z = np.load(f'{A}/tracks/{name}.npz'); return {k: z[k].astype(float) for k in z.files}
