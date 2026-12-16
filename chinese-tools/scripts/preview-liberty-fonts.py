from pathlib import Path
import re
import sys

from PIL import Image, ImageDraw, ImageFont, ImageOps
from importlib import import_module

text_blocks = import_module('convert-liberty-chinese').text_blocks
if len(sys.argv) != 5:
    raise SystemExit("Usage: preview-liberty-fonts.py PATCH_ROOT ATLAS_PNG PINGFANG_TTC OUTPUT_PNG")
root, atlas_path, ping, output = map(Path, sys.argv[1:])
chars = set()
for folder in ('', 'TLAD', 'TBoGT'):
    b = (root/folder/'common/text/american.gxt').read_bytes()
    for lo, hi in text_blocks(b):
        chars.update(c for c in b[lo:hi].decode('utf-16le') if ord(c) >= 160)
mapping = {c: i+128 for i, c in enumerate(sorted(chars))}
atlas = Image.open(atlas_path).convert('RGBA').getchannel('A')
new = ImageFont.truetype(str(ping), 35, index=3)
assert new.getname() == ('PingFang SC', 'Regular')

def glyph(ch, alternative):
    if ch not in mapping and not 32 <= ord(ch) < 160:
        raise ValueError(ch)
    if not alternative or ord(ch) < 160:
        i = mapping.get(ch, ord(ch)-32)
        x, y = i%99*41, i//99*41
        return atlas.crop((x,y,x+41,y+41))
    tile = Image.new('L', (41,41))
    ImageDraw.Draw(tile).text((3,33), ch, font=new, fill=255, anchor='ls')
    return tile

def line(im, at, text, size, alt, ink):
    x,y = at
    for c in text:
        a = glyph(c, alt).resize((size,size), Image.Resampling.LANCZOS)
        im.paste(ink, (round(x),y,round(x)+size,y+size), a)
        x += size * (0.48 if ord(c) < 160 else 0.93)

im = Image.new('RGB', (1120,388), '#17191c')
d = ImageDraw.Draw(im)
ui = lambda n: ImageFont.truetype(str(ping), n, index=3)
d.text((28,19), 'GTA IV 中文字体对比', font=ui(27), fill='#f3f4f4')
for i, (title, note) in enumerate((('A · 现版黑体', 'Heiti TC Medium · 现有字库'),('B · 苹方简体', 'PingFang SC Regular · 平滑边缘、统一基线'))):
    x = 28+540*i
    d.rounded_rectangle((x,66,x+524,360), radius=12, fill='#25282d')
    d.text((x+16,82), title, font=ui(23), fill='#f3f4f4')
    d.text((x+16,117), note, font=ui(15), fill='#b7bdc5')
    d.text((x+16,157), '菜单样例', font=ui(14), fill='#b7bdc5')
    line(im,(x+16,183),'地图　设置　继续游戏',33,i,'#efe5ab')
    d.rectangle((x+16,236,x+508,237), fill='#464c53')
    d.text((x+16,252), '字幕样例', font=ui(14), fill='#b7bdc5')
    line(im,(x+16,282),'尼科，你到了吗？我在路口等你。',24,i,'#f2f2f2')
im.save(output)
