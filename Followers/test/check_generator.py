"""Offline check that tools/make_records.py still writes exactly what the repo ships, no game needed:
runs the generator in an empty temp folder and compares every file it writes (plugin YAML, Spriggit meta, action
JSON) byte for byte with the committed one; it must write no file the repo does not ship, and every shipped action
file must come from it.
usage: py -3 test/check_generator.py
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GENERATOR = os.path.join(ROOT, 'tools', 'make_records.py')
ACTIONS = os.path.join('SKSE', 'Plugins', 'MantellaSoftware', 'data', 'actions')
fails = 0


def check(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f': {detail}'))
    fails += not ok


def written_files(folder):
    """Every file under folder, as paths relative to it."""
    return sorted(os.path.relpath(os.path.join(parent, name), folder) for parent, _, names in os.walk(folder) for name in names)


def read_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


def shipped_bytes(path):
    """The committed file's bytes; the repo stores LF, but a checkout with core.autocrlf may have added CRs."""
    return read_bytes(path).replace(b'\r\n', b'\n')


with tempfile.TemporaryDirectory() as out:
    run = subprocess.run([sys.executable, '-I', GENERATOR], cwd=out, capture_output=True, text=True, timeout=60)
    check('generator runs', run.returncode == 0, run.stderr.strip())
    generated = written_files(out)
    check('generator writes files', bool(generated))
    for rel in generated:
        shipped = os.path.join(ROOT, rel)
        if not os.path.isfile(shipped):
            check(f'{rel}: shipped in the repo', False, 'the generator writes a file the repo does not ship')
            continue
        check(f'{rel}: same bytes as the shipped file', read_bytes(os.path.join(out, rel)) == shipped_bytes(shipped))
    shipped_actions = sorted(os.path.join(ACTIONS, f) for f in os.listdir(os.path.join(ROOT, ACTIONS)) if f.endswith('.json'))
    missing = [rel for rel in shipped_actions if rel not in generated]
    check('every shipped action file comes from the generator', not missing, missing)
print(f'{fails} failed')
sys.exit(1 if fails else 0)
