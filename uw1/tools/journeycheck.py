"""Checks the Hero's journey log (docs/JOURNEY.md) and a replay's check against it.

    python3 tools/journeycheck.py [--config PATH]

The session `items` (it walks, picks things up and saves) is replayed from a folder laid out as a
player's, recordings/STAMP/RECORD.OUT, with --journey into journeys/STAMP.jsonl. The log must be
whole: a header naming its fields, a new game first, each step onto a square beside the last, and
things picked up. Replayed again, the recording is checked against the log: it must match and the
port exit 0; with one entry of the log altered, it must say where the replay differs and exit 4.
A log is never written over. A player's own run logs its game to journeys/, under the name of its
recording; one that starts no game, or has --no-journey, leaves no log."""
import json, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
from exhume import EXHUME
sys.path.insert(0, os.path.join(EXHUME, 'tools'))
if '--config' not in sys.argv: sys.argv[1:1] = ['--config', os.path.join(os.path.dirname(here), 'exhume.toml')]
import replay as R

SESSIONS, PORT = R.RC.sessions, R.port_exe()
GAME = 'uw1'
STAMP = '20260101-000000'
MOVED = {'new', 'restore', 'teleport', 'level', 'start'}


def main():
    bad = []
    def check(what, ok, detail=''):
        print(('ok    ' if ok else 'FAIL  ') + what + ('' if ok or not detail else f'\n      {detail}'))
        if not ok: bad.append(what)
    work = tempfile.mkdtemp(prefix='journeycheck-')
    try:
        folder = os.path.join(work, 'player', 'recordings', STAMP); os.makedirs(folder)
        rec = os.path.join(folder, 'RECORD.OUT')
        shutil.copy(os.path.join(SESSIONS, 'items.rec'), rec)
        cfg = os.path.join(SESSIONS, 'items.cfg')
        if os.path.exists(cfg): shutil.copy(cfg, os.path.join(folder, 'UW.CFG'))
        log = os.path.join(work, 'player', 'journeys', STAMP + '.jsonl'); os.makedirs(os.path.dirname(log))

        def replay(name, *extra):
            out = os.path.join(work, name); os.makedirs(out)
            code = R.run_port(rec, out, extra, quiet=True)
            return code, ' '.join(l for l in open(os.path.join(out, 'port.log')).read().splitlines() if 'journey' in l or l.startswith('  re'))

        code, said = replay('first', '--journey', log)
        check('a replay with --journey writes the log and ends well', code == 0 and os.path.exists(log), (code, said))
        lines = open(log).read().splitlines() if os.path.exists(log) else []
        head = json.loads(lines[0]) if lines else {}
        check('its header names the game and the fields', head.get('journey') == 1 and head.get('game') == GAME
              and head.get('fields') == ['event', 'level', 'x', 'y', 'z', 'clock', 'hp', 'a', 'b'], head)
        es = [dict(zip(head.get('fields', []), json.loads(l))) for l in lines[1:]]
        check('it begins with the new game', bool(es) and es[0]['event'] == 'new', es[:1])
        far = [(a, b) for a, b in zip(es, es[1:]) if b['event'] not in MOVED
               and (a['level'] != b['level'] or max(abs(a['x'] - b['x']), abs(a['y'] - b['y'])) > 1)]
        check('every step is onto a square beside the last', not far, far[:2])
        kinds = {e['event'] for e in es}
        check('it has steps, things picked up and the save', {'step', 'get', 'save'} <= kinds, kinds)

        code, said = replay('again')
        check(f'replayed again, all {len(es)} entries match', code == 0 and f'matches its recording, {len(es)} entries' in said, (code, said))
        code, said = replay('over', '--journey', log)
        check('a log is not written over', code == 1 and 'not overwritten' in said and open(log).read().splitlines() == lines, (code, said))
        n = len(lines) // 2
        v = json.loads(lines[n]); v[2] += 1
        open(log, 'w').write('\n'.join(lines[:n] + [json.dumps(v, separators=(',', ':'))] + lines[n + 1:]) + '\n')
        code, said = replay('altered')
        check(f'with entry {n} altered, the replay says so and exits 4', code == 4 and f'DIFFERS from its recording at entry {n}' in said, (code, said))

        # a player's run (a window, on SDL's dummy drivers), in a home of its own
        env = R.port_env(); env.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
        def play(name, ms, *extra):
            home = os.path.join(work, name); os.makedirs(home)
            open(os.path.join(home, GAME + 'port.cfg'), 'w').write('settings-at-start=0\n')
            subprocess.run([PORT, '--data', R.DATA, '--home', home, '--sound', '0,0', '--exit-after', str(ms), *extra],
                           capture_output=True, env=env, timeout=120)
            return tuple(sorted(os.listdir(os.path.join(home, d))) if os.path.isdir(os.path.join(home, d)) else None
                         for d in ('journeys', 'recordings'))
        logs, _ = play('menu', 1500)
        check('a player\'s run that starts no game leaves no log', logs == [], logs)
        script = os.path.join(work, 'newgame.script')       # Create Character, every default, the name a, Yes
        open(script, 'w').write('\n'.join(['9000 key esc', '12000 key esc', '15000 key enter'] +
            [f'{t} key enter' for t in range(18000, 33000, 2000)] + ['34000 key a', '36000 key enter', '38000 key enter']) + '\n')
        with ThreadPoolExecutor(2) as pool:                 # they play in real time: both at once
            on = pool.submit(play, 'newgame', 48000, '--input-script', script)
            no = pool.submit(play, 'off', 48000, '--input-script', script, '--no-journey')
            (logs, recs), (none, _) = on.result(), no.result()
        check('a player\'s run that starts one logs it, under its recording\'s name', bool(recs) and logs == [r + '.jsonl' for r in recs], (logs, recs))
        if logs:
            first = open(os.path.join(work, 'newgame', 'journeys', logs[0])).read().splitlines()[1:2]
            check('and that log begins with the new game', bool(first) and json.loads(first[0])[0] == 'new', first)
        check('--no-journey leaves no log', not none, none)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f'journeycheck: {len(bad)} failed' if bad else 'journeycheck: all passed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
