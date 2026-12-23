#!/bin/bash
# render.sh <name> <step> <views> <WxH> <specs...>: Blender at Idle priority, then one contact sheet per view in preview/
T=$(cd "$(dirname "$0")" && pwd -W); eval "$(python -c "import json;c=json.load(open(r'$T/../build-config.local.json',encoding='utf-8-sig'));print('A=\"%s\"; B=\"%s\"'%tuple(c[k].replace(chr(92),'/') for k in ('AnimWork','Blender')))")"; N=$1; shift
rm -f $A/frames/$N/f-v*.jpg; mkdir -p $A/frames/$N
nice -n 19 $B -b --factory-startup --python-exit-code 3 -P $T/render_clip.py -- $A/frames/$N/f "$@" > $A/frames/$N/log.txt 2>&1 || { tail -20 $A/frames/$N/log.txt; exit 1; }
grep -E "worst|no texture|no material|^frames" $A/frames/$N/log.txt
for v in 0 1 2 3; do ls $A/frames/$N/f-v$v-*.jpg >/dev/null 2>&1 && python $T/strip.py $A/preview/$N-v$v.jpg ${COLS:-6} ${CELL:-320} 30 $A/frames/$N/f-v$v-*.jpg; done
true
