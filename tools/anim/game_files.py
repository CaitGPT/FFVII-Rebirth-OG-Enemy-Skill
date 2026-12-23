"""Read files out of the game's containers.
python game_files.py legacy <path filter> <folder under AnimWork> [Paks folder]   .uasset/.uexp pairs, as before cooking to IoStore
python game_files.py json <folder under AnimWork/legacy> <name filter>            those as UAssetGUI JSON, into AnimWork/json
python game_files.py vanilla                                                      what pack.py needs: the seven packed motion sets, every container header"""
import glob, os, subprocess, sys
from cityhash import cityhash64
from paths import GAME, MAPPINGS, RETOC, UASSETGUI, WORK, aes_key
SETS = ('PC0000_Cloud', 'PC0001_Barret', 'PC0002_Tifa', 'PC0003_Aerith', 'PC0004_RedXIII', 'PC0005_Yuffie', 'PC0007_CaitSith')
def retoc(*a): r = subprocess.run([RETOC, '-a', aes_key(), *a], capture_output=True, text=True); return r.returncode, r.stdout
def legacy(filt, out, paks=GAME): o = f'{WORK}/{out}'; os.makedirs(o, exist_ok=True); return retoc('to-legacy', '--version', 'UE4_26', '--no-shaders', '-f', filt, paks, o)
def to_json(folder, filt):
    for f in glob.glob(f'{WORK}/legacy/{folder}/**/*{filt}*.uasset', recursive=True): o = f'{WORK}/json/{folder}-{os.path.basename(f)[:-7]}.json'; subprocess.run([UASSETGUI, 'tojson', f, o, 'VER_UE4_26', MAPPINGS]); print(o if os.path.exists(o) else 'FAILED ' + f)
def vanilla():
    os.makedirs(WORK + '/vanilla/sets', exist_ok=True); os.makedirs(WORK + '/vanilla/headers', exist_ok=True)
    for s in SETS: c = cityhash64(f'/game/motion/player/{s.lower()}/battle00'.encode('utf-16le')).to_bytes(8, 'little').hex(); print(s, retoc('get', GAME, c + '00000002', f'{WORK}/vanilla/sets/{c}.bin')[0])
    for u in glob.glob(GAME + '/*.utoc'):
        c = next((l.split()[1] for l in retoc('list', u)[1].splitlines() if 'ContainerHeader' in l), None)
        if c: retoc('get', u, c, f'{WORK}/vanilla/headers/{os.path.basename(u)[:-5]}.bin')
if __name__ == '__main__': print(dict(legacy=legacy, json=to_json, vanilla=vanilla)[sys.argv[1]](*sys.argv[2:]))
