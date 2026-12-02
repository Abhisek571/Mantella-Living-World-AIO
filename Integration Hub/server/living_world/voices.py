"""Clear Mantella voices: the Settings page's "clear_mantella_voices" setting, handed to Mantella - Direct AI Connect in
its channel file voices.json, {"int": {"clear_voices": 1 or 0}} (a missing file or key is on). Direct AI Connect's
backend reads it for every voice line: on, Mantella's voices play equally in both ears and only fade with distance
(the clear lines in Mantella - Direct AI Connect.esp); off, they play as stock Mantella's. Vanilla dialogue is never
changed. Only Mantella voices; applies from the next line."""
import logging

from . import lw_state, settings

FILE = 'voices.json'
KEY = 'clear_voices'
SETTING = 'clear_mantella_voices'


def game_value() -> bool:
    """What the backend reads now: the file's switch, on when the file or the key is missing or not a whole number."""
    value = (lw_state._read(FILE).get('int') or {}).get(KEY)
    if isinstance(value, (bool, int)):
        return bool(value)
    return True


def write(on: bool) -> bool:
    """Writes the switch when it differs from what the backend would read (a missing file already reads as on, so the
    default never writes a file). Other keys in the file are kept. True when written. Never raises."""
    on = bool(on)
    try:
        if game_value() == on:
            return False
        data = lw_state._read(FILE, retry=True)
        ints = data.get('int') if isinstance(data.get('int'), dict) else {}
        data['int'] = dict(ints, **{KEY: int(on)})
        lw_state.write_json(FILE, data)
        return True
    except Exception as e:
        logging.getLogger('Mantella').warning(f"Living World: could not save the clear voices setting ({e})")
        return False


def sync(values: dict) -> bool:
    """Hands the setting in a loaded settings dict (settings.load()) to the game side. True when the file was written."""
    return write(values.get(SETTING, settings.DEFAULTS[SETTING]))


def save_setting(on: bool, path: str = settings.PATH) -> bool:
    """For the Settings page's checkbox: stores the setting in settings.json and writes voices.json. True when
    voices.json was written (False also when it already said the same)."""
    values = settings.load(path)
    values[SETTING] = bool(on)
    settings.save(path, values)
    return sync(values)
