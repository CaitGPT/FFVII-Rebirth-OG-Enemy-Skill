"""List an AnimSequence's notifies with their parameters: python notifies.py <UAssetGUI json>..."""
import json, sys

def simple(p):
    v = p.get('Value')
    if isinstance(v, list) and v and isinstance(v[0], dict) and '$type' in v[0]: return {str(q['Name']): simple(q) for q in v}
    if isinstance(v, dict): return {k: x for k, x in v.items() if k != '$type'}
    return v

def load(path): return json.load(open(path, encoding='utf-8-sig'))
def main_export(j): return next(i for i, x in enumerate(j['Exports']) if x['OuterIndex'] == 0)
def prop(data, name): return next((p for p in data if p['Name'] == name), None)

if __name__ == '__main__':
    for path in sys.argv[1:]:
        j = load(path); m = j['Exports'][main_export(j)]; print('==', path, m['ObjectName'], [(p['Name'], simple(p)) for p in m['Data'] if p['Name'] not in ('Notifies', 'TrackToSkeletonMapTable')])
        for n in prop(m['Data'], 'Notifies')['Value']:
            d = {q['Name']: simple(q) for q in n['Value']}; o = d['Notify'] or d['NotifyStateClass']; e = j['Exports'][o - 1]; c = j['Imports'][-e['ClassIndex'] - 1]['ObjectName']
            print('  %.3f' % float(d['EndLink'].get('LinkValue') or 0), 'dur %.3f' % float(d['Duration']), c, (json.dumps({q['Name']: simple(q) for q in e['Data']})[:420] if isinstance(e['Data'], list) else 'raw %d bytes' % len(e['Data'])))
