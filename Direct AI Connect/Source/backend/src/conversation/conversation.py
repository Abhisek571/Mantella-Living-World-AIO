# Modified for Mantella Dual Input v1.1 on 2026-10-12, and for Mantella - Direct AI Connect on 2026-10-28
# ("goodbye <name>" in a one-on-one talk ends it).
# Source baseline: Mantella v0.14 (c5449f3c8b081c722212c496c298c16277394ae1).
# Distributed under AGPL-3.0-or-later; see SOURCE-AND-LICENSES.txt.
from datetime import datetime, timezone
from enum import Enum
from threading import Thread, Lock
from types import SimpleNamespace
import json
import os
import re
import tempfile
import time
import traceback
from typing import Any
from src.games.equipment import Equipment
from src.llm.ai_client import AIClient
from src.llm.sentence_content import SentenceTypeEnum, SentenceContent
from opentelemetry import context as OpenTelemetryContext
from src.telemetry.telemetry import set_parent_context
from src.characters_manager import Characters
from src.conversation.conversation_log import conversation_log
from src.conversation.action import Action
from src.llm.sentence_queue import SentenceQueue
from src.llm.sentence import Sentence
from src.remember.remembering import Remembering
from src.output_manager import ChatManager
from src.llm.messages import AssistantMessage, SystemMessage, ToolMessage, UserMessage
from src.conversation.context import Context
from src.llm.message_thread import message_thread
from src.conversation.conversation_type import conversation_type, multi_npc, pc_to_npc, radiant
from src.character_manager import Character
from src.http.communication_constants import communication_constants as comm_consts
from src.stt.stt import Transcriber
from src.dual_input import capture_dual_input_once, dual_input_silence_timeout
import src.utils as utils
from src.actions.function_manager import FunctionManager, SPEAKER_ARGUMENT
from src.conversation.earshot import hearing, parse_whisper, told_words, whisper_reminder, marker as earshot_marker
from src.conversation.annoyances import setting_on

logger = utils.get_logger()


def trim_limits(limit, token_limit, system_tokens=0, minimum=4000) -> tuple[float, float] | None:
    """An extension's conversation limit in tokens -> (share of the model's context that starts a save-and-trim,
    share of recent lines kept: a quarter of the limit). The limit is for the talk: the system prompt (system_tokens)
    is added to the trigger, so a long prompt alone never trims every reply. At least `minimum` tokens.
    None = Mantella's own 90%, also for a limit past that."""
    try:
        limit, token_limit, system_tokens = int(limit or 0), int(token_limit or 0), max(0, int(system_tokens or 0))
    except (TypeError, ValueError):
        return None
    if limit <= 0 or token_limit <= 0:
        return None
    limit = max(limit, minimum)
    if limit + system_tokens >= token_limit * 0.9:
        return None
    return round((limit + system_tokens) / token_limit, 6), round(limit / 4 / token_limit, 6)


def _end_sentence_queue(sentences, speaker) -> None:
    """Ends a reply the way ChatManager.generate_response does when it finishes: no more sentences are coming, and one
    empty sentence goes in for a reader that is already waiting in get_next_sentence."""
    sentences.is_more_to_come = False
    sentences.put(Sentence(SentenceContent(speaker, "", SentenceTypeEnum.SPEECH, True), "", 0))


def _generate_into_queue(generate, sentences, speaker) -> None:
    """Runs one reply generation. Whatever it does (returns early without ending the reply, or raises), the queue is
    never left waiting: get_next_sentence blocks while is_more_to_come is set, which froze every request."""
    try:
        generate()
    except Exception:
        logger.error(f"The NPC reply stopped with an error:\n{traceback.format_exc()}")
    finally:
        if sentences.is_more_to_come:
            _end_sentence_queue(sentences, speaker)


def _speaker_base_id(npc) -> str:
    """The NPC's base record id the way the Living World Hub names npc/<id>.json: the last 6 hex digits of the full
    FormID, upper case, no "0x" (a light plugin's id keeps its FExxx digits after the FE). game_manager stores that
    as hub_base_id; Mantella's own base_id masks a light plugin's id down to its low 3 digits, so it is only the
    fallback."""
    value = str(getattr(npc, 'hub_base_id', '') or getattr(npc, 'base_id', '') or '').strip().upper()
    if value.startswith('0X'):
        value = value[2:]
    if not value or any(c not in '0123456789ABCDEF' for c in value):
        return ''
    return value.rjust(6, '0')[-6:]


def speaks_of_self_by_name(npc) -> bool:
    """An NPC who may say "J'zargo is tired" of himself: a Khajiit, or one whose bio mentions the third person."""
    return 'khajiit' in str(getattr(npc, 'race', '')).lower() or \
        re.search(r'\bthird[- ]person\b', str(getattr(npc, 'bio', '')), re.IGNORECASE) is not None


def _system_tokens(client, messages) -> int:
    """Tokens of the thread's system message (its first message), 0 if it can't be counted."""
    try:
        # a list goes through the tokenizer; a single Message would be counted in characters
        return client.get_count_tokens([messages[0]]) if len(messages) else 0
    except Exception:
        return 0


def _conversation_limit() -> int:
    try:
        import src.extensions as src_extensions
        return src_extensions.registry().filter('conversation_limit', 0)
    except Exception:
        return 0


def goodbye_kind(dismisses_npc: bool, says_goodbye: bool, multiple_npcs: bool) -> str:
    """What the player's line does: 'eject' one NPC from a group, 'end' the talk, or 'continue'.
    "Goodbye <name>" with only that NPC left ends the talk; removing the last NPC left the game waiting forever."""
    if dismisses_npc and multiple_npcs:
        return 'eject'
    if dismisses_npc or says_goodbye:
        return 'end'
    return 'continue'


def named_addressee(text: str, npcs: list):
    """The one NPC of npcs that the player's line names, by full name or by one word of their name ("Bjorlam",
    "Bjorlam the Driver"), ignoring case and punctuation; None when it names nobody or more than one of them."""
    words = utils.clean_text(text or '').split()
    padded_text = f" {' '.join(words)} "
    def is_named(npc) -> bool:
        name_words = [w for w in utils.clean_text(npc.name).split() if len(w) > 2 and w != 'the']
        return f" {utils.clean_text(npc.name)} " in padded_text or any(w in words for w in name_words)
    named = [npc for npc in npcs if is_named(npc)]
    return named[0] if len(named) == 1 else None


# the player asks the NPC to look: "look at this", "see these", "check out my armor", "what do you think of this"
LOOK_REQUEST = re.compile(r"\b(?:look|see|watch|check)\b(?:\W+(?:out|over|closely|carefully))?\W+(?:at|this|that|these|those|here|my)\b"
                          r"|\bwhat do you (?:think|make) of (?:this|that|these|those|my)\b", re.IGNORECASE)


def image_reason(location: str, image_location: str | None, player_text: str) -> str:
    """Vision on request (the Look action enabled): why the next reply should still get an image, or ''. An image
    goes with the first reply in a place (the talk's start, or after the place changed) and when the player asks
    the NPC to look."""
    if location != image_location:
        return 'new place'
    if player_text and LOOK_REQUEST.search(player_text):
        return 'asked to look'
    return ''


def reply_client(output_manager, npcs, default):
    """The client ChatManager answers the next reply with, picked as its process_response does: a group gets its main
    client, one NPC their own when "Allow per-character LLM overrides" gives them one. The talk's own client (default)
    can be another one, from the random LLM pool."""
    main = getattr(output_manager, '_ChatManager__client', default)
    npc = npcs.last_added_character
    if npc is None or npcs.contains_multiple_npcs():
        return main
    return output_manager._get_per_character_client(npc)


def drop_image_requests(output_manager, talk_client) -> None:
    """Takes back an image asked for and not sent (the reply never came), so it does not go with another talk's reply."""
    clients = [talk_client, getattr(output_manager, '_ChatManager__client', None),
               *(getattr(output_manager, '_ChatManager__per_character_clients', None) or {}).values()]
    for client in clients:
        if getattr(client, '_enable_vision_next_call', False):
            client._enable_vision_next_call = False


BUSY_SENTENCE_CAP = 2  # in a fight each NPC says at most this many sentences per reply
COMBAT_SETTING = 'combat_short_replies'  # the "Fights: Short Replies" setting (or its annoyances.json override)


def is_busy(npc) -> bool:
    """An NPC in combat (the game's fresh lw_in_combat fact, else the combat state it sent with the actor)."""
    facts = _hearing_facts(npc) or {}
    return bool(facts.get('lw_in_combat', getattr(npc, 'is_in_combat', False)))


def beyond_busy_cap(sentence, spoken_counts: dict, cap_on: bool = True) -> bool:
    """Counts a spoken NPC sentence of the current reply in spoken_counts ({name: count}); True when the cap is on
    (cap_on), its NPC is in a fight and already said BUSY_SENTENCE_CAP sentences. A sentence that carries actions,
    the player's own, a system one or an empty one (the end of a reply) is never cut."""
    speaker = getattr(sentence, 'speaker', None)
    if (not speaker or speaker.is_player_character or sentence.is_system_generated_sentence
            or not sentence.text.strip() or sentence.actions):
        return False
    spoken_counts[speaker.name] = spoken_counts.get(speaker.name, 0) + 1
    return cap_on and is_busy(speaker) and spoken_counts[speaker.name] > BUSY_SENTENCE_CAP


EARSHOT_SETTING = 'group_earshot'


def earshot_enabled(config) -> bool:
    """The "Group Talks: Earshot and Whispers" setting (or its annoyances.json override); on when it cannot be read."""
    return setting_on(config, EARSHOT_SETTING)


def _hearing_facts(npc) -> dict | None:
    facts = getattr(npc, 'custom_character_values', None)
    return facts if isinstance(facts, dict) else None


def hear_player(text: str, npcs: list, multiple_npcs: bool, earshot_on: bool) -> dict:
    """The player's line in a talk: {'words': what was said, 'told': what the model is given of it, 'addressee': the NPC named or
    whispered to (or None), 'marker': the earshot event for the stored message ('' for none), 'hearing': the
    earshot.hearing result (None outside group talks or with the setting off)}."""
    named = named_addressee(text, npcs)
    heard = {'words': text, 'told': text, 'addressee': named.name if named else None, 'marker': '', 'hearing': None}
    if not multiple_npcs or not earshot_on:
        return heard
    whisper = parse_whisper(text, [npc.name for npc in npcs])
    if whisper:
        heard['addressee'], heard['words'] = whisper
    heard['hearing'] = hearing({npc.name: _hearing_facts(npc) for npc in npcs}, heard['addressee'], whisper is not None)
    heard['told'] = told_words(heard['words'], heard['hearing'])
    heard['marker'] = earshot_marker(heard['hearing'])
    return heard


def _publish_hearing(result: dict | None) -> None:
    """Puts who heard the player's last line on the extensions registry (registry.hearing); never stops the talk."""
    try:
        import src.extensions as src_extensions
        src_extensions.registry().hearing = result
    except Exception as e:
        logger.debug(f"Could not note who heard the player: {e}")


def fill_action_speakers(actions: list[dict], addressee: str | None, reply_first_speaker: str | None) -> None:
    """Group talks: an action that does not name its NPC (its "speaker") gets the NPC the player spoke to, else
    the first NPC who spoke in this reply; with neither it stays unnamed and the game picks, as before."""
    fallback = addressee or reply_first_speaker
    if not fallback:
        return
    for action in actions:
        if isinstance(action, dict) and not action.get(SPEAKER_ARGUMENT):
            action[SPEAKER_ARGUMENT] = fallback


def checked_actions(actions: list[dict], default_speaker: str | None) -> list[dict]:
    """Every talk: the actions after the check_actions extensions, which can drop one (in a group, one the NPC doing it
    may not use; in any talk, one the player turned off).
    default_speaker: who does an action that names nobody (a spoken line's speaker), or None. Any failure keeps them."""
    try:
        import src.extensions as src_extensions
        extensions = src_extensions.registry()
        if not actions or not extensions.has('check_actions'):
            return actions
        checked = extensions.filter('check_actions', list(actions), {'default_speaker': default_speaker})
        return checked if isinstance(checked, list) else actions
    except Exception as e:
        logger.warning(f"Could not run the check_actions extensions ({e}); actions kept as they are")
        return actions


# Talk recovery: a running talk lives only in memory until it is saved, so a server that dies with the game loses it.
# unfinished_talk.json, next to the conversation logs, holds the talk so far (rewritten after each message, removed
# once the talk is saved); the first talk start after the next launch saves a leftover one (save_recovered_talk).
JOURNAL_FILE = 'unfinished_talk.json'
JOURNAL_ARCHIVE_FILE = 'unfinished_talk.archive.json'
RECOVERING_FILE = 'unfinished_talk.recovering.json'  # talks taken at a launch or whose save failed, until they are saved
ARCHIVE_LIMIT = 20  # talks kept in unfinished_talk.archive.json
RECOVERY_TRIES = 3  # failed saves of a cut-off talk before it is archived instead of tried again
CUT_OFF_EVENT = 'The conversation was cut off.'  # the last line of a recovered talk, so its summary reads naturally
PLAYER_REF_ID = '000014'  # the player's ids in Skyrim (a recovered talk keeps only the player's name)
PLAYER_BASE_ID = '000007'
_journal_lock = Lock()
_recovering_lock = Lock()  # held while unfinished_talk.recovering.json is read and written back


def journal_path(conversation_folder: str, name: str = JOURNAL_FILE) -> str:
    return os.path.join(conversation_folder, name)


def _is_journal_message(message) -> bool:
    """A player line or reply the journal keeps: not the system prompt, a system-made line or one without text."""
    return isinstance(message, (UserMessage, AssistantMessage)) and not message.is_system_generated_message \
        and bool(message.get_formatted_content())


def journal_messages(thread, player_name: str | None, npc_names: list[str]) -> list[dict]:
    """The talk's player lines and replies as [{role, speaker, text}], as the summary reads them (system prompt and
    system-made lines left out). A reply in a group talk names its speakers in its text; speaker is then empty.
    A player line also has its parts, for rebuild_talk: said (the words alone), events (its in-game events, with who
    heard it) and group (said in a group talk)."""
    reply_speaker = npc_names[0] if len(npc_names) == 1 else ''
    lines = []
    for index in range(len(thread)):
        message = thread[index]
        if not _is_journal_message(message):
            continue
        text = message.get_formatted_content()
        is_player = isinstance(message, UserMessage)
        line = {'role': 'user' if is_player else 'assistant', 'speaker': (player_name or '') if is_player else reply_speaker,
                'text': text}
        events = getattr(message, '_UserMessage__ingame_events', None)  # Mantella only gives them out as one text
        if is_player and isinstance(events, list):
            line.update(said=message.text, events=list(events), group=message.is_multi_npc_message)
        lines.append(line)
    return lines


def _journal_player_line(line: dict, config, player_name: str) -> UserMessage:
    """A kept player line as a message; a line from an earlier version has only its text, with the events in it."""
    events = line.get('events')
    if not isinstance(events, list):
        return UserMessage(config, str(line.get('text') or ''), player_name)
    message = UserMessage(config, str(line.get('said') or ''), player_name)
    message.is_multi_npc_message = bool(line.get('group'))
    message.add_event([str(event) for event in events])
    return message


def joined_lines(participation_log: list[tuple[str, str, int]], thread) -> dict[str, int]:
    """{NPC name: how many of the journal's lines were said before they (last) joined}."""
    joined = {name: index for event, name, index in participation_log if event == 'join'}
    kept = [_is_journal_message(thread[index]) for index in range(len(thread))] if any(joined.values()) else []
    return {name: sum(kept[:index]) for name, index in joined.items()}


def talk_messages_from(thread, index: int) -> int:
    """How many messages from index on stay when the thread is trimmed or changes its type (Mantella keeps the last of
    these, after a new system prompt)."""
    return sum(isinstance(thread[i], ToolMessage)
               or (isinstance(thread[i], (UserMessage, AssistantMessage)) and not thread[i].is_system_generated_message)
               for i in range(index, len(thread)))


def talk_journal(world_id: str, player_name: str | None, npcs: list, thread, started: str, game_days: float | None = None,
                 is_radiant: bool = False, participation_log: list[tuple[str, str, int]] = ()) -> dict:
    """The unfinished_talk.json content for a running talk. An NPC who joined late has 'joined', the first of 'messages'
    they heard; who leaves is saved at once, with the talk up to then, so there is no line they left at."""
    joined = {name: {'joined': line} for name, line in joined_lines(participation_log, thread).items() if line}
    return {'world_id': world_id, 'player': player_name or '',
            'npcs': [{'name': npc.name, 'ref_id': npc.ref_id, 'base_id': _speaker_base_id(npc), **joined.get(npc.name, {})}
                     for npc in npcs],
            'messages': journal_messages(thread, player_name, [npc.name for npc in npcs]),
            'started': started, 'game_days': game_days, 'radiant': is_radiant}


def _write_json_file(conversation_folder: str, name: str, data) -> None:
    """Replaces a file in the conversation folder in one step (temporary file, then rename), so a crash never leaves
    half a file."""
    with _journal_lock:
        handle, temporary = tempfile.mkstemp(prefix='.unfinished_talk-', suffix='.tmp', dir=conversation_folder)
        try:
            with os.fdopen(handle, 'w', encoding='utf-8') as stream:
                json.dump(data, stream, ensure_ascii=False)
            os.replace(temporary, journal_path(conversation_folder, name))
        finally:
            if os.path.exists(temporary):
                os.remove(temporary)


def _remove_file(conversation_folder: str, name: str) -> None:
    """Removes a journal file; a failure is logged (the next launch may then save its talk twice)."""
    with _journal_lock:
        try:
            os.remove(journal_path(conversation_folder, name))
        except FileNotFoundError:
            return
        except OSError as e:
            logger.warning(f"Could not remove {name} ({e}); the next launch may save its talk twice")


def write_journal(conversation_folder: str, journal: dict) -> None:
    """Rewrites unfinished_talk.json. Makes the talk's world folder if needed: a missing one later means the world's
    memories were deleted."""
    if not conversation_folder:
        return
    os.makedirs(os.path.join(conversation_folder, journal['world_id']), exist_ok=True)
    _write_json_file(conversation_folder, JOURNAL_FILE, journal)


def remove_journal(conversation_folder: str) -> None:
    """Removes unfinished_talk.json once its talk is saved."""
    if not conversation_folder:
        return
    _remove_file(conversation_folder, JOURNAL_FILE)


def _read_archive(conversation_folder: str) -> list:
    """The archived talks so far (oldest first); an older archive that is not a list is kept as one entry."""
    path = journal_path(conversation_folder, JOURNAL_ARCHIVE_FILE)
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', errors='replace') as stream:
        text = stream.read()
    try:
        entries = json.loads(text)
    except ValueError:
        return [{'reason': 'an earlier archive that could not be read', 'text': text}]
    return entries if isinstance(entries, list) else [{'reason': 'an earlier archive', 'talk': entries}]


def _append_archive(conversation_folder: str, entry: dict, reason: str) -> bool:
    """Adds one talk that is not saved to unfinished_talk.archive.json (newest last, the last ARCHIVE_LIMIT kept) and
    says why. Returns False (logged) when the archive cannot be written."""
    archive = journal_path(conversation_folder, JOURNAL_ARCHIVE_FILE)
    entry = {'archived': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'reason': reason, **entry}
    try:
        entries = (_read_archive(conversation_folder) + [entry])[-ARCHIVE_LIMIT:]
        _write_json_file(conversation_folder, JOURNAL_ARCHIVE_FILE, entries)
    except OSError as e:
        logger.error(f"A talk left from the last game was not saved ({reason}) nor kept in {archive} ({e})")
        return False
    logger.warning(f"A talk left from the last game was not saved: {reason}. Kept in {archive}")
    return True


def _archive_journal(conversation_folder: str, name: str, reason: str) -> None:
    """Moves a journal file that cannot be read into the archive (its text as it is)."""
    try:
        with open(journal_path(conversation_folder, name), encoding='utf-8', errors='replace') as stream:
            text = stream.read()
    except OSError as e:
        logger.error(f"A talk left from the last game ({name}) was not saved ({reason}) and could not be read for the archive ({e})")
        return
    if _append_archive(conversation_folder, {'file': name, 'text': text}, f'{name}: {reason}'):
        _remove_file(conversation_folder, name)


def _archive_journal_data(conversation_folder: str, journal, reason: str) -> None:
    """Adds a talk that is not saved to the archive."""
    _append_archive(conversation_folder, {'talk': journal}, reason)


def _journal_problem(journal, conversation_folder: str) -> str:
    """Why a leftover journal cannot be saved, or '' when it can."""
    if not isinstance(journal, dict) or not isinstance(journal.get('messages'), list) or not journal.get('npcs') \
            or not isinstance(journal.get('npcs'), list):
        return 'it is not a talk with NPCs'
    if not all(isinstance(npc, dict) and npc.get('name') for npc in journal['npcs']):
        return 'an NPC in it has no name'
    world_id = journal.get('world_id')
    if not isinstance(world_id, str) or not world_id.isalnum():
        return f'its world id {world_id!r} is not a world folder name'
    if not os.path.isdir(os.path.join(conversation_folder, world_id)):
        return f'its world folder {world_id} is gone'
    return ''


def _load_journal_file(conversation_folder: str, name: str) -> list[dict]:
    """The talks a journal file holds (one talk, or a list in unfinished_talk.recovering.json); [] when there is none.
    A file that cannot be read is moved to the archive; a talk that cannot be saved is written there."""
    path = journal_path(conversation_folder, name)
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding='utf-8') as stream:
            data = json.load(stream)
    except (OSError, ValueError) as e:
        _archive_journal(conversation_folder, name, f'it cannot be read ({e})')
        return []
    talks = []
    for talk in data if isinstance(data, list) else [data]:
        problem = _journal_problem(talk, conversation_folder)
        if problem:
            _archive_journal_data(conversation_folder, talk, problem)
            continue
        talks.append(talk)
    return talks


def _talk_key(journal: dict) -> tuple:
    npcs = journal.get('npcs') if isinstance(journal.get('npcs'), list) else []
    return journal.get('world_id'), journal.get('started'), tuple(str(npc.get('name') if isinstance(npc, dict) else npc) for npc in npcs)


def _set_recovering(conversation_folder: str, talks: list[dict]) -> None:
    """unfinished_talk.recovering.json holds the talks still to save (removed when none are left)."""
    if talks:
        _write_json_file(conversation_folder, RECOVERING_FILE, talks)
        return
    _remove_file(conversation_folder, RECOVERING_FILE)


def take_unfinished_talk(conversation_folder: str) -> list[dict]:
    """The talks left unsaved by the last game: those whose save did not finish (unfinished_talk.recovering.json) and
    the talk that was running (unfinished_talk.json). They move to unfinished_talk.recovering.json before the new talk
    writes its own unfinished_talk.json, and stay there until saved. A file that cannot be read, or a talk that cannot
    be saved, goes to the archive (logged)."""
    if not conversation_folder:
        return []
    talks = {}
    for talk in _load_journal_file(conversation_folder, RECOVERING_FILE) + _load_journal_file(conversation_folder, JOURNAL_FILE):
        talks.setdefault(_talk_key(talk), talk)  # a crash between the two steps below leaves one talk in both files
    _set_recovering(conversation_folder, list(talks.values()))
    _remove_file(conversation_folder, JOURNAL_FILE)
    return list(talks.values())


def keep_unsaved_talk(conversation_folder: str, talk: dict) -> bool:
    """Adds a talk whose memory was not saved to unfinished_talk.recovering.json, so the next launch tries again.
    Returns False (logged) when it cannot be written."""
    names = ', '.join(npc['name'] for npc in talk['npcs'])
    if not conversation_folder:
        logger.error(f"The talk with {names} was not saved: the summary request failed or a memory file was locked")
        return False
    try:
        with _recovering_lock:
            _set_recovering(conversation_folder, _load_journal_file(conversation_folder, RECOVERING_FILE) + [talk])
    except OSError as e:
        logger.error(f"The talk with {names} was not saved: the summary request failed or a memory file was locked, and it could not be kept in {RECOVERING_FILE} ({e})")
        return False
    logger.error(f"The talk with {names} was not saved yet: the summary request failed or a memory file was locked. Tried again at the next launch "
                 f"({journal_path(conversation_folder, RECOVERING_FILE)})")
    return True


def _journal_character(name: str, ref_id: str, base_id: str, is_player: bool):
    """A Character with what a recovered talk kept: name and ids (the summary needs no voice, bio or equipment)."""
    character = Character(base_id, ref_id, name, 0, '', is_player, '', False, False, 0, False, '', '', '', '', '', Equipment({}), {})
    character.hub_base_id = base_id
    return character


def _joined_at(entry: dict, line_count: int) -> int:
    """The line a kept NPC joined at; 0 when the file does not say (there from the start, or an earlier version)."""
    joined = entry.get('joined')
    if not isinstance(joined, int) or isinstance(joined, bool):
        return 0
    return min(max(joined, 0), line_count)


def rebuild_talk(journal: dict, config) -> tuple[Any, Any]:
    """The message thread and characters of a recovered talk, ending on a line that says it was cut off.
    Each NPC heard it from the line they joined at (the thread has the journal's lines only, in their order)."""
    player_name = str(journal.get('player') or '')
    npcs = Characters()
    if player_name:
        npcs.add_or_update_character(_journal_character(player_name, PLAYER_REF_ID, PLAYER_BASE_ID, True), 0)
    by_name = {}
    for entry in journal['npcs']:
        npc = _journal_character(str(entry['name']), str(entry.get('ref_id') or ''), str(entry.get('base_id') or ''), False)
        by_name[npc.name] = npc
        npcs.add_or_update_character(npc, _joined_at(entry, len(journal['messages'])))
    first_npc = next(iter(by_name.values()))
    thread = message_thread(config, None)
    for line in journal['messages']:
        if line.get('role') == 'user':
            thread.add_message(_journal_player_line(line, config, player_name))
            continue
        text = str(line.get('text') or '')
        reply = AssistantMessage(config)
        speaker = by_name.get(line.get('speaker'), first_npc)
        reply.add_sentence(SimpleNamespace(content=SentenceContent(speaker, text, SentenceTypeEnum.SPEECH)))
        thread.add_message(reply)
    cut_off = UserMessage(config, '', player_name)
    cut_off.add_event([CUT_OFF_EVENT])
    thread.add_message(cut_off)
    return thread, npcs


def store_talk(rememberer, thread, npcs_to_summarize: list, npcs, world_id: str, is_reload: bool, pending_shares,
               end_timestamp: float | None, is_radiant: bool, departed: bool, stock_summary: bool) -> list[str]:
    """The save path of a talk: each NPC's conversation log, then the memory (the summarize extensions, then the stock
    summary unless stock_summary is off). Returns the names of the NPCs whose memory was not saved (a failed request, a locked file)."""
    for npc in npcs_to_summarize:
        conversation_log.save_conversation_log(npc, thread.transform_to_openai_messages(thread.get_talk_only()), world_id)
    return rememberer.save_conversation_state(thread, npcs_to_summarize, npcs, world_id, is_reload, pending_shares, end_timestamp, is_radiant,
                                              departed=departed, stock_summary=stock_summary) or []


def save_recovered_talk(journal: dict, rememberer, config) -> bool:
    """Saves one talk left from the last game through the normal save path. It is saved as the NPCs' last save of a
    talk that goes on (departed), so the memory extensions save it as finished for them without resetting the new
    talk's state. Returns False (logged) when the save fails; the journal then holds only the NPCs still to save."""
    names = ', '.join(str(entry.get('name')) for entry in journal['npcs'])
    try:
        thread, npcs = rebuild_talk(journal, config)
        failed = store_talk(rememberer, thread, npcs.get_non_player_characters(), npcs, journal['world_id'], is_reload=True,
                            pending_shares=None, end_timestamp=journal.get('game_days'),
                            is_radiant=bool(journal.get('radiant')), departed=True,
                            stock_summary=config.conversation_summary_enabled)
    except Exception as e:
        logger.error(f"The talk with {names} that was cut off when the game closed could not be saved ({type(e).__name__}: {e})")
        return False
    if failed:
        logger.error(f"The talk with {', '.join(failed)} left from the last game could not be saved: the summary request failed or a memory file was locked")
        journal['npcs'] = [entry for entry in journal['npcs'] if str(entry['name']) in failed] or journal['npcs']
        return False
    logger.log(23, f"Saved the talk with {names} that was cut off when the game closed")
    return True


def _kept_for_retry(conversation_folder: str, talk: dict) -> bool:
    """A talk whose save failed counts one more try; after RECOVERY_TRIES it goes to the archive instead of being
    tried at every launch. True when it stays to be tried again."""
    tries = talk.get('tries') if isinstance(talk.get('tries'), int) and not isinstance(talk.get('tries'), bool) else 0
    talk['tries'] = tries + 1
    if talk['tries'] < RECOVERY_TRIES:
        return True
    _archive_journal_data(conversation_folder, talk, f"its save failed {talk['tries']} times")
    return False


def save_recovered_talks(talks: list[dict], rememberer, config, conversation_folder: str) -> None:
    """Saves the talks take_unfinished_talk returned, once each; those that fail stay in unfinished_talk.recovering.json
    for the next launch, up to RECOVERY_TRIES failed saves each, then they are archived."""
    taken = {_talk_key(talk) for talk in talks}
    failed = [talk for talk in talks if not save_recovered_talk(talk, rememberer, config)]
    failed = [talk for talk in failed if _kept_for_retry(conversation_folder, talk)]
    try:
        with _recovering_lock:  # a talk that ended meanwhile may have been added (keep_unsaved_talk)
            added = [talk for talk in _load_journal_file(conversation_folder, RECOVERING_FILE) if _talk_key(talk) not in taken]
            _set_recovering(conversation_folder, failed + added)
    except OSError as e:
        logger.error(f"Could not update {RECOVERING_FILE} after saving the cut-off talks ({e})")
        return
    if failed:
        logger.error(f"{len(failed)} cut-off talk(s) could not be saved; tried again at the next launch "
                     f"({journal_path(conversation_folder, RECOVERING_FILE)})")


class conversation_continue_type(Enum):
    NPC_TALK = 1
    PLAYER_TALK = 2
    END_CONVERSATION = 3

class Conversation:
    TOKEN_LIMIT_PERCENT: float = 0.9
    TOKEN_LIMIT_RELOAD_MESSAGES: float = 0.1
    """Controls the flow of a conversation."""
    def __init__(self, context_for_conversation: Context, output_manager: ChatManager, rememberer: Remembering, llm_client: AIClient, stt: Transcriber | None, mic_input: bool, mic_ptt: bool, game = None, dual_input: bool = False) -> None:
        
        self.__context: Context = context_for_conversation
        self.__game = game
        self.__mic_input: bool = mic_input
        self.__mic_ptt: bool = mic_ptt
        self.__dual_input: bool = dual_input
        self.__awaiting_player_input: bool = False
        self.__allow_interruption: bool = context_for_conversation.config.allow_interruption # allow mic interruption
        self.__is_player_interrupting = False
        self.__first_events_sent: bool = False # the talk's first message carries the events from before it started
        self.__stt: Transcriber | None = stt
        self.__events_refresh_time: float = context_for_conversation.config.events_refresh_time  # Time in seconds before events are considered stale
        self.__transcribed_text: str | None = None
        
        # Silence auto-response settings
        self.__silence_auto_response_enabled: bool = context_for_conversation.config.silence_auto_response_enabled
        self.__silence_auto_response_timeout: float = context_for_conversation.config.silence_auto_response_timeout
        self.__silence_auto_response_message: str = context_for_conversation.config.silence_auto_response_message
        self.__silence_auto_response_max_count: int = context_for_conversation.config.silence_auto_response_max_count
        self.__silence_auto_response_count: int = 0  # Track consecutive silent responses
        
        if not self.__context.npcs_in_conversation.contains_player_character(): # TODO: fix this being set to a radiant conversation because of NPCs in conversation not yet being added
            self.__conversation_type: conversation_type = radiant(context_for_conversation.config)
        else:
            self.__conversation_type: conversation_type = pc_to_npc(context_for_conversation.config)        
        self.__messages: message_thread = message_thread(self.__context.config, None)
        self.__output_manager: ChatManager = output_manager
        self.__rememberer: Remembering = rememberer
        self.__llm_client = llm_client
        self.__has_already_ended: bool = False
        self.__allow_mic_input: bool = True # this flag ensures mic input is disabled on conversation end
        self.__sentences: SentenceQueue = SentenceQueue()
        self.__generation_thread: Thread | None = None
        self.__generation_start_lock: Lock = Lock()
        
        # Set up Listen action callback to apply extended pause to STT
        if stt:
            self.__output_manager.set_on_listen_requested(lambda pause_secs: stt.set_temporary_pause(pause_secs))
        
        # self.__actions: list[Action] = actions
        self.last_sentence_audio_length = 0
        self.last_sentence_start_time = time.time()
        self.__end_conversation_keywords = utils.parse_keywords(context_for_conversation.config.end_conversation_keyword)
        self.__awaiting_action_result: bool = False
        # group talks: who does an action that does not name its NPC (fill_action_speakers)
        self.__addressee: str | None = None  # the NPC the player's last line named
        self.__reply_first_speaker: str | None = None  # the first NPC who spoke in the current reply
        self.__image_location: str | None = None  # vision on request: the place the last image was sent for
        self.__whispered_to: list[str] = []  # the NPCs who heard a whisper in this talk (whisper_reminder)
        self.__reply_sentence_counts: dict[str, int] = {}  # spoken sentences per NPC in the current reply
        self.__busy_cap_on: bool = True  # short replies in a fight, read when each reply starts
        self.__journal_started: str = datetime.now(timezone.utc).isoformat(timespec='seconds')  # for unfinished_talk.json
        self.__first_reply_finished: bool = False  # an NPC reply of this talk has ended (game_manager saves a cut-off talk then)

    @property
    def has_already_ended(self) -> bool:
        return self.__has_already_ended
    
    @property
    def context(self) -> Context:
        return self.__context
    
    @property
    def output_manager(self) -> ChatManager:
        return self.__output_manager
    
    @property
    def transcribed_text(self) -> str | None:
        return self.__transcribed_text
    
    @property
    def stt(self) -> Transcriber | None:
        return self.__stt

    @property
    def awaiting_player_input(self) -> bool:
        return self.__awaiting_player_input

    @property
    def first_reply_finished(self) -> bool:
        return self.__first_reply_finished

    @utils.time_it
    def add_or_update_character(self, new_character: list[Character]):
        """Adds or updates a character in the conversation.

        Args:
            new_character (Character): the character to add or update
        """
        characters_removed_by_update = self.__context.add_or_update_characters(new_character, len(self.__messages))
        if len(characters_removed_by_update) > 0:
            self.__save_conversation(is_reload=True, departed_npcs=characters_removed_by_update)

    @utils.time_it
    def start_conversation(self) -> tuple[str, Sentence | None]:
        """Starts a new conversation.

        Returns:
            tuple[str, sentence | None]: Returns a tuple consisting of a reply type and an optional sentence
        """
        greeting: UserMessage | None = self.__conversation_type.get_user_message(self.__context, self.__messages)
        if greeting:
            self.__awaiting_player_input = False
            greeting = self.update_game_events(greeting)
            self.__messages.add_message(greeting)
            self.__request_image_when_useful('')
            self.__start_generating_npc_sentences()
            return comm_consts.KEY_REPLYTYPE_NPCTALK, None
        else:
            self.__awaiting_player_input = True
            return comm_consts.KEY_REPLYTYPE_PLAYERTALK, None

    @utils.time_it
    def continue_conversation(self) -> tuple[str, Sentence | None]:
        """Main workhorse of the conversation. Decides what happens next based on the state of the conversation

        Returns:
            tuple[str, sentence | None]: Returns a tuple consisting of a reply type and an optional sentence
        """
        self.__awaiting_player_input = False
        if self.has_already_ended:
            return comm_consts.KEY_REPLYTYPE_ENDCONVERSATION, None        
        limits = trim_limits(_conversation_limit(), getattr(self.__llm_client, 'token_limit', 0),
                             _system_tokens(self.__llm_client, self.__messages))
        if self.__llm_client.is_too_long(self.__messages, limits[0] if limits else self.TOKEN_LIMIT_PERCENT):
            # Check if conversation too long and if yes initiate intermittent reload
            self.__initiate_reload_conversation()

        # interrupt response if player has spoken (legacy microphone modes only)
        if not self.__dual_input and self.__stt and self.__stt.has_player_spoken:
            self.__stop_generation()
            self.__sentences.clear()
            self.__is_player_interrupting = True
            return comm_consts.KEY_REQUESTTYPE_TTS, None
        
        # restart mic listening as soon as NPC's first sentence is processed
        if not self.__dual_input and self.__mic_input and self.__allow_interruption and not self.__mic_ptt and not self.__stt.is_listening and self.__allow_mic_input and not isinstance(self.__conversation_type, radiant):
            mic_prompt = self.__get_mic_prompt()
            self.__stt.start_listening(mic_prompt)
        
        #Grab the next sentence from the queue
        next_sentence: Sentence | None = self.retrieve_sentence_from_queue()
        
        # Check if this is an action-only sentence (no text, but has actions)
        if next_sentence and len(next_sentence.text.strip()) == 0 and len(next_sentence.actions) > 0:
            if self.__context.npcs_in_conversation.contains_multiple_npcs():
                fill_action_speakers(next_sentence.actions, self.__addressee, self.__reply_first_speaker)
            next_sentence.actions[:] = checked_actions(next_sentence.actions, None)
            if FunctionManager.any_action_requires_response(next_sentence.actions):
                self.__awaiting_action_result = True
            return comm_consts.KEY_REPLYTYPE_NPCACTION, next_sentence
        elif next_sentence and len(next_sentence.text) > 0:
            if {'identifier': comm_consts.ACTION_REMOVECHARACTER} in next_sentence.actions:
                departing_npc = next_sentence.speaker
                self.__context.remove_character(departing_npc, len(self.__messages))
                self.__save_conversation(is_reload=True, departed_npcs=[departing_npc])
            if next_sentence.actions:
                next_sentence.actions[:] = checked_actions(next_sentence.actions, next_sentence.speaker.name)
            if self.__context.npcs_in_conversation.contains_multiple_npcs():
                if self.__reply_first_speaker is None and not next_sentence.speaker.is_player_character:
                    self.__reply_first_speaker = next_sentence.speaker.name
            #if there is a next sentence and it actually has content, return it as something for an NPC to say
            if self.last_sentence_audio_length > 0:
                logger.debug(f'Waiting {round(self.last_sentence_audio_length, 1)} seconds for last voiceline to play')
            # before immediately sending the next voiceline, give the player the chance to interrupt
            while time.time() - self.last_sentence_start_time < self.last_sentence_audio_length:
                if not self.__dual_input and self.__stt and self.__stt.has_player_spoken:
                    self.__stop_generation()
                    self.__sentences.clear()
                    self.__is_player_interrupting = True
                    return comm_consts.KEY_REQUESTTYPE_TTS, None
                time.sleep(0.01)
            self.last_sentence_audio_length = next_sentence.voice_line_duration + self.__context.config.wait_time_buffer
            self.last_sentence_start_time = time.time()
            return comm_consts.KEY_REPLYTYPE_NPCTALK, next_sentence
        else:
            npcs = self.__context.npcs_in_conversation
            if not npcs.get_non_player_characters() and not npcs.get_player_character():
                # nobody can speak or answer (an NPC-to-NPC talk that lost its NPCs): end instead of asking again
                logger.warning("Nobody is left in the conversation; ending it")
                return comm_consts.KEY_REPLYTYPE_ENDCONVERSATION, None
            # Check if end conversation was requested via tool call
            if self.__output_manager.end_conversation_requested:
                self.__output_manager.clear_end_conversation_requested()
                self.initiate_end_sequence()
                return comm_consts.KEY_REPLYTYPE_NPCTALK, None
            #Ask the conversation type here, if we should end the conversation
            if self.__conversation_type.should_end(self.__context, self.__messages):
                self.initiate_end_sequence()
                return comm_consts.KEY_REPLYTYPE_NPCTALK, None
            else:
                #If not ended, ask the conversation type for an automatic user message. If there is None, signal the game that the player must provide it 
                new_user_message = self.__conversation_type.get_user_message(self.__context, self.__messages)
                if new_user_message:
                    new_user_message = self.update_game_events(new_user_message)
                    self.__messages.add_message(new_user_message)
                    self.__start_generating_npc_sentences()
                    return comm_consts.KEY_REPLYTYPE_NPCTALK, None
                else:
                    self.__awaiting_player_input = True
                    return comm_consts.KEY_REPLYTYPE_PLAYERTALK, None

    @utils.time_it
    def process_player_input(self, player_text: str) -> tuple[str, bool, Sentence|None]:
        """Submit the input of the player to the conversation

        Args:
            player_text (str): The input text / voice transcribe of what the player character is supposed to say. Can be empty if mic input has not yet been parsed

        Returns:
            tuple[str, bool]: Returns a tuple consisting of updated player text (if using mic input) and whether or not in-game events need to be refreshed (depending on how much time has passed)
        """
        player_character = self.__context.npcs_in_conversation.get_player_character()
        if not player_character:
            return '', False, None # If there is no player in the conversation, exit here
        if self.__dual_input and not player_text and not self.__awaiting_player_input:
            return '', False, None

        events_need_updating: bool = False

        with self.__generation_start_lock: #This lock makes sure no new generation by the LLM is started while we clear this
            self.__stop_generation() # Stop generation of additional sentences right now
            self.__sentences.clear() # Clear any remaining sentences from the list

            # Dual mode uses the existing Transcriber for one bounded, explicit
            # capture. Its transcript then falls through the ordinary message path.
            if self.__dual_input:
                if player_text:
                    self.__awaiting_player_input = False
                else:
                    if not self.__stt or not self.__allow_mic_input:
                        return '', False, None
                    # The Listen action's longer pause is already applied to the
                    # Transcriber; clear the flag so it only covers this reply.
                    if self.__output_manager.listen_requested:
                        self.__output_manager.clear_listen_requested()
                    input_wait_start_time = time.time()
                    player_text = capture_dual_input_once(
                        self.__stt,
                        self.__get_mic_prompt(),
                        dual_input_silence_timeout(self.__context.config),
                    )
                    if not player_text or not utils.clean_text(player_text):
                        return '', False, None
                    self.__awaiting_player_input = False
                    if time.time() - input_wait_start_time >= self.__events_refresh_time:
                        events_need_updating = True
                        logger.debug('Updating game events...')
                        return player_text, events_need_updating, None

            # If the player's input does not already exist, parse legacy mic input if enabled.
            if not self.__dual_input and self.__mic_input and len(player_text) == 0:
                player_text = None
                
                listen_mode_active = self.__output_manager.listen_requested
                if listen_mode_active:
                    self.__output_manager.clear_listen_requested()
                
                if not self.__stt.is_listening and self.__allow_mic_input:
                    self.__stt.start_listening(self.__get_mic_prompt())
                
                # Use timeout if timeout is enabled, max count is not reached, and Listen mode is not active
                use_silence_timeout = (self.__silence_auto_response_enabled and 
                                       self.__silence_auto_response_count < self.__silence_auto_response_max_count and
                                       not listen_mode_active)
                silence_timeout = self.__silence_auto_response_timeout if use_silence_timeout else 0
                
                # Start tracking how long it has taken to receive a player response
                input_wait_start_time = time.time()
                while not player_text:
                    player_text = self.__stt.get_latest_transcription(silence_timeout=silence_timeout)
                    
                    # Handle silence timeout (None returned)
                    if player_text is None:
                        self.__silence_auto_response_count += 1
                        logger.log(23, f"Player silent for {self.__silence_auto_response_timeout} seconds. Auto-response count: {self.__silence_auto_response_count}/{self.__silence_auto_response_max_count}")
                        player_text = self.__silence_auto_response_message
                        
                        # If max count reached, log that auto-response is now disabled
                        if self.__silence_auto_response_count >= self.__silence_auto_response_max_count:
                            logger.log(23, f"Max consecutive silence count ({self.__silence_auto_response_max_count}) reached. Auto-response disabled until player speaks")
                        break
                    elif player_text:
                        # Player spoke -> reset the silence counter
                        self.__silence_auto_response_count = 0

                # Stop listening once input has been detected to give the NPC a chance to speak
                # This also needs to apply when interruptions are allowed,
                # otherwise the player could constantly speak over the NPC and never hear a response.
                # Also before the events refresh below: the game sends the text back, which skips this branch, so
                # the microphone would otherwise stay open and the next turn would never start listening again.
                self.__stt.stop_listening()

                if time.time() - input_wait_start_time >= self.__events_refresh_time:
                    # If too much time has passed, in-game events need to be updated
                    events_need_updating = True
                    logger.debug('Updating game events...')
                    return player_text, events_need_updating, None

            npcs = self.__context.npcs_in_conversation
            heard = hear_player(player_text, npcs.get_non_player_characters(), npcs.contains_multiple_npcs(),
                                earshot_enabled(self.__context.config))
            new_message: UserMessage = UserMessage(self.__context.config, heard['told'], player_character.name, False)
            new_message.is_multi_npc_message = npcs.contains_multiple_npcs()
            new_message = self.update_game_events(new_message)
            if heard['marker']:
                new_message.add_event([heard['marker']])
                logger.log(23, f"Earshot: {heard['marker']}")
            self.__add_whisper_reminder(new_message, heard)
            self.__messages.add_message(new_message)
            self.__write_journal()
            player_voiceline = self.__get_player_voiceline(player_character, heard['words'])
            text = heard['words']
            logger.log(23, f"Text passed to NPC: {new_message.text}")
            self.__addressee = heard['addressee']
            _publish_hearing(heard['hearing'])

        ejected_npc = self.__does_dismiss_npc_from_conversation(text)
        kind = goodbye_kind(ejected_npc is not None, self.__has_conversation_ended(text),
                            self.__context.npcs_in_conversation.contains_multiple_npcs())
        if kind == 'eject':
            self.__prepare_eject_npc_from_conversation(ejected_npc)
        elif kind == 'end':
            new_message.is_system_generated_message = True # Flag message containing goodbye as a system message to exclude from summary
            self.initiate_end_sequence()
        else:
            self.__request_image_when_useful(text)
            self.__start_generating_npc_sentences()

        return player_text, events_need_updating, player_voiceline

    def __add_whisper_reminder(self, message: UserMessage, heard: dict):
        """Group talks, from a whisper somebody heard on: says with each line, the whisper too, who alone knows its words."""
        hearing_now = heard['hearing']
        if not hearing_now:
            return
        if hearing_now['whisper']:
            self.__whispered_to += [name for name in hearing_now['heard_by'] if name not in self.__whispered_to]
        if self.__whispered_to:
            message.add_event([whisper_reminder(self.__whispered_to)])

    def __request_image_when_useful(self, player_text: str):
        """Vision on request (Mantella's on-demand mode, with the Look action enabled): asks for an image on the next
        reply when image_reason gives one. Other vision modes are left as they are."""
        try:
            client = reply_client(self.__output_manager, self.__context.npcs_in_conversation, self.__llm_client)
            if getattr(getattr(client, '_vision_mode', None), 'value', '') != 'on_demand':
                return
            location = self.__context.location
            reason = image_reason(location, self.__image_location, player_text)
            if not reason:
                return
            self.__image_location = location
            client.enable_vision_for_next_call()
            logger.log(23, f"Vision on request: image on this reply ({reason})")
        except Exception as e:
            logger.debug(f"Vision on request: no image asked for ({e})")

    def __get_mic_prompt(self):
        mic_prompt = f"This is a conversation with {self.__context.get_character_names_as_text(False)} in {self.__context.location}."
        #logger.log(23, f'Context for mic transcription: {mic_prompt}')
        import src.extensions as src_extensions
        extensions = src_extensions.registry()
        if not extensions.has('mic_prompt'):
            return mic_prompt
        names = [c.name for c in self.__context.npcs_in_conversation.get_non_player_characters()]
        extended = extensions.filter('mic_prompt', mic_prompt, {'names': names, 'location': str(self.__context.location or '')})
        return extended if isinstance(extended, str) and extended.strip() else mic_prompt
    
    @utils.time_it
    def __get_player_voiceline(self, player_character: Character | None, player_text: str) -> Sentence | None:
        """Synthesizes the player's input if player voice input is enabled, or else returns None
        """
        player_character_voiced_sentence: Sentence | None = None
        if self.__should_voice_player_input(player_character):
            player_character_voiced_sentence = self.__output_manager.generate_sentence(SentenceContent(player_character, player_text, SentenceTypeEnum.SPEECH, False))
            if player_character_voiced_sentence.error_message:
                player_message_content: SentenceContent = SentenceContent(player_character, player_text, SentenceTypeEnum.SPEECH, False)
                player_character_voiced_sentence = Sentence(player_message_content, "" , 2.0)

        return player_character_voiced_sentence

    @utils.time_it
    def update_context(self, location: str | None, time: int, custom_ingame_events: list[str] | None, weather: str | None, npcs_nearby: list[dict[str, Any]] | None, custom_context_values: dict[str, Any] | None, config_settings: dict[str, Any] | None, game_days: float | None = None):
        """Updates the context with a new set of values

        Args:
            location (str): the location the characters are currently in
            time (int): the current ingame time
            custom_ingame_events (list[str]): a list of events that happend since the last update
            custom_context_values (dict[str, Any]): the current set of context values
            game_days (float): the full game timestamp (days.fraction)
        """
        self.__context.update_context(location, time, custom_ingame_events, weather, npcs_nearby, custom_context_values, config_settings, game_days)
        note = getattr(self.__rememberer, 'note_game_days', None)
        if note:  # the memory text built for this update knows the game time it was sent at (None: not sent)
            note(game_days)
        if self.__context.have_actors_changed:
            self.__update_conversation_type()
            self.__context.have_actors_changed = False

    @utils.time_it
    def __update_conversation_type(self):
        """This changes between pc_to_npc, multi_npc and radiant conversation_types based on the current state of the context
        """
        # If the conversation can proceed for the first time, it starts and we add the system_message with the prompt
        if not self.__has_already_ended:
            self.__stop_generation()
            self.__sentences.clear()
            
            if not self.__context.npcs_in_conversation.contains_player_character():
                self.__conversation_type = radiant(self.__context.config)
            elif self.__context.npcs_in_conversation.active_character_count() >= 3:
                self.__conversation_type = multi_npc(self.__context.config)
            else:
                self.__conversation_type = pc_to_npc(self.__context.config)

            new_prompt = self.__conversation_type.generate_prompt(self.__context)        
            if len(self.__messages) == 0:
                self.__messages: message_thread = message_thread(self.__context.config, new_prompt)
            else:
                points = self.__participation_points()
                self.__conversation_type.adjust_existing_message_thread(new_prompt, self.__messages)
                self.__messages.reload_message_thread(new_prompt, self.__llm_client.is_too_long, self.TOKEN_LIMIT_RELOAD_MESSAGES)
                self.__move_participation(points)

    def __participation_points(self) -> list[tuple[str, str, int]]:
        """The NPCs' join and leave points as (event, name, talk messages after it), before the thread loses messages."""
        return [(event, name, talk_messages_from(self.__messages, index))
                for event, name, index in self.__context.npcs_in_conversation.get_participation_log()]

    def __move_participation(self, points: list[tuple[str, str, int]]):
        """Puts the join and leave points where they belong in the shortened thread. Mantella leaves them at the old
        message numbers, so whoever joined late lost what was said to them next: the greeting goes when the talk becomes
        a group's, and most of the talk when it is trimmed."""
        self.__context.npcs_in_conversation._Characters__participation_log = [
            (event, name, max(1, len(self.__messages) - following)) for event, name, following in points]

    @utils.time_it
    def update_game_events(self, message: UserMessage) -> UserMessage:
        """Add in-game events to player's response"""

        all_ingame_events = self.__context.get_context_ingame_events()
        if self.__output_manager.discarded_character_name:
            discarded = self.__output_manager.discarded_character_name
            npc_names = [c.name for c in self.__context.npcs_in_conversation.get_non_player_characters()]
            all_ingame_events.append(f"{discarded} is not in this conversation. Only {', '.join(npc_names)} can speak.")
            self.__output_manager.clear_discarded_character_name()
        if self.__is_player_interrupting:
            all_ingame_events.append('Interrupting...')
            self.__is_player_interrupting = False
        all_ingame_events = self.__extension_dialogue_events(all_ingame_events, not self.__first_events_sent)
        self.__first_events_sent = True
        max_events = min(len(all_ingame_events) ,self.__context.config.max_count_events)
        message.add_event(all_ingame_events[-max_events:])
        self.__context.clear_context_ingame_events()        

        if message.count_ingame_events() > 0:            
            logger.log(28, f'In-game events since previous exchange:\n{message.get_ingame_events_text()}')

        return message

    def __extension_dialogue_events(self, events: list[str], is_first: bool) -> list[str]:
        """Lets an extension shorten stored normal-menu dialogue before the events go on a message. is_first: these
        events go on the talk's first message (the dialogue from before the talk); later ones were added during it."""
        try:
            import src.extensions as src_extensions
            extensions = src_extensions.registry()
            player = self.__context.npcs_in_conversation.get_player_character()
            if not events or not player or not extensions.has('dialogue_events'):
                return events
            return extensions.filter('dialogue_events', events, {
                'player': player.name, 'characters': self.__context.npcs_in_conversation.get_non_player_characters(),
                'world_id': self.__context.world_id, 'game_days': self.__context.game_days, 'summaries': self.__rememberer,
                'is_first': is_first})
        except Exception as e:
            logger.warning(f"Could not run the dialogue_events extensions ({e}); events kept as they are")
            return events

    @utils.time_it
    def resume_after_interrupting_action(self) -> bool:
        """Inject a synthetic user message once action results arrive so the LLM can continue
        
        Returns:
            bool: True if conversation was resumed, False if no action was awaiting or no events available
        """
        if not self.__awaiting_action_result:
            return False

        pending_events = self.__context.get_context_ingame_events()
        if not pending_events:
            return False

        # Add synthetic user message containing just the new in-game events
        player_character = self.__context.npcs_in_conversation.get_player_character()
        player_name = player_character.name if player_character else ""
        synthetic_message = UserMessage(self.__context.config, "", player_name, True)
        synthetic_message.is_multi_npc_message = self.__context.npcs_in_conversation.contains_multiple_npcs()
        synthetic_message = self.update_game_events(synthetic_message)
        self.__messages.add_message(synthetic_message)

        self.__sentences.clear()
        self.__awaiting_action_result = False
        # Do not allow the LLM to use tools a second time in a row (can cause an endless loop)
        self.__start_generating_npc_sentences(allow_tool_use=False)
        
        return True

    @utils.time_it
    def retrieve_sentence_from_queue(self) -> Sentence | None:
        """Retrieves the next sentence from the queue.
        If there is a sentence, adds the sentence to the last assistant_message of the message_thread.
        If the last message is not an assistant_message, a new one will be added.

        Returns:
            sentence | None: The next sentence from the queue or None if the queue is empty
        """
        next_sentence: Sentence | None = self.__sentences.get_next_sentence() #This is a blocking call. Execution will wait here until queue is filled again
        while next_sentence and beyond_busy_cap(next_sentence, self.__reply_sentence_counts, self.__busy_cap_on):
            # in a fight: clipped lines, not three polished sentences (the end of the reply still comes, never cut)
            logger.log(23, f"In a fight: {next_sentence.speaker.name} keeps it short; left out: {next_sentence.text.strip()}")
            next_sentence = self.__sentences.get_next_sentence()
        if not next_sentence:
            return None
        
        if not next_sentence.is_system_generated_sentence and not next_sentence.speaker.is_player_character:
            last_message = self.__messages.get_last_message()
            if not isinstance(last_message, AssistantMessage):
                last_message = AssistantMessage(self.__context.config)
                last_message.is_multi_npc_message = self.__context.npcs_in_conversation.contains_multiple_npcs()
                self.__messages.add_message(last_message)
            last_message.add_sentence(next_sentence)
        elif next_sentence.is_system_generated_sentence and not next_sentence.text.strip():
            self.__first_reply_finished = True  # the empty end of the reply: the NPC reply is finished
            self.__write_journal()
        return next_sentence

    def __write_journal(self):
        """Rewrites unfinished_talk.json with the talk so far; a failure is logged and never stops the talk."""
        if self.__has_already_ended:
            return
        try:
            npcs = self.__context.npcs_in_conversation
            others = npcs.get_non_player_characters()
            if not others:
                return
            write_journal(conversation_log.game_path, talk_journal(self.__context.world_id, npcs.get_player_name(), others,
                                                                   self.__messages, self.__journal_started, self.__context.game_days,
                                                                   isinstance(self.__conversation_type, radiant),
                                                                   npcs.get_participation_log()))
        except Exception as e:
            logger.warning(f"Could not write {JOURNAL_FILE} ({e}); a crash now would lose this talk's memory")
   
    @utils.time_it
    def initiate_end_sequence(self):
        """Replaces all remaining sentences with a "goodbye" sentence that also prompts the game to request a stop to the conversation using an action
        """
        if not self.__has_already_ended:
            config = self.__context.config            
            self.__stop_generation()
            self.__sentences.clear()
            if self.__stt:
                self.__stt.stop_listening()
                self.__allow_mic_input = False
            # say goodbyes
            npc = self.__context.npcs_in_conversation.last_added_character
            if npc:
                goodbye_sentence = self.__output_manager.generate_sentence(SentenceContent(npc, config.goodbye_npc_response, SentenceTypeEnum.SPEECH, True))
                if goodbye_sentence:
                    goodbye_sentence.actions.append({'identifier': comm_consts.ACTION_ENDCONVERSATION})
                    self.__sentences.put(goodbye_sentence)
                    
    @utils.time_it
    def contains_character(self, ref_id: str) -> bool:
        for actor in self.__context.npcs_in_conversation.get_all_characters():
            if actor.ref_id == ref_id:
                return True
        return False
    
    @utils.time_it
    def get_character(self, ref_id: str) -> Character | None:
        for actor in self.__context.npcs_in_conversation.get_all_characters():
            if actor.ref_id == ref_id:
                return actor
        return None

    @utils.time_it
    def end(self, end_timestamp: float | None = None):
        """Ends a conversation
        
        Args:
            end_timestamp: Optional game timestamp (days passed as float) when conversation ends
        """
        self.__has_already_ended = True
        self.__stop_generation()
        drop_image_requests(self.__output_manager, self.__llm_client)
        self.__sentences.clear()
        self.__save_conversation(is_reload=False, end_timestamp=end_timestamp)
    
    def __note_speaking_npcs(self):
        """Names the NPCs of this reply for the usage log, and their base ids for extensions that need the speakers
        before the game has written its speaker file; a failure here must not stop the reply."""
        try:
            import src.extensions as src_extensions
            registry = src_extensions.registry()
            npcs = self.__context.npcs_in_conversation.get_non_player_characters()
            registry.speaking = ', '.join(npc.name for npc in npcs)
            registry.speaking_ids = [i for i in (_speaker_base_id(npc) for npc in npcs) if i]
            registry.speaking_self_named = [npc.name for npc in npcs if speaks_of_self_by_name(npc)]
        except Exception as e:
            logger.debug(f"Could not note the NPCs for the usage log: {e}")

    @utils.time_it
    def __start_generating_npc_sentences(self, allow_tool_use: bool = True):
        """Starts a background Thread to generate sentences into the SentenceQueue"""    
        with self.__generation_start_lock:
            if not self.__generation_thread or not self.__generation_thread.is_alive():
                npcs = self.__context.npcs_in_conversation
                if not npcs.last_added_character:
                    # generate_response returns at once here without ending the reply; don't leave the queue waiting
                    logger.warning("No NPC in the conversation; nothing to generate")
                    _end_sentence_queue(self.__sentences, npcs.get_player_character())
                    return
                speaker = npcs.last_added_character
                self.__reply_first_speaker = None
                self.__reply_sentence_counts = {}
                self.__busy_cap_on = setting_on(self.__context.config, COMBAT_SETTING)
                self.__sentences.is_more_to_come = True
                # Generate tools if advanced actions are enabled
                tools = None
                if self.context.config.advanced_actions_enabled:
                    tools = FunctionManager.generate_context_aware_tools(self.__context, self.__game)
                    if not allow_tool_use and tools:
                        # Anthropic (Native) still sends them with tool_choice none, for the cache; other services get none
                        from src.llm.client_base import NoToolUse
                        tools = NoToolUse(tools)
                # Capture current OpenTelemetry context for the new thread
                opentelemetry_context = OpenTelemetryContext.get_current()
                keyword_actions = self.__offered_keyword_actions(self.context.config.actions)
                self.__note_speaking_npcs()
                def thread_target():
                    set_parent_context(opentelemetry_context)
                    _generate_into_queue(lambda: self.__output_manager.generate_response(self.__messages, self.__context.npcs_in_conversation, self.__sentences, keyword_actions, tools, self.__game),
                                         self.__sentences, speaker)
                self.__generation_thread = Thread(target=thread_target)
                self.__generation_thread.start()

    @staticmethod
    def __offered_keyword_actions(actions: list[Action]) -> list[Action]:
        """The actions whose "Name:" keyword may fire from the NPC's text: the same ones the extensions would offer
        as tools to these speakers. Without this, a line containing e.g. "Undress:" ran an action that is hidden from
        this NPC as a tool."""
        import src.extensions as src_extensions
        extensions = src_extensions.registry()
        if not actions or not extensions.has('filter_tools'):
            return actions
        as_tools = [{'type': 'function', 'function': {'name': action.name}} for action in actions]
        offered = {t.get('function', {}).get('name') for t in extensions.filter('filter_tools', as_tools, {'keyword_actions': True}) or []}
        return [action for action in actions if action.name in offered]

    @utils.time_it
    def __stop_generation(self):
        """Stops the current generation of sentences if there is one
        """
        self.__output_manager.stop_generation()
        while self.__generation_thread and self.__generation_thread.is_alive():
            time.sleep(0.1)
        self.__generation_thread = None

    @utils.time_it
    def __prepare_eject_npc_from_conversation(self, npc: Character):
        if not self.__has_already_ended:            
            self.__stop_generation()
            self.__sentences.clear()            
            # say goodbye
            goodbye_sentence = self.__output_manager.generate_sentence(SentenceContent(npc, self.__context.config.goodbye_npc_response, SentenceTypeEnum.SPEECH, False))
            if goodbye_sentence:
                goodbye_sentence.actions.append({'identifier':comm_consts.ACTION_REMOVECHARACTER})
                self.__sentences.put(goodbye_sentence)        

    @utils.time_it
    def __save_conversation(self, is_reload: bool, departed_npcs: list[Character] | None = None, end_timestamp: float | None = None):
        """Saves conversation log and state for each NPC in the conversation"""
        npcs = self.__context.npcs_in_conversation

        if departed_npcs is not None:
            npcs_to_summarize = departed_npcs
        else:
            npcs_to_summarize = npcs.get_non_player_characters()

        # Skip the stock summary if disabled (but always allow reloads to save state). The summarize extensions still
        # run: they keep their own memory and reset their per-talk state there.
        stock_summary = is_reload or self.__context.config.conversation_summary_enabled
        if not stock_summary:
            logger.info("Conversation summaries disabled. Skipping summary generation.")

        # Get and clear pending shares (only on final save, not reload)
        pending_shares = None
        if not is_reload:
            pending_shares = npcs.get_pending_shares()
            npcs.clear_pending_shares()

        # Fall back to the latest game timestamp from context updates if no explicit timestamp was provided
        if end_timestamp is None:
            end_timestamp = self.__context.game_days

        is_radiant = isinstance(self.__conversation_type, radiant)
        failed = store_talk(self.__rememberer, self.__messages, npcs_to_summarize, npcs, self.__context.world_id, is_reload, pending_shares,
                            end_timestamp, is_radiant, departed=departed_npcs is not None, stock_summary=stock_summary)
        unsaved = [npc for npc in npcs_to_summarize if npc.name in failed]
        if unsaved:
            talk = talk_journal(self.__context.world_id, npcs.get_player_name(), unsaved, self.__messages, self.__journal_started, end_timestamp,
                                is_radiant, npcs.get_participation_log())
            if not keep_unsaved_talk(conversation_log.game_path, talk):
                return  # unfinished_talk.json stays, for the next launch
            self.__journal_started = datetime.now(timezone.utc).isoformat()  # what follows is told apart from the kept part
        remove_journal(conversation_log.game_path)  # saved or kept: the next message writes the talk anew

    @utils.time_it
    def __initiate_reload_conversation(self):
        """Places a "gather thoughts" sentence add the front of the queue that also prompts the game to request a reload of the conversation using an action"""
        latest_npc = self.__context.npcs_in_conversation.last_added_character
        if not latest_npc: 
            self.initiate_end_sequence()
            return
        
        # Play gather thoughts
        collecting_thoughts_text = self.__context.config.collecting_thoughts_npc_response
        collecting_thoughts_sentence = self.__output_manager.generate_sentence(SentenceContent(latest_npc, collecting_thoughts_text, SentenceTypeEnum.SPEECH, True))
        if collecting_thoughts_sentence:
            collecting_thoughts_sentence.actions.append({'identifier': comm_consts.ACTION_RELOADCONVERSATION})
            self.__sentences.put_at_front(collecting_thoughts_sentence)
    
    @utils.time_it
    def reload_conversation(self):
        """Reloads the conversation
        """
        self.__save_conversation(is_reload=True)
        # Reload
        new_prompt = self.__conversation_type.generate_prompt(self.__context)
        limits = trim_limits(_conversation_limit(), getattr(self.__llm_client, 'token_limit', 0))
        points = self.__participation_points()
        self.__messages.reload_message_thread(new_prompt, self.__llm_client.is_too_long, limits[1] if limits else self.TOKEN_LIMIT_RELOAD_MESSAGES)
        self.__move_participation(points)

    @utils.time_it
    def __has_conversation_ended(self, last_user_text: str) -> bool:
        """Checks if the last player text has ended the conversation

        Args:
            last_user_text (str): the text to check

        Returns:
            bool: true if the conversation has ended, false otherwise
        """
        # transcriber = self.__stt
        config = self.__context.config
        transcript_cleaned = utils.clean_text(last_user_text)

        # check if user is ending conversation
        return Transcriber.activation_name_exists(transcript_cleaned, self.__end_conversation_keywords)

    @utils.time_it
    def __does_dismiss_npc_from_conversation(self, last_user_text: str) -> Character | None:
        """Checks if the last player text dismisses an NPC from the conversation

        Args:
            last_user_text (str): the text to check

        Returns:
            bool: true if the conversation has ended, false otherwise
        """
        transcript_cleaned = utils.clean_text(last_user_text)

        words = transcript_cleaned.split()
        for i, word in enumerate(words):
            if word in self.__end_conversation_keywords:
                if i < (len(words) - 1):
                    next_word = words[i + 1]
                    for npc_name in self.__context.npcs_in_conversation.get_all_names():
                        if next_word in npc_name.lower().split():
                            return self.__context.npcs_in_conversation.get_character_by_name(npc_name)
        return None
    
    @utils.time_it
    def __should_voice_player_input(self, player_character: Character) -> bool:
        game_value: Any = player_character.get_custom_character_value(comm_consts.KEY_ACTOR_PC_VOICEPLAYERINPUT)
        if game_value == None:
            return self.__context.config.voice_player_input
        return game_value
