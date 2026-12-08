// The flasher's CHIRP import (index.html buildChannelTable) and src/gen_chans.py must give the radio the same
// channel table, byte for byte, and report the same rows they leave out or change.
//   node tests/test_flasher_import.js
'use strict';
const fs = require('fs'), os = require('os'), path = require('path'), { spawnSync } = require('child_process');
const root = path.join(__dirname, '..');
const page = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const grab = (a, b) => { const i = page.indexOf(a); if (i < 0) throw new Error('not in index.html: ' + a); return page.slice(i, page.indexOf(b, i)); };
const { buildChannelTable } = new Function(grab('const STD_TONES', '\n') + '\n' + grab('const CH_MAX', '\n') + '\n' +
  grab('function parseCsv', '\nfunction imageVersion') + '\nreturn { buildChannelTable };')();

let failed = 0;
const check = (name, ok, extra) => { console.log((ok ? 'PASS ' : 'FAIL ') + name + (extra ? '  ' + extra : '')); if (!ok) failed++; };

function genChans(csvPath) {             // run gen_chans.py on a copy; parse its table and its warnings
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'gen-'));
  for (const f of ['gen_chans.py', 'chans.h']) fs.copyFileSync(path.join(root, 'src', f), path.join(d, f));
  fs.copyFileSync(csvPath, path.join(d, 'channels.csv'));
  const run = spawnSync('python3', ['-I', 'gen_chans.py'], { cwd: d, encoding: 'utf8' });
  if (run.status !== 0) throw new Error('gen_chans.py failed: ' + run.stderr);
  const err = run.stderr;
  const h = fs.readFileSync(path.join(d, 'chans.h'), 'utf8');
  fs.rmSync(d, { recursive: true });
  const rows = [...h.matchAll(/^\s+\{(-?\d+), (-?\d+), (\d+), (\d+), (\d+), (\d+), "((?:[^"\\]|\\.)*)", (\d+), (\d+)\},$/gm)]
    .map(m => [m[1], m[2], m[3], m[4], m[5], m[6], m[7].replace(/\\(.)/g, '$1'), m[8], m[9]].join('|'));
  const warnings = err.split('\n').filter(l => l.startsWith('check: ')).map(l => l.slice(7));
  return { rows, warnings };
}
function flasher(csvPath) {
  const t = buildChannelTable(fs.readFileSync(csvPath, 'utf8')), dv = new DataView(t.bytes.buffer), rows = [];
  for (let i = 0; i < t.count; i++) {
    const o = 8 + i * 28;
    rows.push([dv.getUint32(o, true), dv.getInt32(o + 4, true), dv.getUint16(o + 8, true), dv.getUint16(o + 10, true), t.bytes[o + 12], t.bytes[o + 13],
      String.fromCharCode(...t.bytes.slice(o + 14, o + 26)).replace(/\0+$/, ''), t.bytes[o + 26], t.bytes[o + 27]].join('|'));
  }
  return { rows, warnings: t.warnings, own: t.own };
}

for (const csv of ['tests/split-test.csv', 'tests/import-edge.csv', 'src/channels.csv']) {
  const a = flasher(path.join(root, csv)), b = genChans(path.join(root, csv));
  const same = a.rows.length === b.rows.length && a.rows.every((r, i) => r === b.rows[i]);
  check(csv + ': flasher and gen_chans.py give the same table', same, a.rows.length + ' vs ' + b.rows.length + ' records');
  if (!same) a.rows.forEach((r, i) => { if (r !== b.rows[i]) console.log('   flasher  ' + r + '\n   gen_chans ' + b.rows[i]); });
  check(csv + ': same warnings', JSON.stringify(a.warnings) === JSON.stringify(b.warnings), JSON.stringify(a.warnings));
}

const e = flasher(path.join(root, 'tests/import-edge.csv'));
const by = n => e.rows.find(r => r.split('|')[6] === n);
check('52.525 and 927.5 MHz left out, with a warning each', e.own === 5 && e.warnings.filter(w => /left out/.test(w)).length === 2);
check('73.0 Hz: no tone, with a warning', by('ODD TONE').split('|')[4] === '0' && e.warnings.some(w => /73\.0 Hz is not a standard/.test(w)));
check('103.6 Hz snaps to 103.5 (tone 14), no warning', by('NEAR TONE').split('|')[4] === '14' && !e.warnings.some(w => /103\.6/.test(w)));
check('DCS polarity RN: loaded as normal 023, with a warning', by('DCS INV').split('|')[3] === String(0o23) && e.warnings.some(w => /polarity RN/.test(w)));
check('";" in a name becomes ","', !!by('A,B NAME') && !e.rows.some(r => r.includes(';')));
check('quote and backslash in a name survive', !!by('Q"T\\X'));
check('NFM + 1 W = mode 2, power low', by('A,B NAME').split('|')[8] === String(1 | 2 << 2));
check('AM + no power + skip', by('Q"T\\X').split('|')[8] === String(3 << 2) && by('Q"T\\X').split('|')[5] === '1');

console.log(failed ? '\n' + failed + ' FAILED' : '\nALL PASS');
process.exit(failed ? 1 : 0);
