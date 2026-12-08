#!/usr/bin/env python3
"""link.html, firmware update over Bluetooth: a radio left in its updater (page reloaded) only resumes with the file
the update started with; two failed whole-image checks stop the loop and point at the cable flasher; a text typed
during an update is never left on "Sending...". Drives the page's own functions in headless Chromium, with
otaServe stubbed (no radio). Needs playwright; skips without it.
    python3 tests/test_link_ota.py
"""
import os, sys
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print('SKIP: playwright not installed'); sys.exit(0)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(R, 'firmware/wavex-uv32-8.5f.bin')
B = os.path.join(R, 'firmware', 'wavex-uv32-8.5.bin') if os.path.exists(os.path.join(R, 'firmware', 'wavex-uv32-8.5.bin')) else None
fails = 0
def check(n, ok, x=''):
    global fails; print(('PASS ' if ok else 'FAIL ') + n + ('  ' + x if x else '')); fails += not ok
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.goto('file://' + R + '/link.html')
    pg.evaluate("""() => { window.served = []; otaServe = n => { served.push(n); }; linked = true; heardHello = 1; }""")
    pick = lambda path: pg.evaluate("""async ([b, name]) => { await updPick(new File([new Uint8Array(b)], name)); }""",
                                    [list(open(path, 'rb').read()), os.path.basename(path)])
    # 1. start an update with A: remembered
    pick(A)
    pg.evaluate("() => { ota.armed = Date.now(); updStart(); }")
    st = pg.evaluate("() => store.get('ota', null)")
    check('start remembers the file', st and st['len'] == os.path.getsize(A), str(st))
    # 2. simulate reload: fresh state, radio asks for page 7, user picks B
    pg.reload()
    pg.evaluate("""() => { window.served = []; otaServe = n => { served.push(n); }; linked = true; heardHello = 1; }""")
    pg.evaluate("() => handle('N007')")
    check('radio waiting, no file: asks for one', 'choose the same' in pg.inner_text('#updstate'))
    pick(B)
    check('wrong file refused, nothing sent', pg.evaluate('served.length') == 0 and 'not the file this update started with' in pg.inner_text('#updstate'), pg.inner_text('#updstate'))
    pg.evaluate("() => handle('N007')")
    check('repeat N007 keeps the refusal, still nothing sent', pg.evaluate('served.length') == 0 and 'not the file' in pg.inner_text('#updstate'))
    # 3. right file resumes
    pick(A)
    check('right file resumes at page 7', pg.evaluate('served') == [7] and pg.evaluate('ota.state') == 'running')
    # 4. two E lines stop it
    pg.evaluate("() => handle('E')")
    check('first E: still running', pg.evaluate('ota.state') == 'running')
    pg.evaluate("() => handle('E')")
    check('second E: stopped, says cable', pg.evaluate('ota.state') == 'idle' and 'cable flasher' in pg.inner_text('#updstate'), pg.inner_text('#updstate'))
    check('stored file kept (radio still expects it)', pg.evaluate("() => store.get('ota', null)") is not None)
    # 5. message during an update fails visibly
    pg.evaluate("() => { ota.state = 'running'; $('msgin').value = 'hi'; sendMsg(); }")
    check('message blocked during update, not left Sending', pg.evaluate("msgs.filter(m => m.state === 'sending').length") == 0)
    pg.evaluate("() => { ota.state = 'idle'; linked = true; cmd = () => false; $('msgin').value = 'hi2'; sendMsg(); }")
    check('message not handed over: marked failed', pg.evaluate("msgs[msgs.length-1].state") == 'failed')
    b.close()
print('ALL PASS' if not fails else f'{fails} FAILED')
sys.exit(1 if fails else 0)
