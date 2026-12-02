# Part of Mantella - Direct AI Connect (not in stock Mantella). Distributed under AGPL-3.0-or-later; see
# SOURCE-AND-LICENSES.txt.
"""Optional overrides for three Mantella settings, written in game by the Mantella Living World MCM with PapyrusUtil:
SKSE/Plugins/StorageUtilData/MantellaLivingWorld/annoyances.json, for example
    {"int": {"group_earshot": 1, "combat_short_replies": 0, "group_followers": 1}}
A key in the file wins over the Mantella setting of the same name: 1 = on, 0 = off. A missing file, a missing key,
a file that is not JSON, or a value that is not a whole number leaves Mantella's own setting in charge.
"""
import json
import os

OVERRIDE_KEYS = ('group_earshot', 'combat_short_replies', 'group_followers')
# Mantella runs with SKSE/Plugins/MantellaSoftware as its working folder
DEFAULT_PATH = os.path.join('..', 'StorageUtilData', 'MantellaLivingWorld', 'annoyances.json')

_memo: dict = {}  # full path -> ((mtime_ns, size), overrides): read again only when the file changed on disk


def _values(data) -> dict:
    """The key/value pairs of a parsed file: JsonUtil's "int" section, else the top level."""
    if not isinstance(data, dict):
        return {}
    section = data.get('int')
    return section if isinstance(section, dict) else data


def parse_overrides(data) -> dict[str, bool]:
    """{setting: on} for each known key with a whole-number value (true/false also taken)."""
    values = {str(key).lower(): value for key, value in _values(data).items()}
    return {key: bool(values[key]) for key in OVERRIDE_KEYS if isinstance(values.get(key), (int, bool))}


def read_overrides(path: str | None = None) -> dict[str, bool]:
    """The overrides in the file ({} on any problem)."""
    full = os.path.abspath(path or DEFAULT_PATH)
    try:
        stat = os.stat(full)
    except OSError:
        return {}
    signature = (stat.st_mtime_ns, stat.st_size)
    cached = _memo.get(full)
    if cached and cached[0] == signature:
        return dict(cached[1])
    try:
        with open(full, 'rb') as file:
            overrides = parse_overrides(json.loads(file.read().decode('utf-8-sig')))
    except (OSError, ValueError):
        overrides = {}
    _memo[full] = (signature, overrides)
    return dict(overrides)


def setting_on(config, name: str, path: str | None = None) -> bool:
    """A yes/no setting: the override file's value, else Mantella's setting, else on (it cannot be read)."""
    overrides = read_overrides(path)
    if name in overrides:
        return overrides[name]
    try:
        return bool(config.definitions.get_bool_value(name))
    except Exception:
        return True
