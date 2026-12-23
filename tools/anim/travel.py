"""How far a clip carries its character: python travel.py <set/clip name> ...  (root track 'Trans', plus the hip) at each damage time."""
import sys, os, glob, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from notifies import load, main_export, prop, simple
from clip import Clip
from rig import A, Skel
def damage(j):
    o = []
    for n in prop(j['Exports'][main_export(j)]['Data'], 'Notifies')['Value']:
        d = {q['Name']: simple(q) for q in n['Value']}; i = d['Notify'] or d['NotifyStateClass']; c = j['Imports'][-j['Exports'][i - 1]['ClassIndex'] - 1]['ObjectName']
        if 'BattleDamage' in c and 'Assist' not in c: o.append(float(d['EndLink'].get('LinkValue') or 0) - float(d['Duration']))
    return o
for path in sys.argv[1:]:
    s = path.split('/')[-3]; sk = Skel(s[:6] + '_00'); c = Clip(path); k = c.decode(); j = load(glob.glob(f'{A}/json/lunge-{s}-{os.path.basename(path)}.json')[0]) if 'lunge' in path else load(f"{A}/build/json/{dict(PC0000_Cloud='cloud',PC0001_Barret='barret',PC0002_Tifa='tifa',PC0003_Aerith='aerith',PC0004_RedXIII='redxiii',PC0005_Yuffie='yuffie',PC0007_CaitSith='caitsith')[s]}-back.json")
    i = c.tracks.index(sk.ix['Trans']); r = k[:, i, 4:7]; f = [min(int(t * 30), len(r) - 1) for t in damage(j)]
    print(s, os.path.basename(path), 'frames', len(r), 'root start', r[0].round(0), 'at damage', [(q, r[q].round(0).tolist()) for q in f[:3]], 'end', r[-1].round(0), 'furthest', np.abs(r - r[0]).max(0).round(0))
