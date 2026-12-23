"""Machine paths for the animation scripts, from tools/build-config.local.json (see build-config.example.json)."""
import json, os
_c = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build-config.local.json'), encoding='utf-8-sig'))
def _p(k): return _c[k].replace('\\', '/')
WORK = _p('AnimWork')                    # everything made from the game's files: exports, clips, renders. Never in git.
ACLCLIP, RETOC, UASSETGUI = _p('Aclclip'), _p('Retoc'), _p('UAssetGUI'); MAPPINGS = _c['UAssetGUIMappings']; GAME = _p('GameRoot') + '/End/Content/Paks'
def aes_key():
    """The game's container key, from FModel's own settings. Never print it."""
    s = json.load(open(os.path.expandvars(r'%APPDATA%\FModel\AppSettings.json'), encoding='utf-8-sig')); return next(iter(s['PerDirectory'].values()))['AesKeys']['mainKey']
