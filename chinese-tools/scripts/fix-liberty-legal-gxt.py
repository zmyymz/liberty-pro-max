"""Restore only the two startup legal strings from the stock English GXT."""
import re
import struct
import sys
from pathlib import Path

LEGAL = {0x4AA60BF6, 0x60DA4833}
u32 = lambda b, p: struct.unpack_from('<I', b, p)[0]
p32 = lambda b, p, n: struct.pack_into('<I', b, p, n)


def tables(b):
    assert b[:8] == b'\x04\0\x10\0TABL'
    stop = 12 + u32(b, 8)
    for row in range(12, stop, 12):
        start = u32(b, row+8)
        key = start + (8 if row != 12 else 0)
        data = key+8+u32(b, key+4)
        assert b[key:key+4] == b'TKEY' and b[data:data+4] == b'TDAT'
        tail = data+8+u32(b, data+4)
        assert tail <= len(b)
        yield row, key, data, tail


def entries(b, key, data, tail):
    for slot in range(key+8, data, 8):
        start = data+8+u32(b, slot)
        end = start
        while end < tail and b[end:end+2] != b'\0\0':
            end += 2
        assert end+2 <= tail
        yield slot, u32(b, slot+4), b[start:end]


folder, out = map(Path, sys.argv[1:])
en = (folder/'american.gxt').read_bytes()
zh = (folder/'schinese.gxt').read_bytes()
_, k, d, t = next(tables(en))
stock = {ident: value for _, ident, value in entries(en, k, d, t) if ident in LEGAL}
assert set(stock) == LEGAL
fixed = bytearray(zh)
_, k, d, t = next(tables(zh))
extra = bytearray()
replaced = {}
for slot, ident, _ in entries(zh, k, d, t):
    if ident not in stock:
        continue
    text = stock[ident].decode('utf-16le').replace('©', '(C)').replace(' ¬ ', ' ')
    assert text.isascii()
    chars = list(map(ord, text))
    for match in re.finditer(r'~[A-Za-z0-9_]+~', text):
        chars[match.start():match.end()] = [0x8000 | ord(ch) for ch in match[0]]
    value = struct.pack(f'<{len(chars)}H', *chars)
    p32(fixed, slot, t-(d+8)+len(extra))
    extra += value+b'\0\0'
    replaced[ident] = value
assert set(replaced) == LEGAL
p32(fixed, d+4, u32(zh, d+4)+len(extra))
for row, _, _, _ in list(tables(zh))[1:]:
    assert u32(zh, row+8) >= t
    p32(fixed, row+8, u32(zh, row+8)+len(extra))
fixed[t:t] = extra
before, after = list(tables(zh)), list(tables(fixed))
assert len(before) == len(after)
changes = []
for (_, *a), (_, *b) in zip(before, after):
    old, new = list(entries(zh, *a)), list(entries(fixed, *b))
    assert len(old) == len(new)
    for (_, h1, v1), (_, h2, v2) in zip(old, new):
        assert h1 == h2
        if v1 != v2:
            changes.append(h1)
            assert v2 == replaced[h1]
assert sorted(changes) == sorted(LEGAL), changes
with out.open('xb') as f:
    f.write(fixed)
print(f'{len(after)} tables verified; only LEGAL_PC and LEGAL_PC_2 changed')
