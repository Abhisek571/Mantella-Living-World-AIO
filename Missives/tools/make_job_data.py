"""Adds what the job lines read from each Missives job quest to missives_jobs.json: the global that holds the job's
pay ("reward:<quest>") and, for gather jobs, the global that holds how many items are wanted ("total:<quest>"). Both
are stored the way the Knowledge module stores map markers: the local FormID in "int" and its plugin in "string", under
the same key (lower case, as PapyrusUtil reads keys). The quest list ("quests") is kept as it is.
With --markers, also writes missives_places.json: the map marker of each Skyrim.esm place by name (lower case), taken
from the Knowledge module's markers.json, so a job giver can mark their job's place on the map without Knowledge.

usage: py -3 tools/make_job_data.py [--markers <Knowledge markers.json>] <Missives.esp yaml dir>
       [<MissivesExpansion.esp yaml dir> ...]
       (Spriggit YAML serializations of the plugins; run from the module folder). Only stdlib."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, 'SKSE', 'Plugins', 'StorageUtilData', 'MantellaLivingWorld')
JOBS = os.path.join(DATA_DIR, 'missives_jobs.json')
PLACES = os.path.join(DATA_DIR, 'missives_places.json')
PLACE_PLUGINS = {'Skyrim.esm'}  # Missives jobs are in the nine holds
PROPERTY_KEYS = {'GoldReward': 'reward', 'ItemTotal': 'total'}  # quest script property -> key prefix in the json
EDITOR_ID = re.compile(r'^EditorID: (\S+)', re.M)
PROPERTY = re.compile(r'Name: (\w+)\n\s+Object: ([0-9A-Fa-f]{6}):(\S+)')


def quest_properties(yaml_text: str) -> dict:
    """The global properties a job line reads, as {property: (local id, plugin)}."""
    found = {}
    for name, local_id, plugin in PROPERTY.findall(yaml_text):
        if name in PROPERTY_KEYS and name not in found:
            found[name] = (int(local_id, 16), plugin)
    return found


def read_quests(yaml_dirs: list) -> dict:
    """Every quest record in the given Spriggit dirs, as {editor id: properties}."""
    quests = {}
    for yaml_dir in yaml_dirs:
        quest_dir = os.path.join(yaml_dir, 'Quests')
        for name in sorted(os.listdir(quest_dir)):
            path = os.path.join(quest_dir, name)
            if not name.endswith('.yaml') or os.path.isdir(path):
                continue
            with open(path, encoding='utf-8') as f:
                text = f.read()
            editor_id = EDITOR_ID.search(text)
            if editor_id:
                quests[editor_id.group(1)] = quest_properties(text)
    return quests


def job_data(job_ids: list, quests: dict) -> tuple:
    """The "int" and "string" maps for the job quests, and the job ids that have no pay global."""
    ints, strings, missing = {}, {}, []
    for job_id in job_ids:
        properties = quests.get(job_id, {})
        if 'GoldReward' not in properties:
            missing.append(job_id)
        for name, prefix in PROPERTY_KEYS.items():
            if name in properties:
                local_id, plugin = properties[name]
                key = f'{prefix}:{job_id}'.lower()
                ints[key] = local_id
                strings[key] = plugin
    return ints, strings, missing


def place_markers(markers: dict) -> dict:
    """The plain place names of Knowledge's markers.json (no "hold:" or "gate:" keys) whose marker is in a
    PLACE_PLUGINS plugin, as {"int": {name: id}, "string": {name: plugin}}."""
    ints, strings = {}, {}
    for name, plugin in markers.get('string', {}).items():
        local_id = markers.get('int', {}).get(name, 0)
        if ':' in name or plugin not in PLACE_PLUGINS or not local_id:
            continue
        ints[name.lower()] = local_id
        strings[name.lower()] = plugin
    return {'int': dict(sorted(ints.items())), 'string': dict(sorted(strings.items()))}


def write_json(path: str, data: dict) -> None:
    with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(json.dumps(data, indent=1))


def main(argv: list) -> int:
    args = list(argv[1:])
    if args[:1] == ['--markers'] and len(args) >= 2:
        with open(args[1], encoding='utf-8') as f:
            places = place_markers(json.load(f))
        write_json(PLACES, places)
        print(f'{len(places["int"])} places with a map marker')
        args = args[2:]
    if not args:
        print(__doc__)
        return 2
    with open(JOBS, encoding='utf-8') as f:
        data = json.load(f)
    job_ids = data['stringList']['quests']
    ints, strings, missing = job_data(job_ids, read_quests(args))
    data['int'] = dict(sorted(ints.items()))
    data['string'] = dict(sorted(strings.items()))
    write_json(JOBS, data)
    print(f'{len(job_ids)} job quests, {len(ints)} globals; no pay global: {missing or "none"}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
