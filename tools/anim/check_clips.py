"""Check the built clips for what a game test found wrong on 2026-12-21: python check_clips.py [<the pak's Work folder>]
1. The game's loader reads every new package from the right places: after each export it rounds its position up to the alignment in the container
   header (top 4 bits of the size). With 0 there it crashed on load.
2. When the hit comes, the clip has carried the fist to where a target stands: on party members the game skips Kid G's distance correction.
3. The root is turned as in the battle clips. The game moves the character along the root's own axes: with the cutscene clip's root, half a turn round,
   Red XIII dashed away from his target.
4. Up close, where the game stops the character's root short of the target, the lean brings the knuckles to it.
5. The swing sounds name Kid G's sound bank themselves, and the clip's package imports it: a character sound notify looks in the character's own.
And for the other enemies' moves, before any game test:
6. Every sound names that enemy's bank and is in it; every effect is in that enemy's pack, on a socket the character has, made smaller for the giants.
7. Nobody leaves the spot; Doom comes when the free hand is thrust out in front; the smile faces the enemy when it takes effect and the scowl's back does;
   the frog's song comes head down, and the breath, the beam, the lightning and the missiles with the body thrown forward."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clip import Clip
from make_clip import A, BANK, DRAGON, FX, GI, KEEPER, ZOLOM, MOVES, NAME, PKG, RATE, WHO, load, main_export, prop, simple
from pack import package_id
from retarget import CFG, free
from rig import Skel, qinv, qmul, qrot
from zen import container_header, parse
AHEAD = 45                                                                    # cm at most between the knuckles and the middle of a human-sized target, where the game stops the root
REACH = 230                                                                   # cm in front of where the move began, fist at the first frame of the hit

def loader(work):
    back = work + '/readback/'; listed = container_header(open(glob.glob(back + 'chunks/*0a')[0], 'rb').read())[0]; n = 0
    for chunk, path in json.load(open(back + 'manifest.json'))['chunk_paths'].items():
        i = int.from_bytes(bytes.fromhex(chunk[:16]), 'little')
        if i not in listed: continue
        x = open(back + 'chunks/' + chunk, 'rb').read(); p = parse(x); shift = listed[i][0] >> 60; assert listed[i][0] & (1 << 60) - 1 == len(x), path; at = 0; n += 1
        for e, kind in p['entries']:
            if kind != 1: continue
            off, size = p['exports'][e][:2]; assert at == off - p['head'][3], f'{path}: export {e} is not where the loader looks'
            assert not shift or size % (1 << shift) == 0, f'{path}: export {e} is not aligned'; at += size
        m = next((m for m in MOVES.values() if m['clip'] in path), None)
        if m: assert shift == 4 and package_id(BANK[m['of']]) in listed[i][4], f'{path}: alignment {shift}, or the enemy\'s sound bank is not imported'
    return n

def clip(who):
    cid, folder, side = WHO[who]; j = load(f'{A}/build/json/{who}-back.json'); hit, sounds = None, []
    for n in prop(j['Exports'][main_export(j)]['Data'], 'Notifies')['Value']:
        d = {q['Name']: simple(q) for q in n['Value']}; e = j['Exports'][(d['Notify'] or d['NotifyStateClass']) - 1]; c = j['Imports'][-e['ClassIndex'] - 1]['ObjectName']
        if c == 'EndAnimNotifyStateBattleDamage': hit = float(d['EndLink']['LinkValue']) - float(d['Duration'])
        if c == 'EndAnimNotifyPlayCharacterSound':
            x = {q['Name']: simple(q) for q in e['Data']}; assert x['bDedicatedAction'] is True; b = j['Imports'][-x['DedicatedActionSound'] - 1]; assert j['Imports'][-b['OuterIndex'] - 1]['ObjectName'] == PKG; sounds.append(x['SoundName'])
    assert len(sounds) == 2 and hit, (sounds, hit)
    s = Skel(cid + '_00'); c = Clip(f'{A}/build/End/Content/Motion/Player/{folder}/Battle00/{NAME}'); k = c.decode(); t = {s.names[b]: k[:, i] for i, b in enumerate(c.tracks)}; _, T = s.fk(t, len(k))
    assert np.abs(np.abs((t['Trans'][:, :4] * [-.5, .5, -.5, .5]).sum(1)) - 1).max() < 1e-4, f'{who}: the root is turned, so the game would carry him another way than the clip does'
    f = int(np.ceil(hit * RATE)); fist = T[f, s.ix.get(side + '_Middle_b', s.ix[side + '_Hand_a']), 0] - T[0, s.ix['Trans'], 0]; assert fist >= REACH, f'{who}: the fist is only {fist:.0f} cm out when the hit comes'
    r = T[f, s.ix['Trans'], 0] - T[0, s.ix['Trans'], 0]; gap = CFG[who]['stop'] - (fist - r); assert gap <= AHEAD, f'{who}: the knuckles stop {gap:.0f} cm from the middle of a target'
    return round(float(fist)), round(float(gap))

def words(path):
    """Every name in a package's two files."""
    return b''.join(open(path + x, 'rb').read() for x in ('.uasset', '.uexp') if os.path.exists(path + x))

def other(who, move):
    """Checks 6 and 7; returns what the move does at the moment it takes effect."""
    cid, folder, _ = WHO[who]; m = MOVES[move]; j = load(f'{A}/build/json/{who}-{move}-back.json'); bank = BANK[m['of']]; root = f'{A}/legacy/packs2/End/Content'; sounds = words(root + bank[5:]); pack = words(root + (FX % m['of'])[5:] + f"Build/{m['of']}_Effect__Pack")
    model = open(next(iter(glob.glob(f'{A}/export/End/Content/Character/Player/{cid}_00_*/Model/{cid}_00.uemodel'))), 'rb').read(); hit = None; count = [0, 0]
    for n in prop(j['Exports'][main_export(j)]['Data'], 'Notifies')['Value']:
        d = {q['Name']: simple(q) for q in n['Value']}; e = j['Exports'][(d['Notify'] or d['NotifyStateClass']) - 1]; c = j['Imports'][-e['ClassIndex'] - 1]['ObjectName']; x = {q['Name']: simple(q) for q in e['Data']} if isinstance(e['Data'], list) else {}
        if c == 'EndAnimNotifyStateBattleDamage':
            ids = x.get('DamageSourceIDs') or None; assert ids == ({'0': '?_02'} if move == 'smile' or move == 'beta' and hit is not None else None), x; hit = hit or float(d['EndLink']['LinkValue']) - float(d['Duration'])
        if 'CharacterSound' in c: b = j['Imports'][-x['DedicatedActionSound'] - 1]; assert x['bDedicatedAction'] is True and j['Imports'][-b['OuterIndex'] - 1]['ObjectName'] == bank and x['SoundName'].encode() in sounds, x; count[0] += 1
        if 'NiagaraEffect' in c:
            q = x['m_NiagaraCreateParams']; f = q['m_NiagaraParameterInfo']['m_Template']['m_Template']['AssetPath']['AssetName'].split('.')[1]; size = q['m_Scale']['m_Scale']['X']; assert f.encode() in pack and q['m_SocketName'].encode() in model and (size < .5) == (m['of'] in (GI, DRAGON, KEEPER, ZOLOM)), (f, q['m_SocketName'], size); count[1] += 1
    s = Skel(cid + '_00'); c = Clip(f"{A}/build/End/Content/Motion/Player/{folder}/Battle00/{m['clip']}"); k = c.decode(); t = {s.names[b]: k[:, i] for i, b in enumerate(c.tracks)}; Q, T = s.fk(t, len(k)); f = int(np.ceil(hit * RATE)); assert np.ptp(T[:, s.ix['Trans']], 0).max() < .1, f'{who} {move}: the root moves'
    assert np.abs(np.abs((t['Trans'][:, :4] * [-.5, .5, -.5, .5]).sum(1)) - 1).max() < 1e-4, f'{who} {move}: the root is turned'
    if move == 'doom': h = T[:, s.ix[free(CFG[who]) + '_Hand_a'], 0] - T[:, s.ix['C_Hip_a'], 0]; assert h[f] > .85 * h.max() and count == [4, 2], (who, h[f], h.max(), count); return round(float(h[f]))
    head = T[f, s.ix['C_Head_a']] - T[f, s.ix['C_Hip_a']]; size = np.linalg.norm(s.rt[s.ix['C_Head_a']] - s.rt[s.ix['C_Hip_a']]); assert count == dict(frog=[6, 2], fire=[2, 1], trine=[8, 2], beta=[5, 1], matra=[4, 8]).get(move, count), (who, move, count)
    if move == 'frog': up = qrot(qmul(Q[f, s.ix['C_Hip_a']], qinv(Q[0, s.ix['C_Hip_a']])), np.array([0, 0, 1.]))[2]; assert up < -.6, (who, up); return round(float(np.degrees(np.arccos(up))))   # not head below hips: Red XIII's spine is level
    if move in ('fire', 'trine', 'beta', 'matra'): assert head[0] > .15 * size, (who, move, head); return round(float(head[0]))
    side = T[f, s.ix['R_UpperLeg_a']] - T[f, s.ix['L_UpperLeg_a']]; ahead = float(np.degrees(np.arctan2(-side[0], side[1]))); off = abs(ahead) if move == 'smile' else 180 - abs(ahead); assert off < 35 and count == [4, 2 if move == 'smile' else 1], (who, move, ahead, count); return round(ahead)

if __name__ == '__main__':
    print('fist at the hit: cm from the start, cm left to the middle of a close target:', {w: clip(w) for w in WHO})
    for v, said in (('doom', 'hand ahead of the hips when Doom comes, cm'), ('smile', 'turned from the enemy when it shows, deg'), ('scowl', 'the same for the scowl'), ('frog', 'body turned over when the song comes, deg'), *((x, 'head ahead of the hips when it comes, cm') for x in ('fire', 'trine', 'beta', 'matra'))): print(f'{v}: {said}:', {w: other(w, v) for w in WHO})
    if len(sys.argv) > 1: print('packages read as the loader reads them:', loader(sys.argv[1]))
