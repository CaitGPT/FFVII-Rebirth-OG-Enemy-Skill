"""Build a party member's version of an enemy clip as a Rebirth AnimSequence, without Unreal.
python make_clip.py <config...|all> [punch|doom|smile|scowl|frog|fire|trine|beta|matra ...]   ->  build/End/Content/Motion/Player/<set>/Battle00/<clip>.uasset/.uexp
MOVES lists the clips; without a move, all are built. The rest of this text is about the first, Kid G's punch.
Bones come from tracks/<config>-<move>.npz (retarget.py, doom.py, roulette.py, frog.py, beast.py). Skeleton, compression settings and battle voice come from the character's own
B_AtkBurst01_0; the player's cancel and idle notifies from Cloud's; the swishes from Kid G's punch. Kid G's distance correction is left out: the game
skips it for party members (its first check), so the clip's own root carries the punch to the target (retarget.py, lunge). The hit window is .1 s (his
is .075) and opens as the fist gets there, not at the start of the dash. A character sound notify looks for its sound in the character's own bank,
where Kid G's swishes aren't, so ours name his bank themselves (bDedicatedAction and DedicatedActionSound)."""
import base64, copy, json, os, struct, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clip import ACL, Clip
from notifies import load, main_export, prop, simple
from retarget import CFG, free as free_hand
from rig import A, Skel, qmul, tracks

from paths import MAPPINGS as MAP, UASSETGUI as GUI
RIGHT = '?_02'                                                                # the right-handed punch's damage row: ability id + _02 (R_Middle_b)
NAME, RATE = 'B_AtkGoblinPunch01', 30
GOBLIN, GI, FACES, FROG, DRAGON, KEEPER, ZOLOM, SWEEPER = 'EN0201_Goblin', 'EB2140_GiNattak', 'EN2226_2Faced', 'EN2233_TouchMe', 'EN2202_Dragon', 'EB2000_MateriaKeeper', 'EB2010_MidgarZolom', 'EN1001_Sweeper'       # whose effects and sounds a move uses
FX = '/Game/Effect/Character/Enemy/%s/'
MOVES = {'punch': dict(clip=NAME, frames=66, of=GOBLIN), 'doom': dict(clip='B_AtkGiDoom01', frames=79, of=GI),
         'smile': dict(clip='B_AtkRouletteSmile01', frames=76, of=FACES), 'scowl': dict(clip='B_AtkRouletteScowl01', frames=76, of=FACES),
         'frog': dict(clip='B_AtkFrogTune01', frames=85, of=FROG), 'fire': dict(clip='B_AtkIncinerate01', frames=84, of=DRAGON), 'trine': dict(clip='B_AtkTrine01', frames=90, of=KEEPER),
         'beta': dict(clip='B_AtkBeta01', frames=108, of=ZOLOM), 'matra': dict(clip='B_AtkSaturation01', frames=84, of=SWEEPER)}
WHO = {'cloud': ('PC0000', 'PC0000_Cloud', 'L'), 'barret': ('PC0001', 'PC0001_Barret', 'L'), 'tifa': ('PC0002', 'PC0002_Tifa', 'R'), 'aerith': ('PC0003', 'PC0003_Aerith', 'L'),
       'redxiii': ('PC0004', 'PC0004_RedXIII', 'R'), 'yuffie': ('PC0005', 'PC0005_Yuffie', 'L'), 'caitsith': ('PC0007', 'PC0007_CaitSith', 'L'),
       'zack': ('PC0009', 'PC0009_Zack', 'L'), 'sephiroth': ('PC0010', 'PC0010_Sephiroth', 'R')}
HIT = .755, .1                                                                # the hit window: start and length in seconds
BANK = {GOBLIN: '/Game/Sound/SE/Character/Enemy/SE_EN0201_00_Goblin_StandardEnd2', GI: '/Game/Sound/SE/Character/Enemy/SE_EB2140_00_GiNattak_Standard',
        FACES: '/Game/Sound/SE/Character/Enemy/SE_EN2226_00_2Faced_StandardEnd2', FROG: '/Game/Sound/SE/Character/Enemy/SE_EN2233_00_TouchMe_StandardEnd2',
        DRAGON: '/Game/Sound/SE/Character/Enemy/SE_EN2202_00_Dragon_StandardEnd2', KEEPER: '/Game/Sound/SE/Character/Enemy/SE_EB2000_00_MateriaKeeper_Standard',
        ZOLOM: '/Game/Sound/SE/Character/Enemy/SE_EB2010_00_MidgarZolom_Standard', SWEEPER: '/Game/Sound/SE/Character/Enemy/SE_EN1001_Sweeper'}
PKG = BANK[GOBLIN]
def sound_import(PKG): return {'NameMap': [PKG, PKG.rsplit('/', 1)[1], '/Script/SQEXSEAD', 'SQEXSEADSound', '/Script/CoreUObject', 'Package'], 'Imports': [
    {'$type': 'UAssetAPI.Import, UAssetAPI', 'ObjectName': PKG.rsplit('/', 1)[1], 'OuterIndex': -2, 'ClassPackage': '/Script/SQEXSEAD', 'ClassName': 'SQEXSEADSound', 'PackageName': None, 'bImportOptional': False},
    {'$type': 'UAssetAPI.Import, UAssetAPI', 'ObjectName': PKG, 'OuterIndex': 0, 'ClassPackage': '/Script/CoreUObject', 'ClassName': 'Package', 'PackageName': None, 'bImportOptional': False}]}
HASH = bytes.fromhex('30af2f905494f406')                                      # the ACL codec's name hash, the same in every clip read so far

def setv(p, v): p['Value'] = '+0' if v == 0 and 'Float' in p['$type'] else v; p['IsZero'] = v in (0, False) and not isinstance(v, str)

def gui(*a):
    if os.path.exists(a[2]): os.remove(a[2])
    r = subprocess.run([GUI, *a], capture_output=True, text=True, timeout=120); assert os.path.exists(a[2]), f'UAssetGUI {a[0]} wrote nothing (it hides errors; a name missing from the NameMap does this)'

def value(kind, name, v):
    return {'$type': f'UAssetAPI.PropertyTypes.Objects.{kind}PropertyData, UAssetAPI', 'Name': name, 'ArrayIndex': 0, 'PropertyGuid': None, 'IsZero': False, 'PropertyTagFlags': 'None',
            'PropertyTypeName': None, 'PropertyTagExtensions': 'NoExtension', 'Value': v}

class Package:
    """Grows a package's imports and exports from pieces of other packages' JSON."""
    def __init__(self, template, folder, clip):
        self.j = copy.deepcopy(template); self.j['Imports'], self.j['Exports'] = [], []; self.src = template; self.key = {}; self.names = set(template['NameMap']); self.path = f'/Game/{folder}/{clip}'
    def imp(self, src, i):                                                    # i is negative; returns the new index
        x = src['Imports'][-i - 1]; outer = self.imp(src, x['OuterIndex']) if x['OuterIndex'] < 0 else 0; k = (x['ClassName'], x['ObjectName'], outer)
        if k not in self.key:
            y = copy.deepcopy(x); y['OuterIndex'] = outer; self.j['Imports'].append(y); self.key[k] = -len(self.j['Imports']); self.names |= set(src['NameMap'])
        return self.key[k]
    def exp(self, src, e, name):
        e = copy.deepcopy(e); e['ObjectName'] = name
        for k in ('ClassIndex', 'TemplateIndex'): e[k] = self.imp(src, e[k])
        self.j['Exports'].append(e); return len(self.j['Exports']), e

def notify_proto(src, cls, nth=0):
    m = src['Exports'][main_export(src)]
    for n in prop(m['Data'], 'Notifies')['Value']:
        d = {q['Name']: q for q in n['Value']}; o = d['Notify']['Value'] or d['NotifyStateClass']['Value']; e = src['Exports'][o - 1]
        if src['Imports'][-e['ClassIndex'] - 1]['ObjectName'] == cls:
            if nth == 0: return n, e
            nth -= 1
    raise KeyError(cls)

def bones(name, sk, move):
    """ACL bytes, the tracks' bone indices, and the tracks as sent to the encoder."""
    FRAMES = MOVES[move]['frames']; t = tracks(f'{name}-{move}'); order = [n for n in t if n in sk.ix]; assert order[0] == 'Trans' and len(order) == len(t), set(t) - set(order)
    k = np.stack([t[n] for n in order], 1); assert k.shape[0] == FRAMES
    if k.shape[2] < 10: k = np.concatenate([k, np.ones((*k.shape[:2], 10 - k.shape[2]))], 2)
    k[..., :4] /= np.linalg.norm(k[..., :4], axis=-1, keepdims=True); at = {n: i for i, n in enumerate(order)}
    head = b''.join(struct.pack('<iif7f', sk.parent[i], at.get(n, -1), 3.0, *sk.q[i], *sk.t[i]) for i, n in enumerate(sk.names))
    with tempfile.TemporaryDirectory() as d:
        a, o = os.path.join(d, 'a'), os.path.join(d, 'o'); open(a, 'wb').write(struct.pack('<IIIf', len(sk.names), len(order), FRAMES, RATE) + head + k.astype('<f4').tobytes())
        r = subprocess.run([ACL, 'encode', a, o], capture_output=True, text=True); assert r.returncode == 0, r.stdout + r.stderr; print(' ', r.stdout.strip()); return open(o, 'rb').read(), [sk.ix[n] for n in order], k

def native(guid, acl, idx, props, FRAMES):
    """The block after the properties: UAnimSequence::Serialize's memory-mapped branch. props is their size, so the pointers land 16-aligned."""
    pad = -(props + 16 + 12) % 16; body = acl + bytes(-len(acl) % 16)
    b = struct.pack('<QII', 48 << 1 | 1, len(acl), len(acl)) + struct.pack('<QII', 0, 0, 0) + HASH + bytes(8) + body
    b = guid + struct.pack('<IIHH', len(b), 65536, 16, pad) + bytes(pad) + b
    b += bytes(12) + b'\x01\x00' + struct.pack('<IIi', 1, len(idx) * FRAMES * 28, len(idx)) + struct.pack(f'<{len(idx)}i', *idx) + struct.pack('<iII', 0, FRAMES, 0)
    return b + bytes(-(props + len(b)) % 16)

def build(who, move='punch'):
    NAME, FRAMES, of = (MOVES[move][k] for k in ('clip', 'frames', 'of')); PKG = BANK[of]
    cid, folder, side = WHO[who]; own, cloud, kid = load(f'{A}/json/{cid}-B_AtkBurst01_0.json'), load(f'{A}/json/PC0000-B_AtkBurst01_0.json'), load(f'{A}/json/goblin-B_AtkGoblinPunch01.json')
    print(who, move); sk = Skel(cid + '_00'); acl, idx, sent = bones(who, sk, move); length = (FRAMES - 1) / RATE; m0 = own['Exports'][main_export(own)]; guid = Clip(f'{A}/legacy/burst01/End/Content/Motion/Player/{folder}/Battle00/B_AtkBurst01_0').guid
    pk = Package(own, f'Motion/Player/{folder}/Battle00', NAME); mi, m = pk.exp(own, m0, NAME); notes = []
    for p in m['Data']:
        if 'ObjectPropertyData' in p['$type'] and p['Value']: p['Value'] = pk.imp(own, p['Value'])
    setv(prop(m['Data'], 'NumFrames'), FRAMES); setv(prop(m['Data'], 'SequenceLength'), float(np.float32(length)))
    tm = prop(m['Data'], 'TrackToSkeletonMapTable'); one = tm['Value'][1]; tm['Value'] = []
    for i, b in enumerate(idx): x = copy.deepcopy(one); x['Name'] = str(i); setv(x['Value'][0], b); x['IsZero'] = False; tm['Value'].append(x)

    def add(src, cls, t, dur=0., nth=0, **params):
        n, e = notify_proto(src, cls, nth); n = copy.deepcopy(n); i, e = pk.exp(src, e, f'{cls}_{sum(cls == c for c, _ in notes)}'); notes.append((cls, n)); e['OuterIndex'] = mi
        for k, v in params.items():
            q = prop(e['Data'], k)
            if v is None:
                if q: e['Data'].remove(q)
            else: assert q, (cls, k, [z['Name'] for z in e['Data']]); setv(q, v); pk.names.add(v) if isinstance(v, str) else None
        e['SerializationBeforeSerializationDependencies'] = []; e['CreateBeforeSerializationDependencies'] = []; e['CreateBeforeCreateDependencies'] = [mi]; e['SerializationBeforeCreateDependencies'] = [e['ClassIndex'], e['TemplateIndex']]
        for q in n['Value']:
            nm = q['Name']
            if nm in ('Notify', 'NotifyStateClass'): setv(q, i if q['Value'] else 0)
            elif nm == 'Duration': setv(q, float(np.float32(dur)))
            elif nm == 'EndLink':
                for z in q['Value']: fix(z, t + dur)
            else: fix(q, t)
    def swish(nth, t):
        """Kid G's own swing sound, from his own sound bank."""
        add(kid, 'EndAnimNotifyPlayCharacterSound', t, nth=nth, AttachPointName=arm); own_bank()
    def own_bank():
        """Name the enemy's sound bank in the sound notify just added; by itself the notify looks in the performer's."""
        e = pk.j['Exports'][-1]; bank = pk.imp(sound_import(PKG), -1); s = prop(e['Data'], 'SoundRef')
        e['Data'] += [value('Bool', 'bDedicatedAction', True), value('Object', 'DedicatedActionSound', bank)]; pk.names |= {'bDedicatedAction', 'DedicatedActionSound', 'BoolProperty', 'ObjectProperty'}
        if s: x = f"{PKG}.{PKG.rsplit('/', 1)[1]}"; s['Value']['AssetPath']['AssetName'] = x; pk.names.add(x)
        e['SerializationBeforeCreateDependencies'].append(bank)
    # The game plays an effect's sound with it (the one of the same name) for an enemy's own effects and a party skill's, by where they come from.
    # An enemy's effect on a party member gets none (recordings of 2026-12-22), so the FX_ sounds are named here too.
    def sound(name, t, at='C_Hip_a'): add(kid, 'EndAnimNotifyPlayCharacterSound', t, SoundName=name, AttachPointName=at); own_bank()
    def hum(name, t, dur):
        """A looping sound of the enemy's, for as long as it lasts."""
        add(load(f'{A}/json/twoface-B_AtkRouletteChance01.json'), 'EndAnimNotifyStatePlayCharacterSound', t, dur, SoundName=name); own_bank()
    def effect(name, t, dur, socket='Body_Center01', scale=1.):
        """One of the enemy's effects on the character. Gi Nattak is eight metres tall, so his need a smaller scale."""
        src = load(f'{A}/json/ginattak-B_AtkDoom01.json'); add(src, 'AnimNotifyState_EndTimedNiagaraEffect', t, dur); e = pk.j['Exports'][-1]; q = prop(e['Data'], 'm_NiagaraCreateParams')['Value']; path = f"{FX % of}Particle/{name}.{name}"
        inner = prop(prop(q, 'm_NiagaraParameterInfo')['Value'], 'm_Template')['Value'][0]['Value']['AssetPath']; inner['AssetName'] = path; s = prop(q, 'm_SocketName'); s['Value'] = socket; off = prop(q, 'm_LocationOffset'); size = copy.deepcopy(off); size['Name'] = 'm_Scale'; q.remove(off)
        v = size['Value'][0]; v['Name'] = 'm_Scale'; v['Value'].update({k: float(np.float32(scale)) for k in 'XYZ'}); v['IsZero'] = size['IsZero'] = False; q.append(size); pk.names |= {path, socket, 'm_Scale'}
    def fix(q, t):
        if q['Name'] == 'LinkValue': setv(q, float(np.float32(t)))
        elif q['Name'] == 'SegmentLength' and not q['IsZero']: setv(q, float(np.float32(length)))
        elif q['Name'] == 'LinkedSequence' and q['Value']: q['Value'] = mi

    def hit(t, dur, right=False):
        """The hit: the ability's own damage row, or the one named after it with _02."""
        if not right: add(kid, 'EndAnimNotifyStateBattleDamage', t, dur)
        else: add(cloud, 'EndAnimNotifyStateBattleDamage', t, dur); q = prop(pk.j['Exports'][-1]['Data'], 'DamageSourceIDs')['Value'][0]; setv(q, RIGHT); pk.names.add(RIGHT)
    def free(t): add(cloud, 'EndAnimNotifyBattleCancelDodge', t); add(cloud, 'EndAnimNotifyBattleAbilityCancel', t + .001); add(cloud, 'EndAnimNotifyBattleCancelGuard', t + .07)
    def punch():
        swish(0, 0)
        add(cloud, 'EndAnimNotifyStateBattleTargetCorrectionDirection', 0, .46)
        add(own, 'EndAnimNotifyPlayVoice', .5)
        add(cloud, 'EndAnimNotifyStateBattleTargetCorrectionDirection', .56, .1, nth=1)      # face a target that moved, just before the dash (True Strike does)
        swish(1, .641)
        add(cloud, 'EndAnimNotifyBattleDamageAttributeAssist', .73)
        hit(*HIT, right=side == 'R')                                          # no source named: the ability's own, on L_Middle_b
        free(.95); return 1.8 if red else 1.95
    def doom():
        """Gi Nattak's beats at our times (doom.py): mask on 0.3-0.6 s, roar 0.7-1.2, hand up 1.6, thrust 1.83, where his script gives Doom."""
        hand = free_hand(CFG[who]) + '_Hand_a'; sound('SE_EB2140_B_AtkDoom01_mask', .13, hand); effect('FX_EB2140_Doom_Eye_01', .2, .7, 'Face_Eyes01', .3)
        add(cloud, 'EndAnimNotifyStateBattleTargetCorrectionDirection', 0, .46)
        sound('SE_EB2140_B_AtkDoom01_shout', .6); effect('FX_EB2140_Doom_Body_01', .6, 1.3, 'Body_Center01', .3); add(own, 'EndAnimNotifyPlayVoice', .66)
        add(cloud, 'EndAnimNotifyStateBattleTargetCorrectionDirection', 1.4, .2, nth=1)
        sound('SE_EB2140_B_AtkMagic01_2_move', 1.63, hand); hit(1.83, .1); sound('FX_EB2140_Doom_Hit_01', 1.9); free(2.0); return 2.5
    def roulette(face):
        """Two Face's hum while it turns, the aura of the face that shows, and that face's own last act: the healing mist, or the bomb, which the
        damage row sets off at the target."""
        smile = face == 'smile'; add(cloud, 'EndAnimNotifyStateBattleTargetCorrectionDirection', 0, .23); hum('SE_EN2226_B_AtkRouletteChance01_Body01_Loop', .2, 1.2)
        effect('FX_EN2226_RouletteFront_Begin_01' if smile else 'FX_EN2226_RouletteBack_Begin_01', 1.4, 1.); add(own, 'EndAnimNotifyPlayVoice', 1.45)
        sound('FX_EN2226_RouletteFront_Begin_01' if smile else 'FX_EN2226_RouletteBack_Begin_01', 1.4)
        if smile: effect('FX_EN2226_HeelMist_Area_01', 1.5, 1., 'Trans'); sound('SE_EN2226_HeelMist01_Swish01', 1.5); sound('FX_EN2226_HeelMist_Area_01', 1.52)
        else: sound('SE_EN2226_0006_Bomb01', 1.5); sound('FX_EN2226_Bomb_Exp_01', 1.58)
        hit(1.55, .1, right=smile); free(1.75); return 2.4
    def aim(): add(cloud, 'EndAnimNotifyStateBattleTargetCorrectionDirection', 0, .46)
    def frog():
        """The frog's own times, 7 frames later: the flips, and the howl at 1.36 s, head down."""
        aim(); sound('SE_EN2233_Kick_Swish02', .28); effect('FX_EN2233_FroggySong_Body_01', .28, 1.1, 'Face_Mouth01', 1.5)
        for t in (.59, .82, 1.03): sound('SE_EN2233_FrogExtract_Swish', t)
        sound('SE_EN2233_Sing_Howl01', 1.36); effect('FX_EN2233_FroggySong_Body_02', 1.39, .34, 'Body_Neck01', 1.5); add(own, 'EndAnimNotifyPlayVoice', 1.4); hit(1.5, .1); sound('SE_EN2233_FroggySong_Exp_01', 1.55); free(2.35); return 2.7
    def fire():
        aim(); effect('FX_EN2202_FireBreath_Charge_01', .4, .7, 'Face_Mouth01', .35); sound('SE_EN2202_B_AtkFireBreath01_Breath01', .3); add(own, 'EndAnimNotifyPlayVoice', 1.0)
        sound('SE_EN2202_B_AtkFireBreath01_Breath02', 1.08); hit(1.12, .95); free(2.25); return 2.65
    def trine():
        aim(); effect('FX_EB2000_Trine_Charge_02', .85, .85, 'VFX_OverHead01', .3); sound('SE_EB2000_0027_laser_roar', .9); add(own, 'EndAnimNotifyPlayVoice', 1.65); sound('SE_EB2000_0017_JumpSwosh', 1.66)
        hum('FX_EB2000_Trine_Charge_02_loop', .85, .85); hum('FX_EB2000_Trine_Shot_01_loop', 1.75, .4); sound('FX_EB2000_Trine_Pyramid_02', 1.88)
        for k in range(3): sound('FX_EB2000_Trine_Hit_01', 1.92 + .35 * k)                            # its three bolts, .35 s apart in the damage row
        effect('FX_EB2000_Trine_Shot_01', 1.75, .4, 'VFX_OverHead01', .3); hit(1.85, .1); free(2.2); return 2.85
    def beta():
        """The beam is only seen; the blaze it lights at the target, the row ending in _02, does the harm."""
        aim(); sound('SE_EB2010_CollectPoison', .1); effect('FX_EB2010_Beta_Charge_01', 1.0, 1.0, 'Face_Mouth01', .12); add(cloud, 'EndAnimNotifyStateBattleTargetCorrectionDirection', 1.8, .15, nth=1); add(own, 'EndAnimNotifyPlayVoice', 2.0); hit(2.07, .65); hit(2.3, .1, right=True)
        hum('FX_EB2010_Beta_Charge_01_loop', 1.0, 1.0); hum('FX_EB2010_Beta_Beam_01_loop', 2.07, .65); sound('FX_EB2010_Beta_Hit_01', 2.4); sound('FX_EB2010_Beta_HeatExp_01', 2.45); free(3.0); return 3.45
    def matra():
        aim(); sound('Chargeattack_mot_kamae', .1); sound('Chargeattack_mot_steam', .4); add(own, 'EndAnimNotifyPlayVoice', .68); sound('SE_EN1001_B_AtkCharge01_0_Fire01', .73); hit(.75, .1)
        for k in range(8): effect('FX_EN1001_MatraMagic_Muzzle_01', .75 + k * .083, .25, 'Body_Chest01', .5)
        sound('Chargeattack_mot_end', 1.75); free(1.8); return 2.65
    red = who == 'redxiii'; arm = f'{side}_UpperArm_a'
    add(cloud, 'AnimNotify_EndModifyLookAt', 0, length)
    if who == 'redxiii': add(own, 'AnimNotify_EndEmotion', 0, 1.7)
    elif who != 'caitsith':                                                   # Cait Sith's own clips set no emotions
        add(cloud, 'AnimNotify_EndEmotion', 0, .62, Emotion='F_Attack01'); add(cloud, 'AnimNotify_EndEmotion', .62, .75, nth=1); add(cloud, 'AnimNotify_EndEmotion', 1.37, .79, nth=2, Emotion='F_Serious01')
    HITS = dict(punch=punch, doom=doom, smile=lambda: roulette('smile'), scowl=lambda: roulette('scowl'), frog=frog, fire=fire, trine=trine, beta=beta, matra=matra); end = HITS[move]()
    if who == 'cloud': add(cloud, 'EndAnimNotifyBattleOffensiveModeIdleConnection', end - .034)
    add(cloud, 'EndAnimNotifyBattleStateChange', end)
    nv = prop(m['Data'], 'Notifies'); nv['Value'] = [n for _, n in notes]
    for i, n in enumerate(nv['Value']): n['Name'] = str(i)
    refs = [p['Value'] for p in m['Data'] if 'ObjectPropertyData' in p['$type']]
    m['CreateBeforeSerializationDependencies'] = list(range(2, len(notes) + 2)); m['SerializationBeforeCreateDependencies'] = [*refs, m['ClassIndex'], m['TemplateIndex']]

    j = pk.j; j['FolderName'] = pk.path; j['DependsMap'] = [[] for _ in j['Exports']]; j['Generations'][0]['ExportCount'] = len(j['Exports']); j['OtherAssetsFailedToAccess'] = []; j['NameMap'] = []
    text = json.dumps(j); names = [n for n in sorted(pk.names) if f'"{n}"' in text or f'"{n}_' in text] + [NAME, pk.path]; j['NameMap'] = list(dict.fromkeys(names)); j['Generations'][0]['NameCount'] = j['NamesReferencedFromExportDataCount'] = len(j['NameMap'])
    out = f'{A}/build/End/Content/Motion/Player/{folder}/Battle00'; os.makedirs(out, exist_ok=True); tmp = f'{A}/build/json'; os.makedirs(tmp, exist_ok=True); tag = who if move == 'punch' else f'{who}-{move}'; js, back, ua = f'{tmp}/{tag}.json', f'{tmp}/{tag}-back.json', f'{out}/{NAME}.uasset'
    m['Extras'] = base64.b64encode(native(guid, acl, idx, 0, FRAMES)).decode()
    for _ in range(2):                                                        # second pass: property sizes are known, so the padding can be right
        json.dump(j, open(js, 'w', encoding='utf-8')); gui('fromjson', js, ua, MAP); gui('tojson', ua, back, 'VER_UE4_26', MAP); r = load(back)
        for e, x in zip(j['Exports'], r['Exports']):
            size = x['SerialSize'] - len(base64.b64decode(e['Extras'] or '')); e['Extras'] = base64.b64encode(native(guid, acl, idx, size, FRAMES) if e is m else bytes(-size % 16)).decode()
    r = load(back); assert all(x['SerialSize'] % 16 == 0 for x in r['Exports']), [x['SerialSize'] for x in r['Exports']]
    c = Clip(ua[:-7]); k = c.decode(); assert c.tracks == idx and c.frames == FRAMES and c.guid == guid and c.ptr % 16 == 0
    ang = 2 * np.degrees(np.arccos(np.clip(np.abs((k[..., :4] * sent[..., :4]).sum(-1)), 0, 1))).max(); print('  decoded back: worst bone %.3f deg, %.3f cm' % (ang, np.abs(k[..., 4:7] - sent[..., 4:7]).max()), '| bytes', len(c.data), '| imports', len(r['Imports']), 'exports', len(r['Exports']))

if __name__ == '__main__':
    moves = [a for a in sys.argv[1:] if a in MOVES] or list(MOVES); who = [a for a in sys.argv[1:] if a in WHO] or list(WHO)
    for w in who:
        for v in moves: build(w, v)
