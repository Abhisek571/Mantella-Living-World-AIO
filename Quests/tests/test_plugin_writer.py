"""Source checks for the plugin's file writing (plugin/src): Windows refuses to replace a file while a program reads it, so
every file goes through Writer::Save, which keeps the new text beside it and tries again until the reader is done.
usage: py -3 test_plugin_writer.py"""
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / 'plugin' / 'src'
code = {path.name: re.sub(r'//.*', '', path.read_text(encoding='utf-8')) for path in SRC.glob('*.cpp')}
writer, roles = code['Writer.cpp'], code['Roles.cpp']
fails = 0


def check(name, ok):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name)
    fails += not ok


check('only Writer.cpp writes or replaces files', not any(re.search(r'ofstream|filesystem::rename', text) for name, text in code.items() if name != 'Writer.cpp'))
check('the lines and the roles are both written by Save', 'Save(kFile' in writer and 'Writer::Save(kFile' in roles)
save = re.search(r'(?ms)^	void Save\(.*?^	}', writer)
check('a refused replace is tried again later', bool(save) and bool(re.search(r'rename\(tmp, a_file, ec\);(?s:.*)if \(ec\) \{\s*RetryRename', save[0])) and writer.count('filesystem::rename') == 2)
check('roles are read from the newest text, also while a replace waits', 'ifstream in(Writer::Newest(kFile)' in roles)
print(f'{fails} failed')
sys.exit(1 if fails else 0)
