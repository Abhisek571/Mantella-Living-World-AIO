"""Gives knowledge facts their knowledge-level tags (area, topic, depth; see server/lw_knowledge/levels.py) where they
have none yet, from what each fact already says. A fact that already has tags is never changed, so hand-set tags stay.

  common_knowledge.txt   a "[area topic depth] " prefix, from the words in the line (LINE_RULES, first match wins;
                         a line no rule fits stays untagged and goes to everyone)
  knowledge packs        "area" and "depth" after "conditions", from the conditions: "location:" is local news
                         (village 1), "hold:" news of the hold (hold 1). Each file keeps its layout and line endings.
Secrets and lore.sqlite are not touched: secrets go by name, and lore is tagged from its articles' own fields at run
time.

usage: python tools/tag_knowledge.py [--dry-run]        Only stdlib."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'server'))

from lw_knowledge import levels as LV  # noqa: E402

COMMON = os.path.join(ROOT, 'data', 'common_knowledge.txt')
PACKS = os.path.join(ROOT, 'SKSE', 'Plugins', 'MantellaSoftware', 'data', 'living_world', 'knowledge_packs')

# (words in the line, (area, topic, depth)); first match wins
LINE_RULES = (
    (re.compile(r'\b(dragons?|dragonborn|thu.?um|elder scroll|dwemer|dwarven)\b', re.I), ('skyrim', 'ancient', 1)),
    (re.compile(r'\b(daedr\w*|vampires?|werewol\w+)\b', re.I), ('skyrim', 'daedra', 2)),
    (re.compile(r'\b(great war|concord|thalmor|justiciars?)\b', re.I), ('skyrim', 'politics', 2)),
    (re.compile(r'\b(civil war|stormcloaks?|legion|high king|jarls?)\b', re.I), ('skyrim', 'politics', 1)),
    (re.compile(r'\b(college|greybeards|companions|thieves)\b', re.I), ('skyrim', None, 2)),
    (re.compile(r'\b(bandits?|forsworn|barrows?|caves?)\b', re.I), ('hold', 'wilds', 1)),
)
# a pack entry's condition -> its tags: the narrowest place the condition names
CONDITION_RULES = ((re.compile(r'\blocation\s*:', re.I), ('village', None, 1)),
                   (re.compile(r'\bhold\s*:', re.I), ('hold', None, 1)))
_QUEST_PREFIX = re.compile(r'^(Before Helgen|After Helgen|War on|War over \([^)]*\)): ')


def _first(rules, text):
    return next((LV.tags(*found) for pattern, found in rules if pattern.search(text or '')), None)


# --- common_knowledge.txt ------------------------------------------------------------------------------------------------

def tag_line(line: str) -> str:
    """The line with a tag in front when it has none and a rule fits; header and blank lines as they are."""
    if not line.strip() or line.startswith('#') or LV.split_line(line)[0]:
        return line
    found = _first(LINE_RULES, _QUEST_PREFIX.sub('', line))
    return LV.line_tag(found) + line if found else line


def tag_common(path=COMMON, dry_run=False) -> int:
    """Tags the untagged lines of common_knowledge.txt (its line endings kept); the number of lines tagged."""
    with open(path, encoding='utf-8', newline='') as f:
        text = f.read()
    lines = text.splitlines(keepends=True)
    out = [tag_line(line.rstrip('\r\n')) + line[len(line.rstrip('\r\n')):] for line in lines]
    changed = sum(1 for a, b in zip(lines, out) if a != b)
    if changed and not dry_run:
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(''.join(out))
    return changed


# --- knowledge packs ---------------------------------------------------------------------------------------------------

def entry_defaults(entry: dict) -> dict | None:
    """Tags for a pack entry without any, from its conditions; None when it has tags or no rule fits."""
    if not isinstance(entry, dict) or any(k in entry for k in ('area', 'topic', 'depth')):
        return None
    conditions = entry.get('conditions')
    return _first(CONDITION_RULES, conditions if isinstance(conditions, str) else '')


_ID_LINE = re.compile(r'^(\s*)"id":\s*"([^"]*)"')
_CONDITIONS_LINE = re.compile(r'^(\s*)"conditions":')


def _tag_lines(found: dict, indent: str, newline: str) -> list[str]:
    return [f'{indent}"{k}": {json.dumps(v)},{newline}' for k, v in found.items() if v is not None]


def tag_pack_text(text: str) -> tuple[str, int]:
    """The pack file's text with tag lines added after each untagged entry's "conditions" line; (text, entries
    tagged). Works on the text, so the file keeps its own layout."""
    data = json.loads(text)
    wanted = {e.get('id'): entry_defaults(e) for e in data.get('entries') or [] if isinstance(e, dict)}
    wanted = {k: v for k, v in wanted.items() if v}
    out, current, tagged = [], None, 0
    for line in text.splitlines(keepends=True):
        out.append(line)
        id_match = _ID_LINE.match(line)
        if id_match:
            current = id_match.group(2)
            continue
        cond = _CONDITIONS_LINE.match(line)
        if cond and current in wanted:
            newline = line[len(line.rstrip('\r\n')):] or '\n'
            out += _tag_lines(wanted.pop(current), cond.group(1), newline)
            tagged += 1
    return ''.join(out), tagged


def tag_packs(folder=PACKS, dry_run=False) -> dict:
    """{file name: entries tagged} for the packs in the folder."""
    report = {}
    for name in sorted(f for f in os.listdir(folder) if f.lower().endswith('.json')):
        path = os.path.join(folder, name)
        with open(path, encoding='utf-8', newline='') as f:
            text = f.read()
        new_text, tagged = tag_pack_text(text)
        json.loads(new_text)  # never write a file that no longer reads
        report[name] = tagged
        if tagged and not dry_run:
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(new_text)
    return report


def main(argv) -> int:
    dry_run = '--dry-run' in argv
    print(f"common_knowledge.txt: {tag_common(dry_run=dry_run)} line(s) tagged")
    for name, tagged in tag_packs(dry_run=dry_run).items():
        print(f"{name}: {tagged} entr{'y' if tagged == 1 else 'ies'} tagged")
    print('(dry run: nothing written)' if dry_run else 'done')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
