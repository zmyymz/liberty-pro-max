"""Convert UTF-16 GTA IV GXT tables into the Liberty Pro Max CJK atlas format."""
import io
import re
import struct
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

u32 = lambda b, p: struct.unpack_from('<I', b, p)[0]
u16 = lambda b, p: struct.unpack_from('<H', b, p)[0]
ptr = lambda v: v & 0x0fffffff
pack32 = lambda b, p, v: struct.pack_into('<I', b, p, v)
token = re.compile(r'~[A-Za-z0-9_]+~')


def text_blocks(b):
    assert b[:8] == b'\x04\0\x10\0TABL'
    end = 12 + u32(b, 8)
    assert (end-12) % 12 == 0
    for i in range(12, end, 12):
        j = u32(b, i+8) + (0 if i == 12 else 8)
        assert b[j:j+4] == b'TKEY'
        n = u32(b, j+4)
        p = j+8+n
        assert n % 8 == 0 and b[p:p+4] == b'TDAT'
        size = u32(b, p+4)
        a, e = p+8, p+8+size
        assert e <= len(b) and not size % 2
        for k in range(j+8, p, 8):
            offset = u32(b, k)
            assert offset < size and not offset % 2
        yield a, e


def stock_atlas(b, w, h):
    size = w*h//2
    hdr = struct.pack('<4sI', b'DDS ', 124)
    hdr += struct.pack('<IIIIIII', 0x81007, h, w, size, 0, 1, 0) + b'\0'*40
    hdr += struct.pack('<II4sIIIII', 32, 4, b'DXT1', 0, 0, 0, 0, 0)
    hdr += struct.pack('<IIIII', 0x1000, 0, 0, 0, 0)
    return Image.open(io.BytesIO(hdr + b[:size])).convert('RGBA')


def build_atlas(stock, mapping, font_path=None):
    b = stock.read_bytes()
    assert b[:8] == b'RSC\x05\x08\0\0\0'
    flags = u32(b, 8)
    sys_size = (flags & 0x7ff) << (((flags >> 11) & 15)+8)
    plain = zlib.decompress(b[12:])
    s, old_gfx = bytearray(plain[:sys_size]), plain[sys_size:]
    arr = ptr(u32(s, 24))
    assert u16(s, 28) == 3
    desc = [ptr(u32(s, arr+4*i)) for i in range(3)]
    t = desc[0]
    assert s[t+28:t+36] == b'\x00\x08\x00\x08DXT1'
    assert u32(s, t+72) == 0x60000000
    stock_tex = stock_atlas(old_gfx, 2048, 2048)
    im = Image.new('L', (4096, 4096))
    # Preserve the original Latin glyph cells (font table values 32–159).
    for i in range(128):
        x, y = (i % 49)*41, (i // 49)*41
        tile = stock_tex.crop((x, y, x+41, y+41))
        im.paste(tile.getchannel('A'), ((i % 99)*41, (i // 99)*41))
    face = (ImageFont.truetype(font_path, 35, index=3) if font_path else
            ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc', 35))
    if font_path:
        assert face.getname() == ('PingFang SC', 'Regular')
    for ch, value in mapping.items():
        i = value-32
        x, y = (i % 99)*41, (i // 99)*41
        tile = Image.new('L', (41, 41))
        draw = ImageDraw.Draw(tile)
        if font_path:
            draw.text((3, 33), ch, fill=255, font=face, anchor='ls')
        else:
            box = face.getbbox(ch)
            draw.text(((41-box[2]+box[0])//2-box[0], (41-box[3]+box[1])//2-box[1]),
                      ch, fill=255, font=face)
        im.paste(tile, (x, y))
    # DXT5 preserves intermediate alpha values for anti-aliased glyph edges.
    # Keep the previous DXT1 output available for reproducing the old atlas.
    levels = (255, 0, 219, 182, 146, 109, 73, 36)
    stride = 16 if font_path else 8
    pixels = im.point([min(range(8), key=lambda k: abs(levels[k]-a)) if font_path
                       else (1 if a >= 112 else 3) for a in range(256)]).tobytes()
    atlas = bytearray(1024*1024*stride)
    for y in range(0, 4096, 4):
        for x in range(0, 4096, 4):
            pos = y*4096+x
            bits = 0
            for dy in range(4):
                a, b, c, d = pixels[pos+dy*4096:pos+dy*4096+4]
                if font_path:
                    bits |= (a | b<<3 | c<<6 | d<<9) << (dy*12)
                else:
                    bits |= (a | b<<2 | c<<4 | d<<6) << (dy*8)
            off = (y//4*1024+x//4)*stride
            if font_path:
                atlas[off:off+16] = b'\xff\x00' + bits.to_bytes(6, 'little') + b'\xff\xff\0\0\0\0\0\0'
            else:
                struct.pack_into('<HHI', atlas, off, 0, 65535, bits)
    delta = len(atlas)-2048*2048//2
    gfx = bytes(atlas) + old_gfx[2048*2048//2:]
    struct.pack_into('<HH', s, t+28, 4096, 4096)
    if font_path:
        s[t+32:t+36] = b'DXT5'
    struct.pack_into('<H', s, t+36, 4096 if font_path else 2048)
    for t in desc[1:]:
        pack32(s, t+72, u32(s, t+72)+delta)
    exp = 6
    unit = 1 << (exp+8)
    pages = (len(gfx)+unit-1)//unit
    flags = (flags & 0xc0007fff) | (pages<<15) | (exp<<26)
    return stock.read_bytes()[:8] + struct.pack('<I', flags) + zlib.compress(s + gfx.ljust(pages*unit, b'\0'), 9)


def main(root, game, output, font_path=None):
    episodes = ['', 'TLAD', 'TBoGT']
    data = [(ep, (root/ep/'common/text/american.gxt').read_bytes()) for ep in episodes]
    chars = set()
    for _, b in data:
        for lo, hi in text_blocks(b):
            text = b[lo:hi].decode('utf-16le')
            chars.update(ch for ch in text if ord(ch) >= 160)
    assert all(ord(ch) <= 65535 for ch in chars)
    mapping = {ch: i+160 for i, ch in enumerate(sorted(chars))}
    assert len(chars)+128 < 99*99
    for ep, b in data:
        result = bytearray(b)
        count = 0
        for lo, hi in text_blocks(b):
            text = b[lo:hi].decode('utf-16le')
            values = [mapping.get(ch, ord(ch)) for ch in text]
            for match in token.finditer(text):
                values[match.start():match.end()] = [0x8000|ord(ch) for ch in match[0]]
            result[lo:hi] = struct.pack(f'<{len(values)}H', *values)
            count += 1
        assert len(result) == len(b) and list(text_blocks(result)) == list(text_blocks(b))
        dst = output/ep/'common/text/schinese.gxt'
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(result)
        print(ep or 'GTA IV', count, 'text tables')
    atlas = output/'pc/textures/fonts_sc.wtd'
    atlas.parent.mkdir(parents=True, exist_ok=True)
    atlas.write_bytes(build_atlas(game/'pc/textures/fonts_j.wtd', mapping, str(font_path) if font_path else None))
    print(len(mapping), 'new glyphs')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
