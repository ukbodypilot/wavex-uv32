"""gen_chans.py against a real CHIRP export (tests/split-test.csv): cross-band splits, TSQL, Cross, DTCS,
power and mode.  Run from anywhere:  python3 tests/test_gen_chans.py"""
import os, re, shutil, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__)); src = os.path.join(here, '..', 'src')
STD = [670,693,719,744,770,797,825,854,885,915,948,974,1000,1035,1072,1109,1148,1188,1230,1273,1318,1365,1413,1462,1514,1567,1598,1622,1655,1679,1713,1738,1773,1799,1835,1862,1899,1928,1966,1995,2035,2065,2107,2181,2257,2291,2336,2418,2503,2541]
T = lambda hz: STD.index(round(hz * 10)) + 1
# name: (rx in 10 Hz, tx in 10 Hz, tone number, DCS code (octal) or 0, flags, mp = power | mode << 2)
WFM = 1 << 2                                                  # CHIRP Mode=FM: wide FM, not Auto
WANT = {
    'X 70CM SPLT': (14743500, 43745000, T(103.5), 0, 0, 2 | WFM),   # split to 70 cm: +290.015 MHz, TSQL, 2 W = mid
    '223.630 SPX': (22363000, 22363000, T(103.5), 0, 0, 3 | WFM),   # Tone (rToneFreq), 5 W = high
    '147.435 -':   (14743500, 14640000, T(103.5), 0, 0, 3 | WFM),   # TSQL, 10 W = high
    '437.450 SPX': (43745000, 43745000, T(103.5), 0, 0, 2 | WFM),
    'X 220 SPLIT': (14743500, 22363000, T(103.5), 0, 0, 2 | WFM),   # split to 1.25 m: +76.195 MHz
    '446.640 CRS': (44664000, 44164000, T(250.3), 0, 0, 2 | WFM),   # Cross Tone->Tone: the transmit tone
    '446.760 DCS': (44676000, 44176000, 0, 0o73, 4, 2 | WFM),       # DTCS 073
}
with tempfile.TemporaryDirectory() as d:
    for f in ('gen_chans.py', 'chans.h'):
        shutil.copy(os.path.join(src, f), d)
    shutil.copy(os.path.join(here, 'split-test.csv'), os.path.join(d, 'channels.csv'))
    subprocess.run([sys.executable, '-I', 'gen_chans.py'], cwd=d, check=True, stdout=subprocess.DEVNULL)
    rows = re.findall(r'^\s+\{(-?\d+), (-?\d+), (\d+), (\d+), (\d+), (\d+), "([^"]*)", (\d+), (\d+)\},$', open(os.path.join(d, 'chans.h')).read(), re.M)
bad = 0
got = {r[6]: r for r in rows}
for name, (rx, tx, tone, dcs, flags, mp) in WANT.items():
    f, shift, num, dc, tn, fl, _, zone, m = map(lambda v: int(v) if v.lstrip('-').isdigit() else v, got[name])
    have = (f, f + shift, tn, dc, fl, m)
    if have != (rx, tx, tone, dcs, flags, mp):
        bad += 1; print('FAIL', name, 'got', have, 'want', (rx, tx, tone, dcs, flags, mp))
print('gen_chans: %d of %d CHIRP rows right' % (len(WANT) - bad, len(WANT)))
sys.exit(1 if bad else 0)
