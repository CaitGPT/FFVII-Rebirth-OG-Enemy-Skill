"""strip.py <out.jpg> <columns> <cell width> <fps> <frames...>  Contact sheet of rendered frames, each labelled with its frame and time."""
import re, sys
from PIL import Image, ImageDraw, ImageFont
out, cols, w, fps = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]); fs = sys.argv[5:]; font = ImageFont.truetype('arial.ttf', 15)
ims = []
for f in fs:
    im = Image.open(f); im = im.resize((w, im.height * w // im.width)); n = int(re.findall(r'(\d+)\.jpg$', f)[0]); d = ImageDraw.Draw(im); t = f'{n}  {n / fps:.2f}s'
    d.rectangle((0, 0, 92, 20), fill=(0, 0, 0)); d.text((4, 2), t, fill=(255, 255, 255), font=font); ims.append(im)
h = ims[0].height; rows = -(-len(ims) // cols); s = Image.new('RGB', (cols * w, rows * h))
for i, im in enumerate(ims): s.paste(im, (i % cols * w, i // cols * h))
s.save(out, quality=88); print(out, s.size)
