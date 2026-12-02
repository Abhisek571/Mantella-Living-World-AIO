"""Offers each NPC only the actions that fit them. An action JSON may carry "lw_gate":
    close     a friend or closer (vanilla rank 1+, a teammate, Arousal's standing, Relationships engaged or married)
    intimate  with the Intimacy setting on NPC decides: every adult (they decide in the talk); on Lovers only: a
              lover (vanilla rank 4, Relationships dating or closer, an Arousal open group). Always willing (the
              Living World hotkey or the Characters page) opens it, Intimacy: never shuts it
    follower  in the party (a teammate or hired)
    unrated   positions not rated yet (OStim Expansion)
    guard     a guard of this hold
    authority a guard, a Jarl or a steward (World's crime actions: who may settle a bounty or take a report)
    adult    anyone who is not a child, and never while a child is in the talk (e.g. OStim Expansion's couple dance)
    scene     in an OStim scene now (the NPC file's "scene", written by OStim Expansion): actions that only make sense
              during a scene (change position, rate positions). With no "scene" value it is closed: only an action
              file that declares this gate reads it, and the module that ships those files writes the value; at a
              first meeting the game writes it 9 to 11 seconds after the greeting, and an NPC just met is in no scene
    field=N   the NPC's file has that int field at N (e.g. "maras=1" by Relationships, "nff=1" by Followers)
    a+b       every one of the gates (e.g. "intimate+unrated")
No gate = always offered. In a group the actions are the union of what each speaker may use, and one line tells the
model who may use which. With a child among the speakers, or a speaker whose age the game has not confirmed yet (no npc
file, a broken one, no minor key), no close, intimate or adult action is offered to anyone. Actions
from other mods (stock Mantella's Inventory, Attack) get a gate from the Hub settings (action_gates). The filter fails closed: with no speaker list from the game (file missing or half-written) or
a gate it does not know, gated actions are left out and only ungated ones are offered."""
import json
import logging
import re
import os

def _int(value, default=-1) -> int:
    """A field as a number, whatever a hand edit or another writer left there ("1", a list)."""
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def adult(npc) -> bool:
    """Confirmed an adult by the game: their npc file says minor 0. A speaker with no file yet, a broken one or no
    minor key is not known to be an adult, so every adult-only path treats them like a child (fail closed): the game
    writes the file moments after a talk starts, and the next request has it."""
    return isinstance(npc, dict) and _int(npc.get('minor'), -1) == 0


GATE_OPEN = {
    'close': lambda npc: _int(npc.get('close'), 0) > 0,
    'intimate': lambda npc: _int(npc.get('intimate'), 0) > 0,
    'follower': lambda npc: _int(npc.get('follower'), 0) > 0,
    'unrated': lambda npc: _int(npc.get('rated'), 0) == 0,
    'guard': lambda npc: _int(npc.get('guard'), 0) > 0,
    'authority': lambda npc: _int(npc.get('authority'), 0) > 0,
    'adult': adult,
    'scene': lambda npc: _int(npc.get('scene'), 0) == 1,  # absent or junk: not in a scene (the likely and safe value)
}

ADULT_GATES = {'close', 'intimate', 'adult'}
# What a value the npc file does not have yet means (a first meeting: the game writes the rest of the file 9 to 11 s
# after the greeting). Every gate key, its meaning when missing and why:
#   minor          not known to be an adult: nothing close, intimate or adult (fail closed; the greeting waits up to 1 s)
#   close          not close (a stranger is the likely case; close actions are adult ones)
#   intimate       not intimate (intimate stays closed when unknown)
#   follower       not a follower (a follower's file is always on disk already)
#   guard          not a guard (MISSING_FIELD: "guard=0" opens JoinParty, as for almost everyone; "guard" stays shut)
#   authority      not a guard, Jarl or steward (the crime actions stay shut until the file is written)
#   rated          not rated ("unrated" only ever comes with intimate+scene, both closed when unknown)
#   scene          not in a scene (scene-only actions shut; only action files that declare the gate read it)
#   affection      no affection value: Affection not offered (written later; one cache rewrite at a first meeting)
#   awww           not being touched: Touch's StopTouch not offered (Touch writes 1 while an Awwww scene runs, 0 after)
#   maras, maras_on, maras_tracked   no M.A.R.A.S state: its actions not offered (Relationships writes them at once)
#   nff, surv_warm, mlwq_lines       not an NFF follower, no warming, no dialogue lines: not offered (written at once
#                                    or later by their module)
MISSING_FIELD = {'guard': 0}
GATE_KEY = {'close': 'close', 'intimate': 'intimate', 'follower': 'follower', 'unrated': 'rated', 'guard': 'guard',
            'authority': 'authority', 'adult': 'minor', 'scene': 'scene'}  # the npc file value each named gate reads


def gate_keys(gates: dict) -> set[str]:
    """The npc file values the given gates read ("maras=1" reads maras, "close+unrated" close and rated)."""
    keys = set()
    for gate in (gates or {}).values():
        for part in str(gate or '').split('+'):
            field = re.fullmatch(r'(\w+)=(-?\d+)', part)
            if field:
                keys.add(field.group(1))
            elif part in GATE_KEY:
                keys.add(GATE_KEY[part])
    return keys

_cache: dict = {'dir': None, 'stamp': None, 'gates': {}, 'names': {}}


def with_settings(gates: dict[str, str], extra) -> dict[str, str]:
    """The action files' gates with the settings' action_gates on top (settings win); a non-text entry is ignored."""
    merged = dict(gates)
    if isinstance(extra, dict):
        merged.update({k: v for k, v in extra.items() if isinstance(k, str) and isinstance(v, str) and k and v})
    return merged


def load_gates(actions_dir: str = 'data/actions') -> dict[str, str]:
    """Tool name -> gate, from the action JSON files; re-read when a file there changes."""
    try:
        files = sorted(f for f in os.listdir(actions_dir) if f.endswith('.json'))
        stamp = tuple((f, os.path.getmtime(os.path.join(actions_dir, f))) for f in files)
    except OSError:
        return {}
    if _cache['dir'] == actions_dir and _cache['stamp'] == stamp:
        return _cache['gates']
    gates, names = {}, {}
    for f in files:
        try:
            with open(os.path.join(actions_dir, f), encoding='utf-8') as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        for action in data if isinstance(data, list) else [data]:  # Mantella also loads files holding a list
            if isinstance(action, dict) and action.get('lw_gate') and action.get('name'):
                gates[action['name']] = action['lw_gate']
            if isinstance(action, dict) and action.get('name') and isinstance(action.get('identifier'), str):
                names[game_identifier(action['identifier'])] = action['name']
    _cache.update(dir=actions_dir, stamp=stamp, gates=gates, names=names)
    return gates


def game_identifier(identifier: str) -> str:
    """An action file's identifier as Mantella sends it to the game: with the "mantella_" prefix."""
    return identifier if identifier.startswith('mantella_') else 'mantella_' + identifier


def action_names(actions_dir: str = 'data/actions') -> dict[str, str]:
    """Action identifier as the game gets it -> tool name, from the same action files as load_gates."""
    load_gates(actions_dir)
    return _cache['names'] if _cache['dir'] == actions_dir else {}


def _name(tool: dict) -> str:
    return (tool.get('function') or tool).get('name', '')


_warned_gates: set = set()


def may_use(npc: dict, gate: str | None) -> bool:
    if not gate:
        return True
    if '+' in gate:
        return all(part and may_use(npc, part) for part in gate.split('+'))  # "close+" is a typo: closed
    field = re.fullmatch(r'(\w+)=(-?\d+)', gate)
    if field:  # "maras=1": the NPC's file field has that value (a missing one: MISSING_FIELD, else no value)
        return _int(npc.get(field.group(1)), MISSING_FIELD.get(field.group(1), -1)) == int(field.group(2))
    test = GATE_OPEN.get(gate)
    if test is None:  # a typo in an action file must not open the action to everyone
        if gate not in _warned_gates:
            _warned_gates.add(gate)
            logging.getLogger('Mantella').warning(f"Living World: unknown action gate '{gate}'; that action is not offered")
        return False
    return bool(test(npc))


def filter_actions(actions: list[dict], speakers: list[dict], gates: dict[str, str]) -> list[dict]:
    """The actions at least one speaker may use, sorted by name so the list stays the same reply to reply. With no
    speakers known only ungated actions are kept. A child among the speakers, or a speaker the game has not yet confirmed
    as an adult (adult()), takes every close, intimate or adult action out (all of them are adult ones)."""
    if any(not adult(s) for s in speakers or []):
        actions = [a for a in actions if not ADULT_GATES & set((gates.get(_name(a)) or '').split('+'))]
    if speakers:
        keep = [a for a in actions if any(may_use(s, gates.get(_name(a))) for s in speakers)]
    else:
        keep = [a for a in actions if not gates.get(_name(a))]
    return sorted(keep, key=_name)


def _find_speaker(name, speakers: list[dict]) -> dict | None:
    """The speaker called name, ignoring case; Mantella numbers a second NPC of the same name ("Whiterun Guard 1")."""
    wanted = str(name or '').strip().lower()
    for candidate in (wanted, re.sub(r'\s+\d+$', '', wanted)):
        found = next((s for s in speakers or [] if str(s.get('name') or '').strip().lower() == candidate), None)
        if found is not None:
            return found
    return None


def refused_for_speaker(actions: list[dict], speakers: list[dict], gates: dict[str, str], names: dict[str, str],
                        default_speaker: str | None = None) -> list[dict]:
    """Group talks: the gated actions about to go to the game that the NPC doing them may not use. That NPC is the
    action's "speaker", else default_speaker. Refused: an NPC who is not among the speakers (fail closed), one whose
    gate is closed, or a close, intimate or adult action while a child or an unconfirmed age is in the talk (as
    filter_actions). An action naming nobody is never refused: the game picks who does it, as before."""
    anyone_not_adult = any(not adult(s) for s in speakers or [])
    refused = []
    for action in actions:
        gate = gates.get(names.get(str(action.get('identifier') or ''), ''))
        who = action.get('speaker') or default_speaker
        if not gate or not who:
            continue
        npc = _find_speaker(who, speakers)
        adult_only = bool(ADULT_GATES & set(gate.split('+')))
        if npc is None or not may_use(npc, gate) or (adult_only and anyone_not_adult):
            refused.append(action)
    return refused


# Followers' leave order with own_leave off (the Annoyances group "Losing favour", off by default): a follower leaves
# only when the player's newest words send them away. Phrases, not single words, so "let's leave this cave" is no ask;
# a clear dismissal in other words still counts (err towards allowing).
ORDER_ACTION = 'mantella_mlw_order'
OWN_CHOICE = ' (also by own choice)'  # in the order's description; left out while own_leave is off
LEAVE_ASKS = ('leave the party', 'leave my party', 'leave our party', 'leave us', 'you can leave', 'you may leave',
              'you should leave', 'go home', 'head home', 'go back home', 'return home', 'part ways', 'parting ways',
              'go our separate ways', 'go your own way', 'dismiss', 'you are free to go', "you're free to go", 'you can go',
              'you may go', 'stop following', 'no longer need you', "don't need you", 'do not need you', 'be on your way',
              'leave the group', 'quit the party', 'go back to', 'wait at home', 'disband', 'go away', 'get lost',
              'begone', "you're fired", 'you are fired', 'dismissed', 'wait here and stay', 'stay here for good', 'stay here from now on')
_LEAVE_ASK = re.compile('|'.join(r'\b' + re.escape(phrase) for phrase in LEAVE_ASKS), re.I)
# A bare "leave" ("Lydia, leave.", "I want you to leave") asks too, but not leaving a place ("leave this cave", "leave
# the city", "leave here") or leaving together or alone ("let's leave", "we leave", "I'll leave").
_BARE_LEAVE = re.compile(r"\bleave\b(?!\s+(?:this|the|here|these|those)\b)", re.I)
_OWN_LEAVE = re.compile(r"\b(?:let'?s|let us|we|we'll|we will|should we|shall we|i|i'll|i will|i'm|time to)\s+(?:\w+\s+)?leave\b",
                        re.I)


def player_asks_leave(player_line: str) -> bool:
    """The player's words send a follower away: a phrase of LEAVE_ASKS, or a bare "leave" that is no leaving together."""
    line = player_line or ''
    if _LEAVE_ASK.search(line):
        return True
    return bool(_BARE_LEAVE.search(line)) and not _OWN_LEAVE.search(line)


def unasked_leave(action: dict, player_line: str) -> bool:
    """A Followers leave order the player's newest words did not ask for."""
    if not isinstance(action, dict) or str(action.get('identifier') or '') != ORDER_ACTION:
        return False
    arguments = action.get('arguments') if isinstance(action.get('arguments'), dict) else {}
    return str(arguments.get('order') or '').strip().lower() == 'leave' and not player_asks_leave(player_line)


# Mantella's own follow pair only starts or ends a temporary walk behind the player. For a party member (the Followers
# module) it would leave them in the party after "you can go home", so only the party's own actions are used there.
JOIN_ACTION = 'mantella_mlw_join'
BASIC_FOLLOW = 'mantella_npc_follow'
BASIC_FOLLOW_NAMES = {'Follow', 'Unfollow'}
ORDER_NAME = 'FollowerOrder'


def without_basic_follow(tools: list[dict], speakers: list[dict], gates: dict[str, str]) -> list[dict]:
    """The tools without Mantella's Follow and Unfollow when every speaker takes party orders instead."""
    if not speakers or ORDER_NAME not in {_name(t) for t in tools}:
        return tools
    if not all(may_use(s, gates.get(ORDER_NAME)) for s in speakers):
        return tools
    return [t for t in tools if _name(t) not in BASIC_FOLLOW_NAMES]


def _does(action: dict) -> set[str]:
    """Who an action names as doing it, in lower case; empty when it names nobody."""
    source = (action.get('arguments') or {}).get('source') if isinstance(action.get('arguments'), dict) else None
    names = source if isinstance(source, list) else [source or action.get('speaker')]
    return {str(n).strip().lower() for n in names if n}


def without_double_follow(actions: list[dict]) -> list[dict]:
    """The actions without a basic follow for someone who joins the party in the same reply."""
    joining = [_does(a) for a in actions if isinstance(a, dict) and a.get('identifier') == JOIN_ACTION]
    if not joining:
        return actions
    return [a for a in actions if not (isinstance(a, dict) and a.get('identifier') == BASIC_FOLLOW
                                       and any(not _does(a) or not who or _does(a) <= who for who in joining))]


def without_own_choice(tools: list[dict]) -> list[dict]:
    """The tools with "(also by own choice)" taken out of Followers' order description (copies; the rest unchanged)."""
    out = []
    for tool in tools:
        order = (((tool.get('function') or {}).get('parameters') or {}).get('properties') or {}).get('order')
        if _name(tool) != 'FollowerOrder' or not isinstance(order, dict) or OWN_CHOICE not in str(order.get('description')):
            out.append(tool)
            continue
        tool = json.loads(json.dumps(tool))
        tool['function']['parameters']['properties']['order']['description'] = order['description'].replace(OWN_CHOICE, '')
        out.append(tool)
    return out


def speaker_note(actions: list[dict], speakers: list[dict], gates: dict[str, str]) -> str:
    """One line for group talks: which gated actions only some speakers may use."""
    if len(speakers) < 2:
        return ''
    allowed: dict[str, list[str]] = {}
    for action in actions:
        name = _name(action)
        users = [s.get('name', '?') for s in speakers if may_use(s, gates.get(name))]
        if len(users) < len(speakers):
            allowed.setdefault(', '.join(users), []).append(name)
    if not allowed:
        return ''
    return '(' + ' '.join(f"Only {who} may use: {', '.join(sorted(names))}." for who, names in sorted(allowed.items())) + ')'


def shorten(actions: list[dict], gates: dict[str, str] | None = None) -> list[dict]:
    """Copies with each action's description cut to its first sentence (the model only needs to know what the action
    does; the rest repeats when-to-use advice). Gated actions keep their whole description: theirs holds the consent
    and safety conditions. Parameters are kept as they are."""
    out = []
    for action in actions:
        function = action.get('function')
        text = (function or {}).get('description')
        if not isinstance(text, str) or (gates or {}).get(_name(action)):
            out.append(action)
            continue
        first = re.split(r'(?<=[.!?])\s+', text.strip(), maxsplit=1)[0]
        out.append(dict(action, function=dict(function, description=first)))
    return out
