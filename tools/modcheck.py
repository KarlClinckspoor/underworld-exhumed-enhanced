"""Checks a mod's start level and square (docs/MODDING.md; Exhume's runtime/port/sys/mods.c), in
either game.

    python3 tools/modcheck.py --config PATH

PATH is the game's configuration for Exhume's tools, as make test gives it (uw1/exhume.toml, or
Exhume's examples/uw2/exhume.toml with UW2DECOMP set); the port must be built.

The start itself is checked by replaying a recording, the game's tests/replay/mods/session.rec: a
new game made with a start level and square, recorded once by the port from session.script beside
it, so nothing here depends on how fast the machine is. The square is one the player does not fit
on (a diagonal wall), next to one they do, so the game's search for room is part of it. The replay
must start on that level, on the square next to it, and end there, with a settings file in its
home that names another start: a replay takes its start from the recording alone. DOS must be
refused the recording.

What stops the port before the game starts is checked too, each with its message: a level the game
does not have; one that LEV.ARK has no map for (a mod's LEV.ARK, in the home folder's DATA); a
square on the map's edge; a start given with --replay; and a folder without the game, which must
be reported as that and not as a start level that cannot be read.

Exit status 1 if anything fails."""
import os, re, sys, shutil, struct, subprocess, tempfile

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(here), 'exhume', 'tools'))
import replay as R                      # takes --config from the command line (Exhume's portcfg)

NAME = R.RC.port_name                   # uw1port or uw2port
GAME = {
    'uw1port': dict(levels=9, offsets=2, level=2, square=(30, 30), placed=(31, 30), motion=(8064, 7808)),
    'uw2port': dict(levels=80, offsets=6, level=10, square=(29, 29), placed=(30, 29), motion=(7808, 7552)),
}[NAME]
LEVELS = GAME['levels']
SESSION = os.path.join(R.RC.sessions, 'mods', 'session.rec')
failures = []


def check(ok, what, detail=''):
    print(('  ok    ' if ok else '  FAIL  ') + what + ('' if ok or not detail else f'\n        {detail}'), flush=True)
    if not ok: failures.append(what)


def run(home, *args, data=None):
    """A run without a window that must stop before the game starts."""
    os.makedirs(home, exist_ok=True)
    env = R.port_env(); env.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
    r = subprocess.run([R.port_exe(), R.RC.port_data_flag, data or DATA, R.RC.port_home_flag, home, '--hidden',
                        '--no-recording', '--sound', '0,0', '--exit-after', '2000', *args],
                       capture_output=True, text=True, errors='replace', env=env, timeout=120)
    return r.returncode, r.stdout + r.stderr


work = tempfile.mkdtemp(prefix='modcheck-')
DATA = R.port_data(work)
try:
    print(f"{NAME}: a mod's start (docs/MODDING.md)")
    level, (x, y), (px, py) = GAME['level'], GAME['square'], GAME['placed']
    stage, out = os.path.join(work, 'stage'), os.path.join(work, 'out')
    os.makedirs(stage); os.makedirs(out)
    open(os.path.join(stage, NAME + '.cfg'), 'w').write('start-level=1\nstart-square=5,5\n')
    os.environ[NAME[:3].upper() + 'PORT_POS_LOG'] = '1'
    rc = R.run_port(SESSION, out, stage=stage, quiet=True)
    log = open(os.path.join(out, 'port.log')).read()
    got = [l.split(': mods: ', 1)[1] for l in log.splitlines() if ': mods: ' in l]
    want = [f'start level {level}; start square ({x}, {y}) (not as DOS)',
            f'square ({x}, {y}) has no room for the player, who is put near it',
            f'a new game starts on level {level}, square ({px}, {py})']
    check(rc == 0 and got == want, f'the recorded new game starts on level {level}, square ({px}, {py}), beside ({x}, {y})', (rc, got))
    m = re.search(r': motion: x (\d+) y (\d+)', log)
    at = (int(m[1]), int(m[2])) if m else None
    check(at == GAME['motion'], 'and the player stands in the middle of that square at the end', at)
    ok, why = R.dos_can_replay(SESSION)
    check(not ok and f'start-level {level}, start-square {x},{y}' in why, 'DOS is refused the recording, for its start', why)

    for bad in ('0', str(LEVELS + 1), '3x'):
        rc, out = run(os.path.join(work, 'bad'), '--start-level', bad)
        check(rc != 0 and f'the start level must be 1 to {LEVELS}, or off, not "{bad}"' in out, f'--start-level {bad} is refused', out[-300:])
    rc, out = run(os.path.join(work, 'bad'), '--start-square', '63,5')
    check(rc != 0 and 'the start square must be X,Y with each 1 to 62' in out, '--start-square 63,5 is refused', out[-300:])

    # a mod's LEV.ARK, in the home folder's DATA, without level 5's block
    home = os.path.join(work, 'nolevel')
    os.makedirs(os.path.join(home, 'DATA'))
    src = next(os.path.join(DATA, d, f) for d in os.listdir(DATA) if d.upper() == 'DATA'
               for f in os.listdir(os.path.join(DATA, d)) if f.upper() == 'LEV.ARK')
    ark = bytearray(open(src, 'rb').read())
    struct.pack_into('<I', ark, GAME['offsets'] + 4 * 4, 0)
    open(os.path.join(home, 'DATA', 'LEV.ARK'), 'wb').write(ark)
    rc, out = run(home, '--start-level', '5')
    check(rc != 0 and 'level 5 has no map in' in out, "a start level the home folder's LEV.ARK has no map for is refused", out[-300:])

    rc, out = run(os.path.join(work, 'both'), '--replay', SESSION, '--start-level', '3')
    check(rc != 0 and "a replay takes its recording's start" in out, '--replay with --start-level is refused', out[-300:])

    empty = os.path.join(work, 'empty'); os.makedirs(empty)
    rc, out = run(os.path.join(work, 'wrong'), '--start-level', '5', data=empty)
    check(rc != 0 and 'LEV.ARK' not in out and ': mods: ' not in out, 'a folder without the game is not reported as a start level', out[-300:])
finally:
    shutil.rmtree(work, ignore_errors=True)

print(f'{NAME}: ' + ("a mod's start: all ok" if not failures else f'{len(failures)} failed'))
sys.exit(1 if failures else 0)
