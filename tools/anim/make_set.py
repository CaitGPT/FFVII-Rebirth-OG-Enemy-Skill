"""Add the new clips to each party member's motion set, and make the ability resources that load each enemy's effects and sounds.
python make_set.py   ->  build/End/Content/Motion/Player/<set>/Battle00.*  and  .../BattleAbilityResource/BattleAbilityResource_<name>.*"""
import copy, json, os
from make_clip import A, BANK, DRAGON, FACES, FROG, FX, GI, GOBLIN, KEEPER, MAP, SWEEPER, ZOLOM, MOVES, WHO, gui, load, main_export, prop

RES = {'GoblinPunch01': GOBLIN, 'GiDoom01': GI, 'Roulette01': FACES, 'FrogTune01': FROG, 'Incinerate01': DRAGON, 'Trine01': KEEPER, 'Beta01': ZOLOM, 'Saturation01': SWEEPER}          # resource row: whose effect pack and sound bank
CLIPS = [m['clip'] for m in MOVES.values()]

def write(j, path, tag):
    os.makedirs(os.path.dirname(path), exist_ok=True); j['NameMap'] = list(dict.fromkeys(j['NameMap'])); j['Generations'][0]['NameCount'] = j['NamesReferencedFromExportDataCount'] = len(j['NameMap']); js, back = f'{A}/build/json/{tag}.json', f'{A}/build/json/{tag}-back.json'
    json.dump(j, open(js, 'w', encoding='utf-8')); gui('fromjson', js, path, MAP); gui('tojson', path, back, 'VER_UE4_26', MAP); return load(back)

def add_clips(folder):
    j = load(f'{A}/json/set-{folder}.json'); e = j['Exports'][main_export(j)]; m = prop(e['Data'], 'AnimationAssets')['Value']; before = {k['Value']: v['Value'] for k, v in m}; assert not set(CLIPS) & set(before); pkg = {c: f'/Game/Motion/Player/{folder}/Battle00/{c}' for c in CLIPS}; first = copy.deepcopy(m[0])
    for c in CLIPS:
        j['Imports'] += [{**j['Imports'][0], 'ObjectName': c, 'OuterIndex': -(len(j['Imports']) + 2), 'ClassPackage': '/Script/Engine', 'ClassName': 'AnimSequence'}, {**j['Imports'][0], 'ObjectName': pkg[c], 'OuterIndex': 0, 'ClassPackage': '/Script/CoreUObject', 'ClassName': 'Package'}]
        n = -(len(j['Imports']) - 1); one = copy.deepcopy(first); one[0]['Value'] = c; one[1]['Value'] = n; m.append(one); e['SerializationBeforeCreateDependencies'].append(n); j['NameMap'] += [c, pkg[c]]
    r = write(j, f'{A}/build/End/Content/Motion/Player/{folder}/Battle00.uasset', f'set-{folder}'); after = {k['Value']: v['Value'] for k, v in prop(r['Exports'][0]['Data'], 'AnimationAssets')['Value']}
    imp = lambda x, i: (x['Imports'][-i - 1]['ObjectName'], x['Imports'][-x['Imports'][-i - 1]['OuterIndex'] - 1]['ObjectName']) if i else None
    o = load(f'{A}/json/set-{folder}.json'); assert {k: imp(o, v) for k, v in before.items()} == {k: imp(r, v) for k, v in after.items() if k not in CLIPS} and all(imp(r, after[c]) == (c, pkg[c]) for c in CLIPS); print(folder, len(before), '->', len(after), [imp(r, after[c])[0] for c in CLIPS])

def resource(res, of):
    pack, bank = f'{FX % of}Build/{of}_Effect__Pack', BANK[of]; t = json.dumps(load(f'{A}/json/res-EneSkill01.json')); leaf = lambda p: p.rsplit('/', 1)[1]
    for a, b in (('/Game/Effect/Ability/EneSkill01/Build/EneSkill01_Effect__Pack', pack), ('/Game/Sound/SE/Ability/CmdAbily_EneSkill01', bank), ('EneSkill01_Effect__Pack', leaf(pack)), ('CmdAbily_EneSkill01', leaf(bank)), ('EneSkill01', res)): t = t.replace(a, b)
    r = write(json.loads(t), f'{A}/build/End/Content/DataAsset/Game/BattleAbilityResource/BattleAbilityResource_{res}.uasset', 'resource'); print([x['ObjectName'] for x in r['Imports']], r['Exports'][0]['ObjectName'], r['FolderName'])

if __name__ == '__main__':
    for _, folder, _ in WHO.values(): add_clips(folder)
    for x in RES.items(): resource(*x)
