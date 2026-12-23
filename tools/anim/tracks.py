"""Decode a clip to {bone: (frames, 10)} with bone names, saved as .npz for Blender's Python."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clip import Clip
from paths import WORK as A
def tracks(path, cid):
    c = Clip(path); k = c.decode(); s = json.load(open(f'{A}/export/{cid}_Skeleton.bones.json'))
    return {s[b]['name']: k[:, i] for i, b in enumerate(c.tracks)}, c
if __name__ == '__main__':
    t, c = tracks(sys.argv[1], sys.argv[2]); os.makedirs(A + '/tracks', exist_ok=True)
    o = f'{A}/tracks/{os.path.basename(sys.argv[1])}.npz'; np.savez(o, **t); print(o, c.note)
