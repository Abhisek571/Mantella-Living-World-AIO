"""The MCM's Annoyances page (MLW_Annoyances.psc) writes a few switches it cannot set on the game side into
StorageUtilData/MantellaLivingWorld/annoyances.json, as PapyrusUtil JSON: {"int": {"talked_often": 0, ...}}.
0 = off. A group that is on removes its keys, so a missing key (or file) leaves the Hub's own setting in charge.
Mantella's side reads the same file for its own keys (group_earshot, combat_short_replies, group_followers)."""
import logging
import time

from . import lw_state

FILE = 'annoyances.json'
FOLLOWERS_FILE = 'followers_settings.json'  # Followers' own switches; own_leave is set by the "Losing favour" group
HUB_KEYS = ('talked_often', 'stranger_names', 'gossip_news', 'reputation_line', 'strangeness', 'debt_lines',
            'broken_promises', 'grudges', 'intimacy_lines')  # the keys this server reads


def allowed(key: str, default: bool = True, file: str = FILE) -> bool:
    """False only when the file (the bridge file, or a module's settings file in the same folder) holds a whole number 0
    for key; anything else (missing, unreadable) gives default."""
    values = lw_state._read(file).get('int')
    if not isinstance(values, dict):
        return default
    value = values.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value != 0


# --- the groups, chosen on the web page or in the MCM --------------------------------------------------------------
# The Annoyances page in Mantella's Living World tab writes StorageUtilData/MantellaLivingWorld/annoyance_groups.json:
# {"int": {"walkups": 1, ...}, "string": {"changed": "<stamp>", "changed_by": "page"}}. The game reads it in
# MLW_Annoyances.ApplyAll (after every loading screen and when the MCM opens or closes): a stamp that save has not applied
# yet goes into the group globals. The game writes its own changes back (changed_by "mcm", a new stamp), so the file always
# holds the latest choice and a stale one can never undo an MCM change.
GROUP_FILE = 'annoyance_groups.json'
PAGE = 'page'

# (name, label, on by default, what turning it off stops), in the order of the group globals (MLW_Annoyances.Groups()).
GROUPS = [
    ('walkups', 'NPCs start talking to you', True,
     'Off stops NPCs walking up or speaking first, on waking beside you and after a scene.'),
    ('followers', 'Follower remarks and party banter', True,
     'Off stops party banter, followers bringing up waiting, your habits, your jobs and the night watch, and '
     'complaints about food and sleep.'),
    ('scenes', 'Scene interruptions', True,
     'Off stops onlookers being noticed, a partner setting the pace or place, NPCs being in no mood, and NPCs refusing or ending a touch.'),
    ('favour', 'Losing favour', False,
     'Off stops NPCs thinking less of you: lower regard, lost affection, a jealous partner, a resentful ex, a follower '
     'walking out or refusing to join.'),
    ('money', 'Money and bounties', True,
     "Off stops letters from lenders about an overdue debt, debts coming up in every talk, and guards adding a bounty on a "
     "witness's word."),
    ('reminders', 'Reminders and repeated remarks', True,
     'Off stops remarks on your clothes, the hour, powers used in town, your nights at the inn, goods you carry, your '
     'hunger, cold, wounds or illness, what changed since you last met, and how often you were intimate.'),
    ('hearing', 'Talk limits', True,
     'Off lets NPCs out of earshot hear you, guild business be talked anywhere, replies run full length in a fight, '
     'and NPCs who never learned your name use your real name.'),
    ('gossip', 'Gossip and reputation', True,
     'Off stops news of your deeds reaching people who were not there, NPCs knowing your reputation, witnesses knowing '
     'you are a vampire or werewolf, and friends noticing someone you command.'),
    ('grudges', 'Grudges', True,
     'Off stops NPCs bringing up the worst thing you did to them, a promise you broke, a recent death or a hit in '
     'their family, or that you struck them, stole from them, woke them or slept in their bed.'),
]
# The order both Annoyances pages show the groups in (consequences together); GROUPS keeps the order of the globals.
DISPLAY_ORDER = ('walkups', 'followers', 'reminders', 'gossip', 'grudges', 'favour', 'money', 'scenes', 'hearing')
# The modules whose settings each group changes (the rows of MLW_Annoyances.Rows()); Integration Hub covers the Hub's
# own switches and Mantella's side.
GROUP_MODULES = {
    'walkups': ('World', 'Survival', 'Relationships'),
    'followers': ('World', 'Followers', 'Missives', 'Survival', 'Integration Hub', 'Quests'),
    'scenes': ('OStim Expansion', 'Arousal', 'Touch'),
    'favour': ('Relationships', 'Touch', 'Followers'),
    'money': ('World', 'Integration Hub'),
    'reminders': ('World', 'Arousal', 'Missives', 'Survival', 'Quests', 'Integration Hub'),
    'hearing': ('Integration Hub', 'Quests', 'Touch'),
    'gossip': ('Integration Hub', 'Survival'),
    'grudges': ('Integration Hub', 'World', 'Relationships', 'Survival'),
}
GROUP_DEFAULTS = {name: default for name, _, default, _ in GROUPS}


def displayed_groups() -> list:
    """GROUPS in DISPLAY_ORDER (the pages' order); a group DISPLAY_ORDER does not name goes last."""
    rank = {name: i for i, name in enumerate(DISPLAY_ORDER)}
    return sorted(GROUPS, key=lambda group: rank.get(group[0], len(rank)))


def _stored_on(value, default: bool) -> bool:
    """A stored group value as on/off: a whole number (0 = off); anything else gives default."""
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value != 0


def _maps() -> tuple[dict, dict, dict]:
    """(the whole file, its "int" map, its "string" map) as they are now; empty maps when missing or unreadable."""
    data = lw_state._read(GROUP_FILE, retry=True)
    ints = data.get('int') if isinstance(data.get('int'), dict) else {}
    strings = data.get('string') if isinstance(data.get('string'), dict) else {}
    return data, ints, strings


def group_values() -> dict:
    """{group: True when allowed}, the latest choice from this page or the game; a group the file lacks has its default."""
    _, ints, _ = _maps()
    return {name: _stored_on(ints.get(name), default) for name, default in GROUP_DEFAULTS.items()}


def changed_by() -> str:
    """Who made the latest choice: 'page', 'mcm', or '' (only the game's own copy of its state, or no file yet)."""
    _, _, strings = _maps()
    value = strings.get('changed_by')
    return value if isinstance(value, str) else ''


def new_stamp(clock=time.time) -> str:
    """A "changed" value the game has never applied: the time of the save in milliseconds."""
    return f'{PAGE}-{int(clock() * 1000)}'


def save_groups(chosen: dict, stamp: str | None = None) -> bool:
    """Writes every group (1 allowed, 0 stopped) with a new stamp; other keys in the file are kept. A group missing
    from chosen keeps its current value. True when written; never raises."""
    try:
        data, ints, strings = _maps()
        current = group_values()
        wanted = {name: int(bool(chosen.get(name, current[name]))) for name in GROUP_DEFAULTS}
        data['int'] = dict(ints, **wanted)
        data['string'] = dict(strings, changed=stamp or new_stamp(), changed_by=PAGE)
        lw_state.write_json(GROUP_FILE, data)
        return True
    except Exception as e:
        logging.getLogger('Mantella').warning(f"Living World: could not save the Annoyances groups ({e})")
        return False
