import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_lib import *
clear(); y = -3.6
for cid, n, w in (('PC0001_00', 'Barret', 'WE0001_00'), ('PC0002_00', 'Tifa', None), ('PC0003_00', 'Aerith', 'WE0003_00'), ('PC0004_00', 'RedXIII', None), ('PC0005_00', 'Yuffie', 'WE0005_00'), ('PC0007_00', 'CaitSith', 'WE0007_00')):
    r = Rig(cid); r.arm.location.y = y; y += 1.45; z = np.load(f'{A}/tracks/{n}-idle.npz'); r.pose({k: z[k][0] for k in z.files if k != 'Trans'})
    if w: 
        arm, ms = load(w); v = np.array([(m.matrix_world @ x.co)[:] for m in ms for x in m.data.vertices]) * 100 * [1, -1, 1]; print('WEAPON', w, 'min', v.min(0).round(0), 'max', v.max(0).round(0), len(ms))
        c = arm.constraints.new('COPY_TRANSFORMS'); c.target = r.arm; c.subtarget = 'R_Weapon_a'
cam = stage(1500, 560); look(cam, (0, 0, .85), 13, 0, 8); shot(A + '/preview/lineup-front.jpg'); look(cam, (0, 0, .85), 13, 180, 8); shot(A + '/preview/lineup-back.jpg')
