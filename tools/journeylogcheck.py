"""Checks where a player's run logs the Hero's journey (docs/JOURNEY.md): journeylog.c compiled
for the host with tests/journeylog.c in place of the game, in both games. No game files are
needed, and nothing depends on time.

    python3 tools/journeylogcheck.py [uw1|uw2]

A run that starts no game leaves no log. One that does logs it from the first entry, in
journeys/, under the name of its recording's folder; with no recording, under a stamp of its own.
A log already there is not written over. With the setting off nothing is made."""
from pathlib import Path
import json
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STAMP = '20260101-000000'


def check(game):
    sys.path.insert(0, str(ROOT / ('exhume/tools' if game == 'uw1' else 'uw2/tools')))
    if game == 'uw1': sys.argv[1:] = ['--config', str(ROOT / 'uw1/exhume.toml')]
    import portcheck
    src, runtime = ROOT / game / 'src/port', ROOT / 'exhume/runtime/port'
    with tempfile.TemporaryDirectory(prefix='journeylog-') as directory:
        work = Path(directory)
        exe = str(work / ('probe.exe' if sys.platform == 'win32' else 'probe'))
        subprocess.run([portcheck.host_cc(), '-I', str(src), '-I', str(src / 'sys'), '-I', str(runtime),
                        str(ROOT / 'tests/journeylog.c'), str(src / 'sys/journeylog.c'), '-o', exe], check=True)

        def run(case, before=None):
            home = work / case
            home.mkdir()
            if before is not None:
                (home / 'journeys').mkdir()
                (home / 'journeys' / (STAMP + '.jsonl')).write_text(before)
            r = subprocess.run([exe, 'game' if case == 'over' else case, str(home)], check=True,
                               capture_output=True, text=True, timeout=30)
            d = home / 'journeys'
            return ({p.name: p.read_text() for p in d.iterdir()} if d.is_dir() else None), r.stdout + r.stderr

        logs, said = run('menu')
        assert logs == {} and 'open 0 on 1' in said, (logs, said)
        logs, said = run('game')
        assert list(logs) == [STAMP + '.jsonl'], (logs, said)
        lines = [json.loads(x) for x in logs[STAMP + '.jsonl'].splitlines()]
        assert lines[0]['journey'] == 1 and lines[0]['game'] == game and [x[0] for x in lines[1:]] == ['new', 'step'], lines
        logs, said = run('norecording')
        assert len(logs) == 1 and re.fullmatch(r'\d{8}-\d{6}\.jsonl', next(iter(logs))), (logs, said)
        logs, said = run('over', 'an older log\n')
        assert logs == {STAMP + '.jsonl': 'an older log\n'} and 'not overwritten' in said, (logs, said)
        logs, said = run('off')
        assert logs is None and 'open 0 on 0' in said, (logs, said)
    print(game + ' journey log checks passed', flush=True)


if __name__ == '__main__':
    if sys.argv[1:] in (['uw1'], ['uw2']):
        check(sys.argv[1])
    else:
        for game in ('uw1', 'uw2'):
            subprocess.run([sys.executable, __file__, game], check=True)
