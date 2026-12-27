#!/usr/bin/env python3
"""The simulator in a window: the screen, the keypad to click, and the computer's own keys.
    python3 cgos/sim/window.py [--port N] [--no-open]        (build it first: cgos/sim/build.sh; Ctrl-C ends it)
A page on this computer alone (127.0.0.1), nothing to install. The simulator runs a list of keys and ends, so each key plays the whole list
again (a thousand keys: under a tenth of a second); Undo is the list without its last key, and Copy gives the command that makes this screen,
for a test or a report. Nothing is kept in storage from one run to the next. CG100_OS: the OS image; without it the stand-in (standin.py) is
made, which needs Pillow. SIM_... variables work as always (SIM_THEME=Midnight, SIM_FULL=1, SIM_LANG=fr)."""
import argparse, json, os, subprocess, sys, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
HERE = os.path.dirname(os.path.abspath(__file__))
SIM, STANDIN = HERE + '/build/sim', HERE + '/build/standin.bin'

# (the simulator's name, what is on the key, the letter above it), as they lie on the calculator
ROWS = [
    [('ON', 'ON'), ('HOME', '⌂'), ('PREVTAB', '|←'), ('UP', '∧'), ('NEXTTAB', '→|'), ('PGUP', '︽')],
    [('SETTINGS', '☰'), ('BACK', '↶'), ('LEFT', '<'), ('OK', 'OK'), ('RIGHT', '>'), ('PGDOWN', '︾')],
    [('SHIFT', 'SHIFT'), ('ALPHA', 'ALPHA'), ('VARIABLE', 'VAR'), ('DOWN', '∨'), ('CATALOG', 'CATALOG'), ('TOOLS', 'TOOLS')],
    [('XTT', 'x', 'A'), ('FRAC', 'a/b', 'B'), ('SQRT', '√', 'C'), ('POW', '^', 'D'), ('SQUARE', 'x²', 'E'), ('EXP', 'eˣ', 'F')],
    [('COMMA', ',', 'G'), ('SIN', 'sin', 'H'), ('COS', 'cos', 'I'), ('TAN', 'tan', 'J'), ('LPAR', '(', 'K'), ('RPAR', ')', 'L')],
    [('7', '7', 'M'), ('8', '8', 'N'), ('9', '9', 'O'), ('DEL', 'DEL'), ('AC', 'AC')],
    [('4', '4', 'P'), ('5', '5', 'Q'), ('6', '6', 'R'), ('MUL', '×', 'S'), ('DIV', '÷', 'T')],
    [('1', '1', 'U'), ('2', '2', 'V'), ('3', '3', 'W'), ('PLUS', '+', 'X'), ('MINUS', '−', 'Y')],
    [('0', '0', 'Z'), ('DOT', '.'), ('EXP10', '×10ˣ'), ('FORMAT', 'FORMAT'), ('EXE', 'EXE')],
]
NAMES = {k[0] for r in ROWS for k in r}

PAGE = '''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>CG100+</title>
<style>
* { box-sizing: border-box }
body { margin: 0; background: #1b1c1f; color: #e8e8ea; font: 14px system-ui, sans-serif; display: flex; justify-content: center }
main { width: 428px; padding: 16px }
canvas { display: block; margin: auto; image-rendering: pixelated; background: #000 }
#say { min-height: 36px; padding: 8px 0; color: #ffb4a8; font-size: 12px; overflow-wrap: anywhere }
.row { display: flex; gap: 6px; margin-bottom: 6px }
button { flex: 1 1 0; min-width: 0; height: 44px; border: 0; border-radius: 8px; background: #34363c; color: inherit; font: inherit; cursor: pointer; padding: 0 }
button:hover { background: #42454d } button:active, button.on { background: #5a6cff }
button:focus-visible { outline: 2px solid #9aa6ff }
.keys button { position: relative } .keys small { position: absolute; top: 2px; right: 6px; font-size: 10px; color: #ff9a8d }
.long { font-size: 10px }
.bar button { height: 32px; background: #26272b }
p { font-size: 12px; color: #a9abb3; line-height: 1.5 }
</style>
<main><canvas id="screen" width="384" height="216" aria-label="The calculator's screen"></canvas>
<div id="say" role="status"></div><div class="keys" id="keys"></div>
<div class="row bar"><button id="undo">Undo</button><button id="restart">Start again</button><button id="copy">Copy the keys</button></div>
<p>Keyboard: digits and + - * / ( ) . , ^, arrows, Enter = EXE, Space = OK, Backspace = DEL, Delete = AC, Esc = BACK, Tab = next tab, Home, Page Up and Down.
A letter presses the key it is on (search, HOME); with Shift, ALPHA first. Cmd or Ctrl + Z = Undo.</p></main>
<script>
const ROWS = ROWS_HERE, $ = i => document.getElementById(i), say = t => { $('say').textContent = t }
const LETTER = {}, BUTTON = {}
let keys = [], busy = false, again = false
for (const r of ROWS) {
    const d = document.createElement('div'); d.className = 'row'
    for (const [name, face, letter] of r) {
        const b = document.createElement('button')
        b.textContent = face; b.title = name; b.setAttribute('aria-label', name)
        if (face.length > 4) b.className = 'long'
        if (letter) { const s = document.createElement('small'); s.textContent = letter; b.append(s); LETTER[letter] = name }
        b.onclick = () => press(name)
        BUTTON[name] = b; d.append(b)
    }
    $('keys').append(d)
}
function press(...k) { keys.push(...k); draw() }
async function draw() {
    if (busy) { again = true; return }          // (keys typed meanwhile go in one run)
    busy = true
    const sent = keys.slice()
    try {
        const r = await fetch('/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(sent) })
        if (r.ok) { paint(new Uint8Array(await r.arrayBuffer())); say('') }
        else { say(await r.text()); keys.splice(sent.length - 1, 1) }      // (the key that did it is taken back)
    } catch (e) { say('window.py has stopped: start it again') }
    busy = false
    if (again) { again = false; draw() }
}
function paint(d) {                             // a PPM: "P6 w h 255", then the pixels
    let at = 0; const word = () => { let s = ''; while (d[at] > 32) s += String.fromCharCode(d[at++]); at++; return s }
    word(); const w = +word(), h = +word(); word()
    const c = $('screen'); c.width = w; c.height = h
    const g = c.getContext('2d'), im = g.createImageData(w, h)
    for (let i = 0, o = 0; i < w * h; i++) { im.data[o++] = d[at++]; im.data[o++] = d[at++]; im.data[o++] = d[at++]; im.data[o++] = 255 }
    g.putImageData(im, 0, 0)
}
const undo = () => { keys.pop(); draw() }
$('undo').onclick = undo
$('restart').onclick = () => { keys = []; draw() }
$('copy').onclick = async () => {
    const t = 'SIM_APP=os cgos/sim/build/sim HOME ' + keys.join(' ') + ' > out.ppm'
    try { await navigator.clipboard.writeText(t); say('Copied: ' + t) } catch (e) { say(t) }
}
const PC = { Enter: 'EXE', ' ': 'OK', Backspace: 'DEL', Delete: 'AC', Escape: 'BACK', ArrowUp: 'UP', ArrowDown: 'DOWN', ArrowLeft: 'LEFT', ArrowRight: 'RIGHT',
    PageUp: 'PGUP', PageDown: 'PGDOWN', Home: 'HOME', '+': 'PLUS', '-': 'MINUS', '*': 'MUL', '/': 'DIV', '(': 'LPAR', ')': 'RPAR', '.': 'DOT', ',': 'COMMA', '^': 'POW' }
addEventListener('keydown', e => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return }
    if (e.metaKey || e.ctrlKey || e.altKey) return
    const letter = /^[a-z]$/i.test(e.key) && LETTER[e.key.toUpperCase()]
    const k = letter || (e.key === 'Tab' ? (e.shiftKey ? 'PREVTAB' : 'NEXTTAB') : /^[0-9]$/.test(e.key) ? e.key : PC[e.key])
    if (!k) return
    e.preventDefault()
    BUTTON[k].classList.add('on'); setTimeout(() => BUTTON[k].classList.remove('on'), 120)
    letter && e.shiftKey ? press('ALPHA', k) : press(k)
})
// (a clicked button must not keep the focus: Enter would press it again)
addEventListener('mousedown', e => { if (e.target.closest('button')) e.preventDefault() })
draw()
</script></html>'''.replace('ROWS_HERE', json.dumps(ROWS))


def play(keys):
    """(the screen after these keys as a PPM, None), or (None, what went wrong)"""
    try: p = subprocess.run([SIM, 'HOME'] + keys, capture_output=True, timeout=20, env=dict(os.environ, SIM_APP='os'))
    except subprocess.TimeoutExpired: return None, 'The simulator took over 20 s: the last key was taken back'
    if p.returncode or not p.stdout.startswith(b'P6'):
        return None, 'The simulator stopped (exit %d): the last key was taken back. %s' % (p.returncode, p.stderr.decode('latin-1')[-300:])
    return p.stdout, None


class Page(BaseHTTPRequestHandler):
    def answer(self, code, kind, body):
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/': self.answer(200, 'text/html; charset=utf-8', PAGE.encode())
        else: self.answer(404, 'text/plain', b'')

    def do_POST(self):
        try:
            keys = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            assert self.path == '/run' and isinstance(keys, list) and all(isinstance(k, str) and k in NAMES for k in keys)
        except (AssertionError, TypeError, ValueError): return self.answer(400, 'text/plain', b'not a list of keys')
        ppm, wrong = play(keys)
        if wrong: self.answer(500, 'text/plain; charset=utf-8', wrong.encode())
        else: self.answer(200, 'application/octet-stream', ppm)

    def log_message(self, *a): pass


def show(url):
    """a small window of its own if Chrome is there (macOS), else the browser"""
    if sys.platform == 'darwin' and os.path.isdir('/Applications/Google Chrome.app'):
        if not subprocess.run(['open', '-na', 'Google Chrome', '--args', '--app=' + url, '--window-size=460,920']).returncode: return
    webbrowser.open(url)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--port', type=int, default=0, help='default: any that is free')
    a.add_argument('--no-open', action='store_true', help='only print the address')
    a = a.parse_args()
    if not os.path.exists(SIM): sys.exit('No simulator yet: cgos/sim/build.sh')
    if not os.environ.get('CG100_OS'):
        if not os.path.exists(STANDIN) and subprocess.run([sys.executable, HERE + '/standin.py', STANDIN]).returncode:
            sys.exit('The stand-in for the OS image could not be made (python3 -m pip install Pillow), or set CG100_OS')
        os.environ['CG100_OS'] = STANDIN
    s = ThreadingHTTPServer(('127.0.0.1', a.port), Page)
    url = 'http://127.0.0.1:%d/' % s.server_port
    print('CG100+ at %s   (Ctrl-C ends it)' % url, flush=True)
    if not a.no_open: show(url)
    try: s.serve_forever()
    except KeyboardInterrupt: print()


if __name__ == '__main__': main()
