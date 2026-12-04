"""Knowledge inside Mantella: for the NPCs in the current conversation (from the game's file channel) it adds
  - to the system prompt: common knowledge, one identity line per NPC and "never been inside" lines (cached; places
    been with the player count as been inside), and
  - to the system prompt as well: each NPC's home digest (who rules their town, the inn, the temple, the smith; cached),
  - to the newest message: lore lines about names the player just mentioned, the place the talk is in ("who rules
    this town?") or what was just talked about ("tell me more"), within the lore budget (not cached).
Nothing is added when the game hasn't said who is talking."""
import json
import logging
import os
import re

from . import knowledge as K
from . import dragonborn as DB
from . import home_digest as HD
from . import knows as N
from . import levels as LV
from . import mic_names as MN
from . import name_fix as NF
from . import lore as L
from . import world_knowledge as WK

HERE = os.path.dirname(os.path.abspath(__file__))
# Mantella runs with SKSE/Plugins/MantellaSoftware as its working folder
CHANNEL_DIR = os.path.normpath(os.path.join(os.getcwd(), '..', 'StorageUtilData', 'MantellaLivingWorld'))
HUB_SETTINGS = os.path.join(os.path.dirname(HERE), 'living_world', 'settings.json')
DEFAULT_LORE_BUDGET = 150
MIN_LORE_BUDGET, MAX_LORE_BUDGET = 50, 600  # lore is sent again on every reply, so the setting is capped
JOB_WORDS = {'court': 'member of the court', 'court_wizard': 'court wizard', 'commoner': 'local', 'creature': 'being', 'caravan': 'caravan trader'}
TRAVEL = {'home': 'rarely leaves {home}', 'regional': 'travels around {hold}', 'province': 'travels all over Skyrim'}

_log = logging.getLogger('Mantella')
_state = {'speakers': None, 'sent': set(), 'recent': {}, 'messages': 0, 'knows': '', 'knows_for': None}
_common = {'text': None}


def reset():
    _state.update(speakers=None, sent=set(), recent={}, messages=0, knows='', knows_for=None)


def _read(path):
    """A JSON object file as a dict ({} when missing, broken or not an object); see WK._read_json for the decoding."""
    data = WK._read_json(path)
    return data if isinstance(data, dict) else {}


_BASE_ID = re.compile(r'[0-9A-Fa-f]{1,8}')


def _is_base_id(value) -> bool:
    """A base or form id as the game and the exe write it: 1 to 8 hex digits."""
    return isinstance(value, str) and bool(_BASE_ID.fullmatch(value))


# Papyrus strings are case-insensitive and the game reuses a spelling it already holds, so a key written as "name" can
# come out as "Name". Keys of the game's JsonUtil files are read without case (the Integration Hub does the same).
def _section(data, kind: str) -> dict:
    found = next((v for k, v in data.items() if str(k).lower() == kind.lower()), None) if isinstance(data, dict) else None
    return found if isinstance(found, dict) else {}


def _game(data, kinds=('int', 'float', 'string', 'stringList')) -> dict:
    """A game file's JsonUtil typed values ({"string": {"Name": ...}, ...}) as one dict with lower-case keys."""
    out = {}
    for kind in kinds:
        for k, v in _section(data, kind).items():
            out.setdefault(str(k).strip().lower(), v)
    return out


def _conversation() -> dict:
    return _game(_read(os.path.join(CHANNEL_DIR, 'conversation.json')))


_NUMBERED_NAME = re.compile(r'^(.*\S)\s+\d+\Z')  # Mantella numbers two people of one name in a talk: "Guard 2"


def _same_name(a, b) -> bool:
    return ' '.join(str(a or '').split()).lower() == ' '.join(str(b or '').split()).lower()


def _name_fits(file_name, speaker_name) -> bool:
    if _same_name(file_name, speaker_name):
        return True
    m = _NUMBERED_NAME.match(str(speaker_name or '').strip())
    return bool(m) and _same_name(file_name, m.group(1))


def _npc(base: str, kinds=('int', 'float', 'string', 'stringList')) -> dict:
    """The game's npc/<6 hex>.json, or {} when it holds another NPC: the file is shared by NPCs of different plugins
    whose base ids end in the same digits (a light plugin's FExxx id and a vanilla one). Its name must fit the name
    Direct AI Connect gives for this id, or, when the exe's names do not line up with its ids, one of those names."""
    data = _game(_read(os.path.join(CHANNEL_DIR, 'npc', base.upper() + '.json')), kinds)
    found = data.get('name')
    if isinstance(found, str) and found.strip():
        by_id, names = exe_speaker_names()
        want = by_id.get(_id_number(base))
        if (want and not _name_fits(found, want)) or (not want and names and not any(_name_fits(found, n) for n in names)):
            _log.log(23, f"Knowledge: npc/{base.upper()}.json holds {found!r}, not this "
                         f"speaker (another plugin's NPC with the same last digits); left out")
            return {}
    return data


def speaker_name(base: str):
    """The speaker's name: Direct AI Connect's for this id, else the npc file's (when it is not another NPC's)."""
    by_id, _ = exe_speaker_names()
    name = by_id.get(_id_number(base)) or _npc(base).get('name')
    return name.strip() if isinstance(name, str) and name.strip() else None


def profile_of(base: str, name) -> dict | None:
    """The NPC's profile from profiles.json, else one built from the game's npc file (most modded NPCs: their home,
    hold, job and race, see K.game_profile); None without a name or either source."""
    if not name:
        return None
    profile = K.profile_for(name, '', base) or K.game_profile(name, base, _npc(base))
    return K.with_visits(profile, visited(base)) if profile else None


def _checked() -> dict:
    """MLWK_Checks' knowledge_checked.json as one dict with lower-case keys; {} when it holds another character's."""
    flat = _game(_read(os.path.join(CHANNEL_DIR, WK.CHECKED_FILE)))
    player = _conversation().get('player')
    theirs = flat.get('player')
    if isinstance(player, str) and player and isinstance(theirs, str) and theirs and theirs != player:
        return {}
    return flat


def _checked_list(checked: dict, kind: str, base: str):
    """One NPC's list in the checked file ("<kind>:<base id>"), or None when the game side has not written it."""
    for key, values in checked.items():
        list_kind, _, list_base = key.partition(':')
        if list_kind == kind and K.same_base(list_base, base) and isinstance(values, list):
            return [v.strip() for v in values if isinstance(v, str) and v.strip()]
    return None


def visited(base: str) -> list[str]:
    """The places this NPC has been to with the player (MLWK_Checks' "visited:<base id>", written when they joined the
    talk); [] without them or when the file holds another character's."""
    return _checked_list(_checked(), 'visited', base) or []


def dead_people() -> set[str]:
    """Base ids of the people the speakers' knowledge names whom the game found dead (MLWK_Checks' "dead:<base id>")."""
    return {key.partition(':')[2] for key, value in _checked().items()
            if key.startswith('dead:') and value == 1 and not isinstance(value, bool)}


MAGIC_SCHOOLS = {'alteration', 'conjuration', 'destruction', 'illusion', 'restoration'}


def _and_join(items) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def skills_text(name: str, skills, spells) -> str:
    """"Hroki is best at Smithing and Archery, and knows no spells." from MLWK_Checks' lists; "" when the game side
    has not looked. "Knows no spells" only when no magic school is among their best skills: a mage whose spells come
    from leveled lists (which the game side cannot read) is never told she has none."""
    if skills is None:
        return ''
    text = f"{name} is best at {_and_join(skills)}" if skills else name
    joiner = ', and ' if skills else ' '
    if spells:
        text += f"{joiner}casts {_and_join(spells)}"
    elif not MAGIC_SCHOOLS & {s.lower() for s in skills}:
        text += f"{joiner}knows no spells"
    return text + '.' if text != name else ''


def skill_lines(pairs) -> list[str]:
    """Skills and spells the NPC really has, one line per speaker the game side checked."""
    checked = _checked()
    lines = (skills_text(p.get('name', '?'), _checked_list(checked, 'skills', base), _checked_list(checked, 'spells', base))
             for base, p in pairs)
    return [line for line in lines if line]


def speaker_pairs() -> list[tuple[str, dict]]:
    """(base id, Knowledge profile) of each NPC in the conversation that has a profile."""
    ids = speaker_ids()
    out = []
    for base in ids:
        if not _is_base_id(base):
            continue
        profile = profile_of(base, speaker_name(base))
        if profile:
            out.append((base, profile))
    return out


def speaker_profiles() -> list[dict]:
    """Knowledge profiles of the NPCs the game says are in the conversation."""
    return [profile for _, profile in speaker_pairs()]


def lore_budget() -> int:
    value = _read(HUB_SETTINGS).get('lore_budget')
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        return DEFAULT_LORE_BUDGET
    return min(MAX_LORE_BUDGET, max(MIN_LORE_BUDGET, value))


# Lines of common_knowledge.txt that hold only before or only after the dragon attack on Helgen
HELGEN_QUESTS = ('MQ101', 'MQ102', 'MQ104')
_BEFORE, _AFTER = 'Before Helgen: ', 'After Helgen: '
# Lines that hold only while the civil war goes on, or only after one side won (World's CWFinale done + war_side)
WAR_END_QUEST = 'CWFinale'
_WAR = {'on': 'War on: ', 'Legion': 'War over (Legion): ', 'Stormcloaks': 'War over (Stormcloaks): '}


def before_helgen(states) -> bool:
    """True only when World says the main quest has not reached Helgen yet. Without World it has: the game opens there."""
    return isinstance(states, dict) and all(states.get(q) == 0 for q in HELGEN_QUESTS)


def war_state(states) -> str:
    # 'Legion' or 'Stormcloaks' once World says that side won the civil war, else 'on'
    if isinstance(states, dict) and states.get(WAR_END_QUEST) == 2 and states.get('war_side') in ('Legion', 'Stormcloaks'):
        return states['war_side']
    return 'on'


def speaker_levels(base: str, profile=None, name=None) -> dict | None:
    """The speaker's knowledge levels from the Integration Hub (their saved ones, else from their profile and the
    game's groups and npc file), or None without the Hub or with its knowledge_levels setting off."""
    npc = _npc(base, ('int', 'string', 'stringList'))
    profile = profile if isinstance(profile, dict) else {}
    race = npc.get('race') if isinstance(npc.get('race'), str) and npc['race'].strip() else profile.get('race')
    groups = npc.get('groups') if isinstance(npc.get('groups'), list) else None
    return LV.for_npc(name or profile.get('name'), race, profile, groups, _read(HUB_SETTINGS), npc)


def common_knowledge(states=None, all_levels=None) -> str:
    """The common knowledge lines that hold now. all_levels: the speakers' knowledge levels; a tagged line is kept when
    at least one of them reaches its depth (None or []: every line)."""
    if _common['text'] is None:
        try:
            with open(os.path.join(K.data_dir(), 'common_knowledge.txt'), encoding='utf-8') as f:
                _common['text'] = f.read().strip()
        except OSError:
            _common['text'] = ''
    drop, keep = (_AFTER, _BEFORE) if before_helgen(states) else (_BEFORE, _AFTER)
    war = _WAR[war_state(states)]
    drop = (drop,) + tuple(p for p in _WAR.values() if p != war)
    lines = []
    for tagged in _common['text'].splitlines():
        line_tags, l = LV.split_line(tagged)
        if l.startswith(drop) or not LV.fits_anyone(line_tags, all_levels):
            continue
        prefix = next((p for p in (keep, war) if l.startswith(p)), '')
        lines.append(l[len(prefix):])
    return '\n'.join(lines)


DAYS_AGO = {0: 'today', 1: 'yesterday'}
MAX_DAYS_AGO = 30  # older news needs no date


def _days_ago(day, today) -> str:
    """"today", "yesterday", "5 days ago", or "" when the day is unknown (-1: it had changed before the game side
    looked), in the future, or long past."""
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (day, today)) or day < 0 or today < day:
        return ''
    days = today - day
    return DAYS_AGO.get(days, f"{days} days ago" if days <= MAX_DAYS_AGO else '')


def ruler_lines(checked: dict) -> list[str]:
    """One line per hold the civil war took from its starting Jarl (MLWK_Checks' "ruler:<hold>"), so nobody still
    names the deposed one as ruler. Nothing while every hold has its starting Jarl."""
    lines = []
    for key, ruler in sorted(checked.items()):
        kind, _, hold_key = key.partition(':')
        if kind != 'ruler' or not isinstance(ruler, str) or not ruler.strip():
            continue
        hold = K.norm_hold(hold_key) or hold_key
        was = checked.get('ruler_was:' + hold_key)
        line = f"Jarl of {hold} now: {ruler.strip()}" + (f", in place of {was.strip()}" if isinstance(was, str) and was.strip() else '')
        when = _days_ago(checked.get('ruler_day:' + hold_key), checked.get('day'))
        lines.append(line + (f"; the hold changed hands {when}." if when else '.'))
    return lines


def current_rulers(checked: dict) -> dict:
    """{hold: {"ruler", "was"}} of the holds the civil war took from their starting Jarl (MLWK_Checks' "ruler:<hold>"
    and "ruler_was:<hold>"); {} while every hold has its starting Jarl."""
    out = {}
    for key, ruler in checked.items():
        kind, _, hold_key = key.partition(':')
        if kind != 'ruler' or not isinstance(ruler, str) or not ruler.strip():
            continue
        was = checked.get('ruler_was:' + hold_key)
        out[K.norm_hold(hold_key) or hold_key] = {'ruler': ruler.strip(), 'was': was.strip() if isinstance(was, str) else ''}
    return out


def home_digest(pairs, all_levels, checked: dict, dead) -> str:
    """Each speaker's home digest (home_digest.py), gated by their knowledge levels; Jarls as the war left them."""
    rulers = current_rulers(checked)
    return HD.digest_block([(p.get('name', '?'), p, HD.digest_lines(p, levels, rulers, dead))
                            for (_, p), levels in zip(pairs, all_levels)])


def identity_text(p: dict) -> str:
    """One NPC's identity line and "never been inside" line, worked out from the profile."""
    return identity_lines([dict(p, lines=None)])


def identity_lines(profiles: list[dict]) -> str:
    """The identity lines for the speakers: shipped ready-made in profiles.json ("lines", tools/build_lines.py); worked
    out here for a profile without them."""
    lines = []
    for p in profiles:
        if isinstance(p.get('lines'), str) and p['lines'].strip():
            lines.append(p['lines'].strip())
            continue
        name, home, hold = p.get('name', '?'), p.get('home'), p.get('hold')
        if K.is_game_built(p) and not (home or hold):
            continue  # the game gave no home: "a local in Skyrim" could be wrong for a far-away mod's NPC
        job = JOB_WORDS.get(p.get('profession'), (p.get('profession') or 'local').replace('_', ' '))
        job = ('an ' if job[:1] in 'aeiou' else 'a ') + job
        travel = TRAVEL.get(p.get('travel'), '').format(home=home, hold=hold or 'Skyrim') if home or p.get('travel') == 'province' else ''
        where = ', '.join(w for w in (home, hold) if w) or 'Skyrim'
        origin = p.get('origin_province')
        line = f"Identity: {name} is {job} in {where}" + (f", from {origin}" if origin and origin != 'Skyrim' else '')
        lines.append(line + (f"; {travel}." if travel else '.'))
        never = [t['place'] for t in p.get('ties', []) if isinstance(t, dict) and t.get('place') and not t.get('inside')
                 and t['place'].lower() != (home or '').lower() and t.get('level') != 5]  # home and level 5: been there
        if never:
            lines.append(f"{name} has never been inside {', '.join(never)}.")
    return '\n'.join(lines)


def world() -> dict:
    """The World module's world.json (plain JSON), or {} without World, or while it still holds another
    character's or a later save's state: World is rewriting it after a load ("loading" 1), its player is not the one
    talking, or its day is later than today."""
    data = _read(os.path.join(CHANNEL_DIR, 'world.json'))
    if not data or data.get('loading') == 1:
        return {}
    conv = _conversation()
    player, today = conv.get('player'), conv.get('day')
    if isinstance(player, str) and player and isinstance(data.get('player'), str) and data['player'] \
            and data['player'] != player:
        return {}
    day = data.get('day')
    if isinstance(today, int) and isinstance(day, (int, float)) and not isinstance(day, bool) and int(day) > today:
        return {}
    return data


def quest_states():
    """{quest editor id: 0 not started, 1 running, 2 done} from World, or None without World. Also holds
    'war_side' (the side the player joined in the civil war) when World knows it."""
    data = world()
    states = data.get('quest_state')
    if not isinstance(states, dict):
        return None
    out = {k: v for k, v in states.items() if isinstance(v, int)}
    if data.get('war_side') in ('Legion', 'Stormcloaks'):
        out['war_side'] = data['war_side']
    return out


_resources = {'data': None}


def gather_hints(profiles) -> list[str]:
    """For speakers with a Missives job asking for an ore (their file's "job"): up to two mines they would know,
    their own hold first (data/resources.json, built from the lore by tools/build_resources.py)."""
    if _resources['data'] is None:
        _resources['data'] = _read(os.path.join(K.data_dir(), 'resources.json'))
    wanted = [p.get('name') for p in profiles]
    lines = []
    for base, profile in speaker_pairs():  # each job stays with the NPC whose file it is in
        if profile.get('name') not in wanted:
            continue
        job = _npc(base).get('job')
        job = job if isinstance(job, str) else ''
        for ore, mines in _resources['data'].items():
            if ore.lower() in job.lower():
                mines = sorted(mines, key=lambda m: m.get('hold') != profile.get('hold'))[:2]
                names = ' or '.join(f"{m['mine']} in {m['hold']}" if m.get('hold') else m['mine'] for m in mines)
                lines.append(f"{profile.get('name')} knows where {ore} is mined: {names}.")
    return lines


# Stock bios carry lines for quest stages ("If the golden claw has been returned: ..."). The NPC's own block now says
# what holds at the current stage, so those lines would contradict it. Character lines ("When flirting: ...") stay.
_STAGE_LINE = re.compile(r'^(If|Once|After|Before)\b([^\n:]*):.*$\n?', re.M)
# a condition about the story, not about the character ("If asked about her past:" stays)
_STAGE_WORDS = re.compile(r'\b(you (finish|complete|start|return|bring|found|find)|has been (returned|completed|found|done)|'
                          r'quest|after the|before the|once the)\b', re.I)
_quest_titles = {'list': None}


def _is_stage(condition: str) -> bool:
    if _quest_titles['list'] is None:
        _quest_titles['list'] = [t.lower() for t in _read(os.path.join(K.data_dir(), 'quest_ids.json')) if len(t) > 6]
    low = condition.lower()
    return bool(_STAGE_WORDS.search(condition)) or any(t in low for t in _quest_titles['list'])


def strip_stage_lines(text: str) -> str:
    return _STAGE_LINE.sub(lambda m: '' if _is_stage(m.group(2)) else m.group(0), text).rstrip()


def mode() -> str:
    """'full' (profiles and lore), 'profiles' (no lore lines) or 'off', from the Living World tab."""
    value = _read(HUB_SETTINGS).get('knowledge_mode')
    return value if value in ('full', 'profiles', 'off') else 'full'


_bio_fixes = {'list': None}


def fix_bios(text: str, names) -> str:
    """Mantella's stock bios with known mistakes fixed (data/bio_fixes.json: a wrong name, or a later quest told as
    already done), for the NPCs talking. Their own file is never changed."""
    if _bio_fixes['list'] is None:
        try:
            with open(os.path.join(K.data_dir(), 'bio_fixes.json'), encoding='utf-8') as f:
                _bio_fixes['list'] = [x for x in json.load(f) if isinstance(x, dict) and x.get('find')]
        except (OSError, ValueError):
            _bio_fixes['list'] = []
    for fix in _bio_fixes['list']:
        if fix.get('name') in names:
            text = text.replace(fix['find'], fix.get('replace') or '')
    return text


def exe_speaker_ids() -> list[str]:
    """Base ids of the NPCs Direct AI Connect is answering for (6 hex digits, upper case), set before each request;
    [] outside Mantella or with an exe that does not expose them."""
    try:
        from src import extensions as src_extensions
        ids = getattr(src_extensions.registry(), 'speaking_ids', None)
    except Exception:  # noqa: BLE001 - not inside Mantella, or an older exe
        return []
    return [i.upper() for i in ids if _is_base_id(i)] if isinstance(ids, list) else []


def _id_number(base_id):
    try:
        return int(str(base_id).strip(), 16)
    except ValueError:
        return None


def exe_speaker_names():
    """({base id number: name}, [names]) of the NPCs Direct AI Connect is answering for: its "speaking" names line up
    with speaking_ids one to one, else the dict is empty and only the names are known. ({}, []) without them."""
    try:
        from src import extensions as src_extensions
        registry = src_extensions.registry()
        ids, text = getattr(registry, 'speaking_ids', None), getattr(registry, 'speaking', None)
    except Exception:  # noqa: BLE001 - not inside Mantella, or an older exe
        return {}, []
    if not isinstance(text, str) or not text.strip():
        return {}, []
    names = [n.strip() for n in text.split(', ')]
    numbers = [_id_number(i) if isinstance(i, str) and _is_base_id(i.strip()) else None
               for i in ids] if isinstance(ids, list) else []
    if numbers and len(names) == len(numbers) and None not in numbers and all(names):
        return dict(zip(numbers, names)), names
    return {}, [n for n in names if n]


def speaker_ids() -> list[str]:
    """The conversation's NPC base ids. The exe's ids win whenever it gives them: the game writes conversation.json
    only after Mantella sent its greeting request, so the file can still name the last talk's speakers (even more of
    them than this talk has). Without the exe's ids, the file's are used."""
    ids = _conversation().get('speakers') or []
    ids = [i for i in ids if isinstance(i, str)] if isinstance(ids, list) else []
    exe = exe_speaker_ids()
    if exe:
        return exe
    return ids


def world_speakers() -> list[dict]:
    """Every NPC in the conversation (a profile or not), as world knowledge conditions read them."""
    out = []
    for base in speaker_ids():
        if not _is_base_id(base):
            continue
        flat = _npc(base, ('int', 'string', 'stringList'))
        name = speaker_name(base)
        if name:
            flat = dict(flat, name=name)
        profile = profile_of(base, name)
        view = WK.npc_view(base, flat, profile, speaker_levels(base, profile, name))
        if view['name']:
            out.append(view)
    return out


def write_checks(packs=None, state=None) -> bool:
    """Writes knowledge_checks.json (what the game reads when an NPC joins) for the packs in use; never raises."""
    try:
        packs = WK.load_packs() if packs is None else packs
        return WK.write_checks(CHANNEL_DIR, packs, WK.load_state() if state is None else state)
    except Exception as e:  # noqa: BLE001 - a broken pack never stops Mantella
        _log.warning(f"Knowledge: game checks not written ({e})")
        return False


def _world_inputs():
    """(packs, state, speakers, game data) for world knowledge; the game side's check list is refreshed on the way."""
    packs = WK.load_packs()
    if not packs:
        return [], None, [], None
    state = WK.load_state()
    write_checks(packs, state)
    player = _conversation().get('player') or ''
    game = WK.game_state(_read(os.path.join(CHANNEL_DIR, WK.CHECKED_FILE)), world(), player)
    return packs, state, world_speakers(), game


def _with_player(text: str) -> str:
    """A pack's "{player}" as the player's name (packs are shared by every character)."""
    return text.replace('{player}', _conversation().get('player') or 'the traveller') if '{player}' in text else text


def world_block() -> str:
    """The "always" world knowledge entries for the speakers, within the World Knowledge budget."""
    try:
        packs, state, speakers, game = _world_inputs()
        if not packs or not speakers:
            return ''
        chosen = WK.select(packs, state, speakers, game, 'always', state['budget'])
        if chosen:
            _log.log(23, f"Knowledge: {len(chosen)} world knowledge line(s) in the system prompt")
        return _with_player(WK.system_block(chosen, speakers))
    except Exception as e:  # noqa: BLE001 - optional, never break the reply
        _log.warning(f"Knowledge: world knowledge left out ({e})")
        return ''


def world_reply_lines(text: str, budget: int) -> tuple[list[str], int]:
    """The "relevant" entries the player's line touches, each told once per talk: (lines, tokens used)."""
    try:
        packs, state, speakers, game = _world_inputs()
        if not packs or not speakers:
            return [], 0
        chosen = WK.select(packs, state, speakers, game, 'relevant', budget, text, sent=_state['sent'])
        return [_with_player(l) for l in WK.reply_lines(chosen)], sum(WK.tokens(e['text']) + 4 for e, _ in chosen)
    except Exception as e:  # noqa: BLE001
        _log.warning(f"Knowledge: world knowledge left out ({e})")
        return [], 0


def _with_world(out: dict, block: str) -> dict:
    # in the 'knows' part, which the Hub's layout already places with the fixed text before the cache point
    if block:
        out['knows'] = f"{out['knows']}\n\n{block}" if out.get('knows') else block
    return out


def system_parts(parts: dict, ctx) -> dict:
    if mode() == 'off':
        return parts
    pairs = speaker_pairs()
    profiles = [profile for _, profile in pairs]
    if not profiles:
        # the Hub leaves the Dragonborn news to Knowledge, so NPCs without a profile still get the far/rumour wording
        player = _conversation().get('player') or 'the traveller'
        line = DB.line(quest_states(), {}, player, _read(HUB_SETTINGS).get('dragonborn_secret') is True)
        block = world_block()
        if not line and not block:
            return parts
        out = dict(parts)
        if line:
            out['identity'] = line
        return _with_world(out, block)
    # Only adds parts: the Integration Hub's layout names where they go ('__order__') and the cache points.
    out = dict(parts)
    if isinstance(out.get('background'), str):
        out['background'] = fix_bios(out['background'], {K.own_name(p) for p in profiles})
    states = quest_states()
    all_levels = [speaker_levels(base, p) for base, p in pairs]
    checked = _checked()
    out['common_knowledge'] = '\n'.join(t for t in [common_knowledge(states, all_levels)] + ruler_lines(checked) if t)
    player = _conversation().get('player') or 'the traveller'
    secret = _read(HUB_SETTINGS).get('dragonborn_secret') is True
    dead = dead_people()
    lines = [identity_lines(profiles)] + list(dict.fromkeys(l for l in (DB.line(states, p, player, secret) for p in profiles) if l))
    lines += skill_lines(pairs) + gather_hints(profiles) + [home_digest(pairs, all_levels, checked, dead)]
    out['identity'] = '\n'.join(l for l in lines if l)
    # the whole talk shares one prompt: with others there, a secret is marked as never said in front of them
    # speaker_ids, not the raw file: at a talk's first request conversation.json still names the last talk's speakers
    talkers = len(speaker_ids())
    # the game's base id, not the profile's: a namesake from another plugin never gets this NPC's knowledge or secret
    # a profile built from game data has no knows lines or secret of its own (a namesake's never reach it)
    knows = ['' if K.is_game_built(p) else N.knows_block(p.get('name'), base, states, speakers=max(talkers, len(profiles)),
                                                         dead=dead) for base, p in pairs]
    _state['knows'] = '\n'.join(knows)
    _state['knows_for'] = tuple(p.get('name') for p in profiles)  # the talk's first reply keeps it (extra_user_text)
    if any(knows):
        out['knows'] = '\n\n'.join(k for k in knows if k)
        if isinstance(out.get('background'), str):
            out['background'] = strip_stage_lines(out['background'])
    return _with_world(out, world_block())


def _text_of(message) -> str:
    content = message.get('content') if isinstance(message, dict) else None
    if isinstance(content, list):
        content = ' '.join(p.get('text', '') for p in content if isinstance(p, dict) and p.get('type') == 'text')
    return content if isinstance(content, str) else ''


def _player_line(ctx) -> str:
    for message in reversed(ctx.get('messages') or []):
        if message.get('role') == 'user':
            return _without_events(_text_of(message))
    return ''


def _last_reply(ctx) -> str:
    """The NPCs' reply just before the player's newest line ('' at the greeting)."""
    messages = ctx.get('messages') or []
    newest = next((i for i in range(len(messages) - 1, -1, -1) if messages[i].get('role') == 'user'), None)
    if newest is None:
        return ''
    reply = next((m for m in reversed(messages[:newest]) if m.get('role') == 'assistant'), None)
    return _without_events(_text_of(reply)) if reply else ''


# Mantella's "# Current Scene" names the place: "You are now in Riverwood." or "The location is now Riverwood."
_SCENE_PLACE = re.compile(r'^# Current Scene[ \t]*\n(?:.*\n)*?.*?\b(?:You are now in|The location is now|The location is)\s+'
                          r'(.+?)\.(?=\s|$)', re.M)


def talk_place(ctx) -> str:
    """Where the talk is: the place Mantella's scene names, else a speaker's location from the game's npc file; ''
    when neither says."""
    messages = ctx.get('messages') or []
    system = _text_of(messages[0]) if messages and messages[0].get('role') == 'system' else ''
    found = _SCENE_PLACE.search(system)
    if found:
        return found.group(1).strip()
    for base in speaker_ids():
        location = _npc(base, ('string',)).get('location') if _is_base_id(base) else None
        if isinstance(location, str) and location.strip():
            return location.strip()
    return ''


_BRACKETED = re.compile(r'\([^()]*\)')


def _split_events(text) -> tuple[str, str]:
    """(the player's words, the bracketed event lines Mantella puts before them), nested ones too: a one-level strip of
    "(Characters nearby (from nearest to furthest): Diego, Pedro)" left the bystanders' names to look up as if the
    player had asked about them."""
    text, events = str(text or ''), []
    for _ in range(3):
        events += _BRACKETED.findall(text)
        text = _BRACKETED.sub(' ', text)
    return ' '.join(text.split()), ' '.join(events)


def _without_events(text) -> str:
    return _split_events(text)[0]


class _NpcSent:
    """One NPC's view of the talk's shared `sent` set: the same keys, prefixed with who was told."""

    def __init__(self, shared, prefix):
        self.shared, self.prefix = shared, prefix

    def __contains__(self, key):
        return f"{self.prefix}{key}" in self.shared

    def add(self, key):
        self.shared.add(f"{self.prefix}{key}")


def _track_talk(ctx, profiles) -> None:
    """Notices a new talk (other people, or a shorter thread than last time): lore may be told again."""
    # NPCs without a profile only matter to world knowledge, so they tell a new talk only when nobody has a profile
    names = tuple(p.get('name') for p in profiles) or tuple(s['name'] for s in world_speakers())
    count = len(ctx.get('messages') or [])
    if names != _state['speakers'] or count < _state['messages']:
        # the knows block system_parts just built for these same speakers stays: it is this talk's prompt
        keep = names == _state['speakers'] or names == _state.get('knows_for')
        _state.update(speakers=names, sent=set(), recent={}, knows=_state['knows'] if keep else '')
    _state['messages'] = count


def _lore_lines(text, pairs, budget, place='', reply='', rulers=None) -> list[str]:
    """One "(What X knows about this: ...)" line per speaker ((base id, profile) pairs) with lore facts, budget tokens
    each, as deep as their knowledge levels allow, and one "(X has only heard the name Y, nothing more.)" line per name
    they know nothing more of. place: where the talk is; reply: the NPCs' last reply (for follow-up lines)."""
    lines = []
    quests = {'quests': world().get('quests') or {}}
    for base, p in pairs:
        # each NPC has their own told-facts and talked-about names: one speaker's lore never leaves the next only the
        # leftovers
        who = f"{p.get('name')}:{p.get('base_id', '')}:"
        found = L.retrieve(text, p, budget, world=quests, sent=_NpcSent(_state['sent'], who),
                           npc_levels=speaker_levels(base, p), place=place, recent=_state['recent'].setdefault(who, []),
                           reply=reply, rulers=rulers)
        # what the NPC's own block already says needs no lore line (rule: never send what the prompt has)
        facts = [f for f in found['facts'] if L.without_confidence(f).split(' is ')[0] not in _state.get('knows', '')]
        if facts:
            lines.append(f"(What {p.get('name')} knows about this: {' '.join(facts)})")
        lines += [f"({line})" for line in found['unknown']]
        if facts or found['unknown']:
            _log.log(23, f"Knowledge: {len(facts)} lore line(s), {len(found['unknown'])} name(s) only for {p.get('name')}")
    return lines


def _recent_titles() -> dict:
    """{NPC: [article titles]} of this talk's lore so far (recent holds article ids)."""
    db = L.get_db()
    if db is None:
        return {}
    return {who: [db.articles[a]['title'] for a in ids if a in db.articles] for who, ids in _state['recent'].items()}


def mic_prompt(prompt, ctx) -> str | None:
    """Direct AI Connect's mic_prompt hook: Skyrim names (and what this talk's lore was about) for the recognizer, so
    a spoken name is spelled the way the lore lookup knows it. None (Mantella's hint as it is) when Knowledge is off."""
    if mode() == 'off':
        return None
    return MN.hint(prompt, _recent_titles(), (ctx or {}).get('names') or ())


_name_index = {'path': None, 'index': None}


def name_index():
    """The lore names (plus the well-known ones) the misheard-name fix-up compares with; built once per lore file."""
    db = L.get_db()
    if db is None:
        return None
    if _name_index['path'] != db.path:
        _name_index.update(path=db.path, index=NF.NameIndex(list(db.names) + list(MN.CORE_NAMES), MN.CORE_NAMES))
    return _name_index['index']


_profile_names = {'table': None, 'names': frozenset()}


def profile_names() -> frozenset[str]:
    """Every name word of the NPCs with a knowledge profile (the lore file does not hold them all: Elsif, Rongeir), lower
    case. Right as heard, but never what another word is changed into."""
    table = K.profiles()
    if _profile_names['table'] is not table:
        _profile_names.update(table=table, names=frozenset(NF.names_in(' '.join(str(p.get('name') or '') for p in table.values()))))
    return _profile_names['names']


def talk_names(ctx) -> set[str]:
    """Names this talk already holds, lower case: the speakers, the player, and every name in the prompt, the NPCs'
    replies and the game's event lines. The player's own words do not count: a misheard name said twice is still
    misheard."""
    names = NF.names_in(' '.join([*exe_speaker_names()[1], str(_conversation().get('player') or '')]))
    for message in (ctx or {}).get('messages') or []:
        text = _text_of(message)
        names |= NF.names_in(_split_events(text)[1] if message.get('role') == 'user' else text)
    return names


def heard_right(text: str, ctx=None) -> tuple[str, str]:
    """(the player's line with near-miss names fixed, the note for the model or ''). A spoken "Marketh" is looked up
    as Markarth, and the model is told what the player most likely said."""
    try:
        fixed, fixes = NF.fix(text, name_index(), talk_names(ctx) | profile_names())
    except Exception as e:  # noqa: BLE001 - a fix-up problem must never cost the lore
        _log.warning(f"Knowledge: name fix-up skipped ({e})")
        return text, ''
    if fixes:
        _log.log(23, "Knowledge: heard " + ', '.join(f'"{h}" as {n}' for h, n in fixes))
    return fixed, NF.note(fixes)


def extra_user_text(ctx) -> str:
    pairs = speaker_pairs()
    profiles = [profile for _, profile in pairs]
    _track_talk(ctx, profiles)
    text = _player_line(ctx)
    knowledge_mode = mode()
    if not text or knowledge_mode == 'off':
        return ''
    text, heard_note = heard_right(text, ctx)
    # world knowledge the player's line touches comes first; lore gets what is left of the same budget
    budget = lore_budget()
    lines, used = world_reply_lines(text, budget)
    lines = ([heard_note] if heard_note else []) + lines
    if not profiles or knowledge_mode != 'full':
        return '\n'.join(lines)
    lore = _lore_lines(text, pairs, max(0, budget - used) // len(profiles), talk_place(ctx), _last_reply(ctx),
                       current_rulers(_checked()))
    return '\n'.join(lines + lore)
