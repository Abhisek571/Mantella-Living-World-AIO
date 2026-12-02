"""Builds every release archive of the next All in One: each module with the version at the top of its CHANGELOG, Direct
AI Connect, then the installer that holds them all.
usage: py -3 tools/build_release.py <All in One version>   (build the SKSE plugins first: World, Survival and Quests, plugin/build.ps1)"""
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULE_BUILD = ROOT / 'Integration Hub' / 'tools' / 'build.py'
MODULES = {'hub': 'Integration Hub', 'relationships': 'Relationships', 'world': 'World', 'knowledge': 'Knowledge', 'survival': 'Survival',
           'followers': 'Followers', 'missives': 'Missives', 'touch': 'Touch', 'quests': 'Quests', 'arousal': 'Arousal', 'ostim': 'OStim Expansion'}
CONNECT = ROOT / 'Direct AI Connect'
CONNECT_LEFT_OUT = ('.gitignore', 'screenshots/', 'build/')


def version_of(module_folder):
    """The version of the newest CHANGELOG heading; a heading without one stops the build."""
    heading = re.search(r'^## (.+)$', (ROOT / module_folder / 'CHANGELOG.md').read_text(encoding='utf-8'), re.M).group(1)
    version = re.match(r'\d+\.\d+\.\d+', heading)
    if not version:
        sys.exit(f'{module_folder}: the newest CHANGELOG heading has no version: {heading}')
    return version.group(0)


def pack_connect(version):
    """Direct AI Connect is packed from the files git knows, so nothing local slips in."""
    tracked = subprocess.run(['git', '-C', str(CONNECT), 'ls-files', '-z'], check=True, capture_output=True).stdout.decode('utf-8').split('\0')
    files = [name for name in tracked if name and not name.startswith(CONNECT_LEFT_OUT)]
    archive = CONNECT / 'release' / f'Mantella - Direct AI Connect {version}.zip'
    archive.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as packed:
        for name in files:
            packed.write(CONNECT / name, name)
    print(f'Direct AI Connect {version}: {len(files)} files')


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    for key, folder in MODULES.items():
        subprocess.run([sys.executable, str(MODULE_BUILD), '--only', key, '--version', version_of(folder)], check=True)
    pack_connect(version_of('Direct AI Connect'))
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_aio.py'), '--version', sys.argv[1]], check=True)


if __name__ == '__main__':
    main()
