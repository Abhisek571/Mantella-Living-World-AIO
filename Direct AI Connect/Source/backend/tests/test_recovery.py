"""Offline tests: talk recovery after a crash. While a talk runs, conversation.py keeps unfinished_talk.json next to
Mantella's conversation logs (rewritten after each player line and each finished NPC reply, removed once the talk is
saved). At the first talk start after a launch, game_manager moves a leftover file to unfinished_talk.recovering.json
and, once the new talk's first reply is over (or the talk ends), saves it through the normal save path in the
background, told that the talk was cut off; the recovering file goes only after that save succeeds. A file whose world
folder is gone, or that cannot be read, is added to unfinished_talk.archive.json (a list, newest last, 20 kept).
The journal helpers, three Conversation methods and four GameStateManager methods
are taken out of the modules, with fake messages, characters and memory, so none of Mantella's imports are needed.
Run with a Python 3.11: test_recovery.py <repo Source/backend dir>"""
import ast, json, logging, os, shutil, sys, tempfile, threading
from enum import Enum
from pathlib import Path
from types import SimpleNamespace as NS

BACKEND = Path(sys.argv[1]).resolve()
FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


logged = []
class Collect(logging.Handler):
    def emit(self, record):
        logged.append((record.levelno, record.getMessage()))
log = logging.getLogger('recovery-test')
log.setLevel(1)
log.addHandler(Collect())
log.propagate = False


# --- fakes with the shapes of Mantella 0.14's classes --------------------------------------------------------------
class UserMessage:
    def __init__(self, config, text, player_character_name='', is_system_generated_message=False):
        self.text, self.player = text, player_character_name
        self.is_system_generated_message = is_system_generated_message
        self.is_multi_npc_message = False
        self.__ingame_events = []  # private as in Mantella: the Hub reads _UserMessage__ingame_events
    def add_event(self, events): self.__ingame_events += [e for e in events if len(e) > 0]
    def get_formatted_content(self):
        prefix = f"{self.player}: " if self.is_multi_npc_message else ''
        return ''.join(f"*{e}*\n" for e in self.__ingame_events) + prefix + self.text

class AssistantMessage:
    def __init__(self, config=None, is_system_generated_message=False):
        self.sentences = []
        self.is_system_generated_message = is_system_generated_message
        self.is_multi_npc_message = False
    def add_sentence(self, sentence): self.sentences.append(sentence.content)
    def get_formatted_content(self): return ' '.join(s.text.strip() for s in self.sentences)

class ToolMessage:
    is_system_generated_message = False
    def get_formatted_content(self): return 'done'

class SystemMessage:
    is_system_generated_message = True
    def get_formatted_content(self): return 'You are Lydia.'

class message_thread:
    def __init__(self, config, prompt):
        self.items = [SystemMessage()] if prompt else []
    def __len__(self): return len(self.items)
    def __getitem__(self, index): return self.items[index]
    def add_message(self, message): self.items.append(message)
    def get_last_message(self): return self.items[-1]
    @staticmethod
    def transform_to_openai_messages(messages): return [{"content": m.get_formatted_content()} for m in messages]
    def get_talk_only(self):
        return [m for m in self.items if isinstance(m, (UserMessage, AssistantMessage)) and not m.is_system_generated_message]

class Character:
    def __init__(self, base_id, ref_id, name, gender, race, is_player_character, *rest, **named):
        self.base_id, self.ref_id, self.name, self.is_player_character = base_id, ref_id, name, is_player_character

class Characters:
    def __init__(self):
        self.active, self.log, self.player, self.shares = {}, [], None, []
    def add_or_update_character(self, character, message_count=0):
        self.active[character.name] = character
        if character.is_player_character:
            self.player = character
        else:
            self.log.append(('join', character.name, message_count))
    def get_non_player_characters(self): return [c for c in self.active.values() if not c.is_player_character]
    def get_player_name(self): return self.player.name if self.player else None
    def get_participation_log(self): return list(self.log)
    def get_pending_shares(self): return list(self.shares)
    def clear_pending_shares(self): self.shares = []

class SentenceTypeEnum(Enum):
    SPEECH = 1
    NARRATION = 2

class SentenceContent:
    def __init__(self, speaker, text, sentence_type, is_system_generated_sentence=False):
        self.speaker, self.text, self.sentence_type = speaker, text, sentence_type

class radiant:
    pass

class ConversationLog:
    def __init__(self): self.game_path, self.saved = '', []
    def save_conversation_log(self, npc, messages, world_id): self.saved.append((npc.name, world_id))

class SummaryClient:
    """Stands in for the summary model: records each transcript it is asked to summarise."""
    def __init__(self): self.transcripts = []
    def summarize(self, text):
        self.transcripts.append(text)
        return 'Lydia talked with the player.'

class Rememberer:
    """Stands in for Summaries.save_conversation_state: summarises through the fake summary client."""
    def __init__(self, fail=False, unsaved=()):
        self.client, self.calls, self.fail = SummaryClient(), [], fail
        self.unsaved = unsaved  # the NPCs whose summary request gives nothing
    def save_conversation_state(self, messages, npcs_to_summarize, npcs, world_id, is_reload=False, pending_shares=None,
                                end_timestamp=None, is_radiant=False, departed=False, stock_summary=True):
        if self.fail:
            raise RuntimeError('summary service down')
        self.calls.append(dict(names=[c.name for c in npcs_to_summarize], world_id=world_id, is_reload=is_reload,
                               departed=departed, end_timestamp=end_timestamp, stock_summary=stock_summary, is_radiant=is_radiant,
                               player=npcs.get_player_name(), joins=list(getattr(npcs, 'log', []))))
        self.client.summarize('\n'.join(m.get_formatted_content() for m in messages.get_talk_only()))
        return [c.name for c in npcs_to_summarize if c.name in self.unsaved]


class SyncThread:
    """threading.Thread that runs its target at start(), so the test sees the result at once."""
    started = []
    def __init__(self, target=None, args=(), kwargs=None, daemon=None, name=None):
        self.target, self.args, self.kwargs, self.daemon = target, args, kwargs or {}, daemon
    def start(self):
        SyncThread.started.append(self.daemon)
        self.target(*self.args, **self.kwargs)


# --- load the code under test ---------------------------------------------------------------------------------------
JOURNAL_NAMES = {'JOURNAL_FILE', 'JOURNAL_ARCHIVE_FILE', 'RECOVERING_FILE', 'CUT_OFF_EVENT', '_journal_lock', 'PLAYER_REF_ID',
                 '_is_journal_message', 'joined_lines', '_joined_at',
                 'PLAYER_BASE_ID', '_speaker_base_id', 'talk_messages_from', 'journal_path', 'journal_messages', 'talk_journal', '_write_json_file',
                 '_remove_file', 'write_journal', 'remove_journal', '_archive_journal', '_archive_journal_data', 'ARCHIVE_LIMIT',
                 '_read_archive', '_append_archive',
                 '_journal_problem', '_load_journal_file', '_talk_key', '_set_recovering', 'take_unfinished_talk',
                 '_journal_character', '_journal_player_line', 'rebuild_talk', 'store_talk', 'save_recovered_talk', 'save_recovered_talks',
                 'RECOVERY_TRIES', '_kept_for_retry', '_recovering_lock', 'keep_unsaved_talk'}

def module_nodes(tree, names):
    return [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in names)
            or (isinstance(n, ast.Assign) and any(getattr(t, 'id', None) in names for t in n.targets))]

def class_with(tree, cls, names):
    source = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    methods = [n for n in source.body if isinstance(n, ast.FunctionDef) and n.name in names]
    for m in methods:
        m.decorator_list = []
    return ast.ClassDef(name=cls, bases=[], keywords=[], body=methods, decorator_list=[]), len(methods)

CONV = 'src/conversation/conversation.py'
conv_tree = ast.parse((BACKEND / CONV).read_text(encoding='utf-8'))
nodes = module_nodes(conv_tree, JOURNAL_NAMES)
found = {getattr(n, 'name', None) or n.targets[0].id for n in nodes}
check('journal helpers present in conversation.py', found == JOURNAL_NAMES, sorted(JOURNAL_NAMES - found))
conv_log = ConversationLog()
space = {'Any': object, 'logger': log, 'os': os, 'json': json, 'tempfile': tempfile, 'Lock': threading.Lock, 'SimpleNamespace': NS,
         'UserMessage': UserMessage, 'ToolMessage': ToolMessage, 'AssistantMessage': AssistantMessage, 'message_thread': message_thread,
         'Character': Character, 'Characters': Characters, 'SentenceContent': SentenceContent,
         'SentenceTypeEnum': SentenceTypeEnum, 'Equipment': lambda items: NS(items=items), 'radiant': radiant,
         'Sentence': object, 'conversation_log': conv_log, 'datetime': __import__('datetime').datetime,
         'timezone': __import__('datetime').timezone, 'beyond_busy_cap': lambda sentence, counts, cap_on=True: False}
exec(compile(ast.Module(body=nodes, type_ignores=[]), CONV, 'exec'), space)
conv_class, count = class_with(conv_tree, 'Conversation', {'__write_journal', '__save_conversation', 'retrieve_sentence_from_queue',
                                                          '__participation_points', '__move_participation'})
check('Conversation has the methods under test', count == 5, count)
exec(compile(ast.fix_missing_locations(ast.Module(body=[conv_class], type_ignores=[])), CONV, 'exec'), space)
Conv = space['Conversation']

GM = 'src/game_manager.py'
gm_tree = ast.parse((BACKEND / GM).read_text(encoding='utf-8'))
gm_class, count = class_with(gm_tree, 'GameStateManager', {'__recover_unfinished_talk', '__start_pending_recovery',
                                                           'continue_conversation', 'end_conversation'})
check('GameStateManager has the recovery steps', count == 4, count)
comm = NS(KEY_REPLYTYPE='mantella_reply_type', KEY_REPLYTYPE_NPCTALK='mantella_npc_talk', KEY_REPLYTYPE_PLAYERTALK='mantella_player_talk',
          KEY_REQUESTTYPE_TTS='mantella_tts', KEY_REPLYTYPE_NPCACTION='mantella_npc_action', KEY_INPUTTYPE='mantella_input_type',
          KEY_CONTINUECONVERSATION_TOPICINFOFILE='mantella_topicinfofile', ACTION_RELOADCONVERSATION='mantella_reload_conversation',
          KEY_ENDCONVERSATION_TIMESTAMP='mantella_end_timestamp', KEY_REPLYTYPE_ENDCONVERSATION='mantella_end_conversation')
gm_space = {'logger': log, 'Thread': SyncThread, 'take_unfinished_talk': space.get('take_unfinished_talk'),
            'save_recovered_talks': space.get('save_recovered_talks'), 'comm_consts': comm, 'Any': object,
            'clear_voices': NS(after_stock_write=lambda *a: 1), 'FunctionManager': NS(any_action_requires_response=lambda a: False)}
exec(compile(ast.fix_missing_locations(ast.Module(body=[gm_class], type_ignores=[])), GM, 'exec'), gm_space)
GameStateManager = gm_space['GameStateManager']
gm_source = (BACKEND / GM).read_text(encoding='utf-8')
start = gm_source.split('def start_conversation', 1)[1].split('\n    def ', 1)[0]
check('start_conversation takes the leftover talks before the new talk is made',
      '__recover_unfinished_talk()' in start and start.index('__recover_unfinished_talk()') < start.index('Conversation('))
check('start_conversation saves talks still waiting from an earlier talk start',
      '__start_pending_recovery()' in start and start.index('__start_pending_recovery()') < start.index('__recover_unfinished_talk()'))


# --- helpers for the scenarios --------------------------------------------------------------------------------------
config = NS(conversation_summary_enabled=True)
player = NS(name='Dovahkiin', is_player_character=True, ref_id='000014', base_id='000007')
lydia = NS(name='Lydia', is_player_character=False, ref_id='0A2C94', base_id='0A2C8E', hub_base_id='0A2C8E')

def running_talk(folder, world='Dovahkiin123'):
    """A Conversation with a player line and Lydia's reply in its thread."""
    conv_log.game_path = folder
    npcs = Characters()
    npcs.add_or_update_character(player)
    npcs.add_or_update_character(lydia)
    thread = message_thread(config, 'prompt')
    thread.add_message(UserMessage(config, 'Hello Lydia.', player.name))
    reply = AssistantMessage(config)
    reply.add_sentence(NS(content=SentenceContent(lydia, 'I am sworn to carry your burdens.', SentenceTypeEnum.SPEECH)))
    thread.add_message(reply)
    talk = Conv.__new__(Conv)
    npcs.contains_multiple_npcs = lambda: False
    talk._Conversation__context = NS(npcs_in_conversation=npcs, world_id=world, config=config, game_days=12.5)
    talk._Conversation__messages = thread
    talk._Conversation__rememberer = Rememberer()
    talk._Conversation__conversation_type = object()
    talk._Conversation__has_already_ended = False
    talk._Conversation__journal_started = '2026-12-02T10:00:00+00:00'
    talk._Conversation__first_reply_finished = False
    return talk

class FakeTalk:
    """The new talk as continue_conversation and end_conversation see it. script: (reply type, whether this request
    took the empty end of an NPC reply, which sets first_reply_finished as Conversation.retrieve_sentence_from_queue does)."""
    def __init__(self, script):
        self.script, self.ended, self.first_reply_finished = list(script), False, False
        self.context = NS()
    def resume_after_interrupting_action(self): return False
    def continue_conversation(self):
        reply_type, reply_ended = self.script.pop(0)
        self.first_reply_finished = self.first_reply_finished or reply_ended
        sentence = NS(error_message=None, actions=[]) if reply_type == comm.KEY_REPLYTYPE_NPCTALK else None
        return reply_type, sentence
    def end(self, end_timestamp=None): self.ended = True

def manager(folder, rememberer, talk=None):
    gm = GameStateManager.__new__(GameStateManager)
    attrs = {'__recovery_checked': False, '__pending_recovery': [], '__game': NS(conversation_folder_path=folder,
             prepare_sentence_for_game=lambda *a: None), '__rememberer': rememberer, '__config': config, '__talk': talk,
             '__should_reload': False, '__update_context': lambda json: None, '__first_line': True,
             'sentence_to_json': lambda sentence, topic: {}, '__dual_input': False, '_stop_dual_input_session': lambda: None}
    for name, value in attrs.items():
        setattr(gm, '_GameStateManager' + name if name.startswith('__') else name, value)
    return gm

def recover(gm):
    """The first talk start after a launch, then the end of its first reply."""
    gm._GameStateManager__recover_unfinished_talk()
    gm._GameStateManager__start_pending_recovery()

def leftover(folder, world='Dovahkiin123', make_world=True, name='unfinished_talk.json', started='2026-12-02T09:00:00+00:00', **changes):
    journal = {'world_id': world, 'player': 'Dovahkiin',
               'npcs': [{'name': 'Lydia', 'ref_id': '0A2C94', 'base_id': '0A2C8E'}],
               'messages': [{'role': 'user', 'speaker': 'Dovahkiin', 'text': 'Follow me.'},
                            {'role': 'assistant', 'speaker': 'Lydia', 'text': 'Lead the way, my Thane.'},
                            {'role': 'user', 'speaker': 'Dovahkiin', 'text': 'We go to Bleak Falls.'},
                            {'role': 'assistant', 'speaker': 'Lydia', 'text': 'I will be right behind you.'}],
               'started': started}
    journal.update(changes)
    if make_world:
        os.makedirs(os.path.join(folder, world), exist_ok=True)
    Path(folder, name).write_text(json.dumps(journal), encoding='utf-8')
    return journal

folders = []
def new_folder():
    folders.append(tempfile.mkdtemp(prefix='recovery-test-'))
    return folders[-1]

def recovering(folder):
    return Path(folder, 'unfinished_talk.recovering.json')

def archived(folder):
    path = Path(folder, 'unfinished_talk.archive.json')
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []


try:
    # 1. the journal is written when a message is added, and removed once the talk is saved
    folder = new_folder()
    talk = running_talk(folder)
    talk._Conversation__write_journal()
    path = Path(folder, 'unfinished_talk.json')
    check('journal written after a message', path.exists())
    data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    check('journal keys', set(data) >= {'world_id', 'player', 'npcs', 'messages', 'started'}, sorted(data))
    check('journal world and player', data.get('world_id') == 'Dovahkiin123' and data.get('player') == 'Dovahkiin', data)
    check('journal npcs', data.get('npcs') == [{'name': 'Lydia', 'ref_id': '0A2C94', 'base_id': '0A2C8E'}], data.get('npcs'))
    check('journal messages (no system prompt)', data.get('messages') == [
        {'role': 'user', 'speaker': 'Dovahkiin', 'text': 'Hello Lydia.', 'said': 'Hello Lydia.', 'events': [], 'group': False},
        {'role': 'assistant', 'speaker': 'Lydia', 'text': 'I am sworn to carry your burdens.'}], data.get('messages'))
    check('journal started kept', data.get('started') == '2026-12-02T10:00:00+00:00', data.get('started'))
    check('no temporary files left', sorted(os.listdir(folder)) == ['Dovahkiin123', 'unfinished_talk.json'], os.listdir(folder))
    talk._Conversation__messages.add_message(UserMessage(config, 'Lets go.', player.name))
    talk._Conversation__write_journal()
    data = json.loads(path.read_text(encoding='utf-8'))
    check('journal rewritten with the next message', len(data['messages']) == 3 and data['messages'][-1]['text'] == 'Lets go.', data['messages'])
    talk._Conversation__save_conversation(is_reload=False)
    check('talk saved through the rememberer', len(talk._Conversation__rememberer.calls) == 1)
    check('journal removed after the save', not path.exists(), os.listdir(folder))
    talk._Conversation__has_already_ended = True
    talk._Conversation__write_journal()
    check('an ended talk writes no journal', not path.exists())

    # the journal is written once per finished NPC reply (its empty end), not after every sentence
    folder = new_folder()
    talk = running_talk(folder)
    def said(text, system=False):
        return NS(speaker=lydia, text=text, is_system_generated_sentence=system,
                  content=SentenceContent(lydia, text, SentenceTypeEnum.SPEECH, system))
    queue = [said('As you wish.'), said('I will follow.'), said('', system=True)]
    talk._Conversation__sentences = NS(get_next_sentence=lambda: queue.pop(0) if queue else None)
    talk._Conversation__reply_sentence_counts, talk._Conversation__busy_cap_on = {}, True
    talk._Conversation__messages.add_message(UserMessage(config, 'Follow me.', player.name))
    talk.retrieve_sentence_from_queue()
    talk.retrieve_sentence_from_queue()
    check('no journal while the reply is still coming', not Path(folder, 'unfinished_talk.json').exists())
    check('reply not finished yet', talk._Conversation__first_reply_finished is False)
    talk.retrieve_sentence_from_queue()
    check('the empty end of the reply marks the first reply finished', talk._Conversation__first_reply_finished is True)
    data = json.loads(Path(folder, 'unfinished_talk.json').read_text(encoding='utf-8')) if Path(folder, 'unfinished_talk.json').exists() else {}
    check('journal written when the reply is finished', data.get('messages', [{}])[-1].get('text') == 'As you wish. I will follow.', data)

    # a save that fails keeps the journal for the next launch
    folder = new_folder()
    talk = running_talk(folder)
    talk._Conversation__rememberer = Rememberer(fail=True)
    talk._Conversation__write_journal()
    try:
        talk._Conversation__save_conversation(is_reload=False)
    except RuntimeError:
        pass
    check('failed save keeps the journal', Path(folder, 'unfinished_talk.json').exists())

    # a talk that ends while the summary service is out is kept for the next launch, not forgotten
    folder = new_folder()
    talk = running_talk(folder)
    talk._Conversation__write_journal()
    talk._Conversation__rememberer = Rememberer(unsaved=['Lydia'])
    logged.clear()
    talk._Conversation__save_conversation(is_reload=False, end_timestamp=12.75)
    kept = json.loads(recovering(folder).read_text(encoding='utf-8')) if recovering(folder).exists() else []
    check('failed summary: the talk moves to the recovering file', len(kept) == 1 and not Path(folder, 'unfinished_talk.json').exists(), os.listdir(folder))
    check('failed summary: the whole talk and its time are kept', kept and [m['text'] for m in kept[0]['messages']] ==
          ['Hello Lydia.', 'I am sworn to carry your burdens.'] and kept[0]['game_days'] == 12.75, kept)
    check('failed summary: logged', any(level >= logging.ERROR and 'Lydia' in text for level, text in logged), logged)
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('failed summary: saved at the next launch, then gone', len(rememberer.calls) == 1 and 'Hello Lydia.' in rememberer.client.transcripts[0]
          and not recovering(folder).exists(), rememberer.calls)

    # a group talk: only the NPCs whose summary failed are kept (the others would remember it twice)
    folder = new_folder()
    talk = running_talk(folder)
    uthgerd = NS(name='Uthgerd', is_player_character=False, ref_id='01A6B4', base_id='01414B', hub_base_id='01414B')
    talk._Conversation__context.npcs_in_conversation.add_or_update_character(uthgerd)
    talk._Conversation__rememberer = Rememberer(unsaved=['Uthgerd'])
    talk._Conversation__write_journal()
    talk._Conversation__save_conversation(is_reload=True)  # trimmed: the talk goes on
    talk._Conversation__messages.add_message(UserMessage(config, 'Second half.', player.name))
    talk._Conversation__save_conversation(is_reload=False)
    kept = json.loads(recovering(folder).read_text(encoding='utf-8')) if recovering(folder).exists() else []
    check('group: only the NPC whose summary failed is kept', [[n['name'] for n in t['npcs']] for t in kept] == [['Uthgerd'], ['Uthgerd']], kept)
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('two failed saves of one talk: both parts saved later', [c['names'] for c in rememberer.calls] == [['Uthgerd'], ['Uthgerd']], rememberer.calls)

    # a kept group talk comes back with the player's words apart from the events, so a whisper stays a whisper
    whisper = 'Whispered to Lydia; the others heard only that something was whispered.'
    folder = new_folder()
    talk = running_talk(folder)
    line = UserMessage(config, 'Meet me at night.', player.name)
    line.is_multi_npc_message = True
    line.add_event(['It is raining.'])
    line.add_event([whisper])
    talk._Conversation__messages.add_message(line)
    talk._Conversation__write_journal()
    talk._Conversation__rememberer = Rememberer(unsaved=['Lydia'])
    talk._Conversation__save_conversation(is_reload=False)
    kept = space['take_unfinished_talk'](folder)[0]
    rebuilt = space['rebuild_talk'](kept, config)[0][2]
    check('kept talk: the events are events again, with the whisper marker',
          getattr(rebuilt, '_UserMessage__ingame_events', None) == ['It is raining.', whisper], vars(rebuilt))
    check("kept talk: the text is the player's own words", rebuilt.text == 'Meet me at night.', rebuilt.text)
    check('kept talk: the line reads as in the first summary', rebuilt.get_formatted_content() == line.get_formatted_content(),
          rebuilt.get_formatted_content())
    check('kept talk: text still holds the whole line (read by older versions)', kept['messages'][2]['text'] == line.get_formatted_content())
    check('kept talk with the player: not radiant', kept.get('radiant') is False, kept.get('radiant'))

    # a kept talk between NPCs only is saved as radiant again (no minimum length)
    for kind, expected in ((radiant(), True), (object(), False)):
        folder = new_folder()
        talk = running_talk(folder)
        talk._Conversation__conversation_type = kind
        talk._Conversation__write_journal()
        rememberer = Rememberer()
        recover(manager(folder, rememberer))
        check(f'cut-off talk: radiant {expected} kept', [c['is_radiant'] for c in rememberer.calls] == [expected], rememberer.calls)
        folder = new_folder()
        talk = running_talk(folder)
        talk._Conversation__conversation_type = kind
        talk._Conversation__write_journal()
        talk._Conversation__rememberer = Rememberer(unsaved=['Lydia'])
        talk._Conversation__save_conversation(is_reload=False)
        rememberer = Rememberer()
        recover(manager(folder, rememberer))
        check(f'failed summary: radiant {expected} kept', [c['is_radiant'] for c in rememberer.calls] == [expected], rememberer.calls)

    # a file from an earlier version has none of these fields: loaded as before
    folder = new_folder()
    old = leftover(folder)
    rebuilt = space['rebuild_talk'](old, config)[0]
    check('older file: the lines as they were', [m.get_formatted_content() for m in rebuilt.items[:-1]] == [m['text'] for m in old['messages']])
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('older file: saved, not radiant', [c['is_radiant'] for c in rememberer.calls] == [False], rememberer.calls)

    # the kept talk cannot be written: the journal stays instead
    folder = new_folder()
    talk = running_talk(folder)
    talk._Conversation__write_journal()
    talk._Conversation__rememberer = Rememberer(unsaved=['Lydia'])
    real_write = space['_write_json_file']
    def full_disk(*args): raise OSError('disk full')
    space['_write_json_file'] = full_disk
    talk._Conversation__save_conversation(is_reload=False)
    space['_write_json_file'] = real_write
    check('kept talk cannot be written: unfinished_talk.json stays', Path(folder, 'unfinished_talk.json').exists() and not recovering(folder).exists())

    # a talk with no conversation folder (game path unknown) writes nothing and does not raise
    talk = running_talk('')
    talk._Conversation__write_journal()
    check('no conversation folder: nothing written', not Path('unfinished_talk.json').exists())

    # 2. a leftover journal is summarised once, through the same save path, then removed
    folder = new_folder()
    leftover(folder, game_days=40.25)
    rememberer = Rememberer()
    gm = manager(folder, rememberer)
    SyncThread.started.clear()
    conv_log.saved.clear()
    recover(gm)
    check('leftover talk summarised once', len(rememberer.calls) == 1, rememberer.calls)
    check('summary ran in a background thread', SyncThread.started == [True], SyncThread.started)
    call = rememberer.calls[0] if rememberer.calls else {}
    check('summarised for its NPCs and world', call.get('names') == ['Lydia'] and call.get('world_id') == 'Dovahkiin123', call)
    check('player kept', call.get('player') == 'Dovahkiin', call)
    check('every NPC heard the whole talk', call.get('joins') == [('join', 'Lydia', 0)], call.get('joins'))
    check('saved as a finished talk for its NPCs that does not reset the new talk', call.get('departed') is True and call.get('is_reload') is True, call)
    check('game time of the talk kept', call.get('end_timestamp') == 40.25, call)
    check('conversation log written for each NPC', conv_log.saved == [('Lydia', 'Dovahkiin123')], conv_log.saved)
    transcript = rememberer.client.transcripts[0] if rememberer.client.transcripts else ''
    check('summary client got the talk', 'Follow me.' in transcript and 'I will be right behind you.' in transcript, transcript)
    check('summary told the talk was cut off', transcript.rstrip().endswith('*The conversation was cut off.*'), transcript)
    check('leftover journal and recovering file removed after the save', sorted(os.listdir(folder)) == ['Dovahkiin123'], os.listdir(folder))
    leftover(folder)
    recover(gm)
    check('only the first talk start after launch looks', len(rememberer.calls) == 1, len(rememberer.calls))

    # somebody who joined late is saved with the talk from there on, also after a failed save or a crash
    hulda = NS(name='Hulda', is_player_character=False, ref_id='01A66E', base_id='013BA1', hub_base_id='013BA1')
    def said_by(npc, text):
        reply = AssistantMessage(config)
        reply.add_sentence(NS(content=SentenceContent(npc, text, SentenceTypeEnum.SPEECH)))
        return reply
    def late_talk(folder):
        talk = running_talk(folder)
        thread = talk._Conversation__messages
        thread.items.insert(1, UserMessage(config, 'Hello Lydia.', player.name, True))  # the automatic greeting: never in the journal
        thread.add_message(UserMessage(config, '', player.name))  # no words, no events: left out too
        talk._Conversation__context.npcs_in_conversation.add_or_update_character(hulda, len(thread))
        thread.add_message(UserMessage(config, 'Good day, Hulda.', player.name))
        thread.add_message(said_by(hulda, 'Good day.'))
        return talk
    folder = new_folder()
    talk = late_talk(folder)
    talk._Conversation__write_journal()
    data = json.loads(Path(folder, 'unfinished_talk.json').read_text(encoding='utf-8'))
    check('running journal: the line a late NPC joined at', [n.get('joined') for n in data['npcs']] == [None, 2]
          and data['messages'][2]['text'] == 'Good day, Hulda.', data)
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('crash: the late NPC heard the talk from there on', rememberer.calls[0]['joins'] == [('join', 'Lydia', 0), ('join', 'Hulda', 2)],
          rememberer.calls[0]['joins'])
    folder = new_folder()
    talk = late_talk(folder)
    talk._Conversation__rememberer = Rememberer(unsaved=('Hulda',))
    talk._Conversation__write_journal()
    talk._Conversation__save_conversation(is_reload=False)
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('failed save: the same for the kept talk', rememberer.calls[0]['joins'] == [('join', 'Hulda', 2)], rememberer.calls[0]['joins'])
    for joined, expected in ((None, 0), ('2', 0), (True, 0), (-3, 0), (99, 4), (4, 4)):
        check(f'joined {joined!r} in the file: line {expected}', space['_joined_at']({'joined': joined}, 4) == expected)

    # the thread loses messages (the greeting when a group forms, most of it at a trim): the join points go along
    talk = late_talk(new_folder())
    npcs, thread = talk._Conversation__context.npcs_in_conversation, talk._Conversation__messages
    def join_points(talk):
        points = talk._Conversation__participation_points()
        return lambda: (talk._Conversation__move_participation(points), talk._Conversation__context.npcs_in_conversation._Characters__participation_log)[1]
    moved = join_points(talk)
    thread.items = [m for m in thread.items if not m.is_system_generated_message or isinstance(m, SystemMessage)]
    log_after = moved()
    check('greeting gone: the late NPC still joined just before the line said to them',
          thread[dict((n, i) for _, n, i in log_after)['Hulda']].text == 'Good day, Hulda.' and log_after[0] == ('join', 'Lydia', 1), log_after)
    talk = late_talk(new_folder())
    thread = talk._Conversation__messages
    thread.add_message(ToolMessage())
    moved = join_points(talk)
    thread.items = [SystemMessage()] + thread.items[-2:]
    check('a trim past the join: they heard all that is left', moved() == [('join', 'Lydia', 1), ('join', 'Hulda', 1)], moved())

    # stock summaries switched off: the memory extensions still get the talk, the stock summary is told it is off
    folder = new_folder()
    leftover(folder)
    rememberer = Rememberer()
    config.conversation_summary_enabled = False
    recover(manager(folder, rememberer))
    config.conversation_summary_enabled = True
    check('summaries off: stock summary flag off', rememberer.calls and rememberer.calls[0]['stock_summary'] is False, rememberer.calls)

    # no leftover: nothing happens
    folder = new_folder()
    rememberer = Rememberer()
    SyncThread.started.clear()
    recover(manager(folder, rememberer))
    check('no journal: no summary, no thread', not rememberer.calls and not SyncThread.started)

    # 3. the replay waits for the new talk's first NPC reply to finish (Automatic Greeting on: the NPC speaks first)
    NPC, PLAYER = comm.KEY_REPLYTYPE_NPCTALK, comm.KEY_REPLYTYPE_PLAYERTALK
    folder = new_folder()
    leftover(folder)
    rememberer = Rememberer()
    SyncThread.started.clear()
    new_talk = FakeTalk([(NPC, False), (NPC, False), (PLAYER, True)])
    gm = manager(folder, rememberer, new_talk)
    gm._GameStateManager__recover_unfinished_talk()
    check('talk start: leftover taken, nothing saved yet', not rememberer.calls and not SyncThread.started)
    check('talk start: leftover moved to the recovering file', recovering(folder).exists() and not Path(folder, 'unfinished_talk.json').exists(),
          os.listdir(folder))
    gm.continue_conversation({})
    gm.continue_conversation({})
    check('greeting on: while the first reply plays, not started', not rememberer.calls and not SyncThread.started)
    gm.continue_conversation({})
    check('greeting on: first reply finished, replay started once', len(rememberer.calls) == 1 and SyncThread.started == [True],
          (rememberer.calls, SyncThread.started))
    check('replay done: recovering file gone', not recovering(folder).exists())
    gm._GameStateManager__start_pending_recovery()
    check('replay not started twice', len(rememberer.calls) == 1)

    # Automatic Greeting off: the talk opens on the player's turn, with no NPC reply yet
    folder = new_folder()
    leftover(folder)
    rememberer = Rememberer()
    new_talk = FakeTalk([(PLAYER, False), (NPC, False), (NPC, False), (PLAYER, True)])
    gm = manager(folder, rememberer, new_talk)
    gm._GameStateManager__recover_unfinished_talk()
    gm.continue_conversation({})
    check("greeting off: the player's first turn does not start the replay", not rememberer.calls)
    gm.continue_conversation({})
    gm.continue_conversation({})
    check('greeting off: still not started while the first reply plays', not rememberer.calls)
    gm.continue_conversation({})
    check('greeting off: started once the first NPC reply is over', len(rememberer.calls) == 1, rememberer.calls)

    # the files cannot be read at all: the talk still starts, a warning is logged
    folder = new_folder()
    leftover(folder)
    logged.clear()
    gm = manager(folder, Rememberer())
    real_take = gm_space['take_unfinished_talk']
    def broken_take(folder): raise PermissionError('access denied')
    gm_space['take_unfinished_talk'] = broken_take
    try:
        gm._GameStateManager__recover_unfinished_talk()
        survived = True
    except Exception as e:
        survived = e
    gm_space['take_unfinished_talk'] = real_take
    check('take fails: the talk start goes on', survived is True and gm._GameStateManager__pending_recovery == [], survived)
    check('take fails: warning logged', any(level == logging.WARNING and 'access denied' in text for level, text in logged), logged)

    # a talk that ends before its first reply finishes starts the replay at its end
    folder = new_folder()
    leftover(folder)
    rememberer = Rememberer()
    new_talk = FakeTalk([])
    gm = manager(folder, rememberer, new_talk)
    gm._GameStateManager__recover_unfinished_talk()
    check('talk start, then ended: nothing saved before the end', not rememberer.calls)
    gm.end_conversation({})
    check('talk ended: replay started', len(rememberer.calls) == 1 and new_talk.ended, rememberer.calls)

    # 4. a crash or exit during the replay: the recovering file stays and is replayed once at the next launch
    folder = new_folder()
    leftover(folder)
    rememberer = Rememberer()
    manager(folder, rememberer)._GameStateManager__recover_unfinished_talk()  # taken; the game closes before the replay
    check('killed before the replay: talk kept in the recovering file', recovering(folder).exists() and not rememberer.calls)
    recover(manager(folder, rememberer))  # next launch
    check('next launch: replayed once', len(rememberer.calls) == 1, rememberer.calls)
    check('next launch: recovering file gone', not recovering(folder).exists())

    folder = new_folder()
    leftover(folder)
    logged.clear()
    recover(manager(folder, Rememberer(fail=True)))
    check('save raises: talk stays in the recovering file', recovering(folder).exists()
          and json.loads(recovering(folder).read_text(encoding='utf-8'))[0].get('npcs'), os.listdir(folder))
    check('save raises: error logged', any(level >= logging.ERROR for level, _ in logged), logged)
    check('save raises: not archived', not archived(folder))
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('after a failed save: replayed at the next launch, then gone', len(rememberer.calls) == 1 and not recovering(folder).exists())

    # the summary request gives nothing (a rate limit, an overloaded service): a failed save as well
    folder = new_folder()
    leftover(folder, npcs=[{'name': 'Lydia', 'ref_id': '0A2C94', 'base_id': '0A2C8E'}, {'name': 'Uthgerd', 'ref_id': '01A6B4', 'base_id': '01414B'}])
    logged.clear()
    recover(manager(folder, Rememberer(unsaved=['Uthgerd'])))
    kept = json.loads(recovering(folder).read_text(encoding='utf-8')) if recovering(folder).exists() else []
    check('failed summary of a cut-off talk: tried again for that NPC only', len(kept) == 1 and kept[0].get('tries') == 1
          and [n['name'] for n in kept[0]['npcs']] == ['Uthgerd'], kept)
    check('failed summary of a cut-off talk: not logged as saved', not any(text.startswith('Saved the talk') for _, text in logged), logged)
    for launch in range(space['RECOVERY_TRIES'] - 1):
        recover(manager(folder, Rememberer(unsaved=['Uthgerd'])))
    check('failed summary of a cut-off talk: archived after the last try', not recovering(folder).exists() and len(archived(folder)) == 1, os.listdir(folder))

    # a talk that ends unsaved while the cut-off talks are being saved is not lost
    folder = new_folder()
    leftover(folder)
    rememberer = Rememberer()
    ending = running_talk(folder)
    ending._Conversation__rememberer = Rememberer(unsaved=['Lydia'])
    save_cut_off = rememberer.save_conversation_state
    def ends_meanwhile(*args, **named):
        ending._Conversation__save_conversation(is_reload=False)
        return save_cut_off(*args, **named)
    rememberer.save_conversation_state = ends_meanwhile
    recover(manager(folder, rememberer))
    kept = json.loads(recovering(folder).read_text(encoding='utf-8')) if recovering(folder).exists() else []
    check('a talk kept during the recovery stays in the recovering file', [t['messages'][0]['text'] for t in kept] == ['Hello Lydia.'], kept)

    # a talk whose save keeps failing is archived after RECOVERY_TRIES launches, not tried forever
    folder = new_folder()
    leftover(folder)
    for launch in range(space['RECOVERY_TRIES'] - 1):
        recover(manager(folder, Rememberer(fail=True)))
    kept = json.loads(recovering(folder).read_text(encoding='utf-8')) if recovering(folder).exists() else []
    check('failing save: tries counted in the recovering file', len(kept) == 1
          and kept[0].get('tries') == space['RECOVERY_TRIES'] - 1 and not archived(folder), kept)
    rememberer = Rememberer(fail=True)
    recover(manager(folder, rememberer))
    entries = archived(folder)
    check('failing save: archived after the last try, recovering file gone', not recovering(folder).exists()
          and len(entries) == 1 and 'failed 3 times' in entries[0].get('reason', '') and entries[0]['talk'].get('npcs'), entries)
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('failing save: not tried again after it is archived', rememberer.calls == [], rememberer.calls)

    # a crash during the replay AND during the new talk: both talks are saved at the next launch
    folder = new_folder()
    leftover(folder, started='2026-12-02T08:00:00+00:00')
    manager(folder, Rememberer())._GameStateManager__recover_unfinished_talk()
    leftover(folder, started='2026-12-02T09:30:00+00:00', messages=[{'role': 'user', 'speaker': 'Dovahkiin', 'text': 'Second talk.'}])
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('two cut-off talks: both saved once', len(rememberer.calls) == 2 and 'Second talk.' in rememberer.client.transcripts[1],
          rememberer.client.transcripts)
    check('two cut-off talks: files gone', sorted(os.listdir(folder)) == ['Dovahkiin123'], os.listdir(folder))

    # the same talk in both files (a crash between writing the recovering file and removing the journal): saved once
    folder = new_folder()
    leftover(folder)
    same = json.loads(Path(folder, 'unfinished_talk.json').read_text(encoding='utf-8'))
    recovering(folder).write_text(json.dumps([same]), encoding='utf-8')
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('same talk in both files: saved once', len(rememberer.calls) == 1, len(rememberer.calls))

    # 5. a journal whose world folder is gone is archived, not summarised
    folder = new_folder()
    leftover(folder, world='GoneWorld', make_world=False)
    rememberer = Rememberer()
    logged.clear()
    recover(manager(folder, rememberer))
    check('world gone: not summarised', not rememberer.calls)
    check('world gone: journal moved to the archive', not Path(folder, 'unfinished_talk.json').exists() and not recovering(folder).exists()
          and archived(folder)[-1].get('talk', {}).get('world_id') == 'GoneWorld', archived(folder))
    check('world gone: logged', any(level >= logging.WARNING and 'GoneWorld' in text for level, text in logged), logged)

    # a world id that is not a plain folder name is archived too
    folder = new_folder()
    leftover(folder, world='..', make_world=False)
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('odd world id: archived, not summarised', not rememberer.calls and len(archived(folder)) == 1)

    # 6. a broken JSON journal is archived and logged
    folder = new_folder()
    Path(folder, 'unfinished_talk.json').write_text('{"world_id": "Dovah', encoding='utf-8')
    rememberer = Rememberer()
    logged.clear()
    recover(manager(folder, rememberer))
    check('broken JSON: not summarised', not rememberer.calls)
    check('broken JSON: moved to the archive', not Path(folder, 'unfinished_talk.json').exists()
          and archived(folder)[-1].get('text') == '{"world_id": "Dovah' and archived(folder)[-1].get('file') == 'unfinished_talk.json',
          archived(folder))
    check('broken JSON: logged', any(level >= logging.WARNING and 'unfinished_talk' in text for level, text in logged), logged)

    # a broken recovering file is archived the same way
    folder = new_folder()
    recovering(folder).write_text('[{"world', encoding='utf-8')
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('broken recovering file: archived, not summarised', not rememberer.calls and not recovering(folder).exists()
          and len(archived(folder)) == 1)

    # JSON that is not a talk (no NPCs) is archived as well
    folder = new_folder()
    leftover(folder, npcs=[])
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('talk without NPCs: archived, not summarised', not rememberer.calls and len(archived(folder)) == 1)

    # an NPC entry that is not an object: archived (and the duplicate check does not trip on it)
    folder = new_folder()
    leftover(folder, npcs=['Lydia'])
    rememberer = Rememberer()
    recover(manager(folder, rememberer))
    check('NPC entry not an object: archived, not summarised', not rememberer.calls and len(archived(folder)) == 1, archived(folder))
    check('duplicate key tolerates odd NPC entries', space['_talk_key']({'world_id': 'w', 'npcs': ['Lydia', None, {'name': 'Faendal'}]})
          == ('w', None, ('Lydia', 'None', 'Faendal')))

    # the archive keeps every archived talk, newest last, at most 20; an older single-talk archive is kept
    folder = new_folder()
    Path(folder, 'unfinished_talk.archive.json').write_text(json.dumps({'world_id': 'Old'}), encoding='utf-8')
    leftover(folder, world='GoneA', make_world=False)
    recover(manager(folder, Rememberer()))
    entries = archived(folder)
    check('archive appends: older archive kept first', len(entries) == 2 and entries[0].get('talk') == {'world_id': 'Old'}
          and entries[1]['talk']['world_id'] == 'GoneA', entries)
    check('archive entry says why and when', 'GoneA' in entries[-1].get('reason', '') and entries[-1].get('archived'), entries[-1])
    for number in range(25):
        space['_archive_journal_data'](folder, {'world_id': f'W{number}'}, f'test {number}')
    entries = archived(folder)
    check('archive capped at 20, newest last', len(entries) == 20 and entries[-1]['talk']['world_id'] == 'W24'
          and entries[0]['talk']['world_id'] == 'W5', [e.get('talk') for e in entries])

    # the new talk's journal, written while the replay waits, is never touched by it
    folder = new_folder()
    leftover(folder)
    rememberer = Rememberer()
    gm = manager(folder, rememberer)
    gm._GameStateManager__recover_unfinished_talk()
    new_talk = running_talk(folder)
    new_talk._Conversation__write_journal()
    gm._GameStateManager__start_pending_recovery()
    check('new talk journal untouched by the recovery', Path(folder, 'unfinished_talk.json').exists()
          and json.loads(Path(folder, 'unfinished_talk.json').read_text(encoding='utf-8'))['messages'][0]['text'] == 'Hello Lydia.')
    check('recovered talk is the old one', rememberer.client.transcripts and 'Follow me.' in rememberer.client.transcripts[0])
finally:
    for folder in folders:
        shutil.rmtree(folder, ignore_errors=True)

print(f"\n{'ALL PASS' if not FAILS else str(len(FAILS)) + ' FAIL'}")
sys.exit(1 if FAILS else 0)
