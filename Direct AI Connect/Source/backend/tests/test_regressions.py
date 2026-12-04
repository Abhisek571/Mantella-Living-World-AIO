"""Offline regression tests for single functions of the patched modules: re-summary files (summaries), the system
prompt count of the trim trigger (conversation._system_tokens) and local model addresses (utils.is_local_url). The
functions are taken out of the module source, so none of Mantella's imports are needed.
Run with a Python 3.11: test_regressions.py <repo Source/backend dir>"""
import ast, ipaddress, logging, os, sys, tempfile
from pathlib import Path
from urllib.parse import urlparse

BACKEND = Path(sys.argv[1])

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


def load(rel: str, names: set[str], extra: dict) -> dict:
    """Runs only the named top-level functions and assignments of a module."""
    tree = ast.parse((BACKEND / rel).read_text(encoding='utf-8'))
    keep = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in names)
            or (isinstance(n, ast.Assign) and any(getattr(t, 'id', None) in names for t in n.targets))
            or (isinstance(n, ast.AnnAssign) and getattr(n.target, 'id', None) in names)]
    space = dict(extra)
    exec(compile(ast.Module(body=keep, type_ignores=[]), rel, 'exec'), space)
    return space


warnings = []
class Collect(logging.Handler):
    def emit(self, record):
        warnings.append(record.getMessage())
log = logging.getLogger('regressions-test'); log.addHandler(Collect())

# DAC-1: a failed re-summary must not become the newest (and only read) summary file
sm = load('src/remember/summaries.py', {'_write_next_summary_file'}, {'os': os, 'logger': log})
write_next = sm['_write_next_summary_file']
with tempfile.TemporaryDirectory() as folder:
    latest = os.path.join(folder, 'Lydia_summary_3.txt')
    Path(latest).write_text('Old memories.', encoding='utf-8')
    for empty in ('', '   \n\n', None):
        warnings.clear()
        check(f'empty re-summary {empty!r}: no new file', write_next(latest, empty, 'Lydia') is None
              and sorted(os.listdir(folder)) == ['Lydia_summary_3.txt'], os.listdir(folder))
        check(f'empty re-summary {empty!r}: logged', any('kept the current summary file' in w for w in warnings), warnings)
    made = write_next(latest, 'Short version.\n\n', 'Lydia')
    check('re-summary written to the next number', made == os.path.join(folder, 'Lydia_summary_4.txt')
          and Path(made).read_text(encoding='utf-8') == 'Short version.\n\n', made)
    check('old file kept', Path(latest).read_text(encoding='utf-8') == 'Old memories.')
    under = os.path.join(folder, 'Jarl_Balgruuf_the_Greater_summary_9.txt')
    check('names with underscores still numbered', write_next(under, 'x', 'Jarl') == os.path.join(folder, 'Jarl_Balgruuf_the_Greater_summary_10.txt'))

# DAC-2: the system prompt is counted with the tokenizer (list path), not in characters (single Message path)
conv = load('src/conversation/conversation.py', {'_system_tokens'}, {})
class Msg:
    def __init__(self, text): self.text = text
class FakeClient:
    """Like ClientBase.get_count_tokens: a list is tokenized (here 1 token per 4 characters), one Message is len(text)."""
    def get_count_tokens(self, messages):
        if isinstance(messages, list):
            return sum(len(m.text) // 4 + 4 for m in messages) + 2
        return len(messages.text) + 4
system = Msg('x' * 40000)
counted = conv['_system_tokens'](FakeClient(), [system, Msg('Hello')])
check('system prompt counted in tokens', counted == 10006, counted)
check('empty thread: 0', conv['_system_tokens'](FakeClient(), []) == 0)
class Broken:
    def get_count_tokens(self, messages): raise RuntimeError('no tokenizer')
check('counting error: 0', conv['_system_tokens'](Broken(), [system]) == 0)

# DAC-5: local model servers are local; public hosts are not
ut = load('src/utils.py', {'is_local_url'}, {'urlparse': urlparse, 'ipaddress': ipaddress})
is_local = ut['is_local_url']
for url in ('http://localhost:1234/v1', 'http://LOCALHOST:11434/v1', 'http://127.0.0.1:5001/v1', 'http://[::1]:8080/v1',
            'http://192.168.1.20:5000/v1', 'http://10.0.0.5/v1', 'http://172.16.0.2/v1', 'http://172.31.255.1/v1',
            'http://169.254.1.1/v1', 'http://ollama.localhost:11434/v1'):
    check(f'local: {url}', is_local(url))
for url in ('https://openrouter.ai/api/v1', 'https://api.anthropic.com', 'http://172.217.0.1/v1', 'http://172.32.0.1/v1',
            'http://8.8.8.8/v1', 'https://localhost.evil.example/v1', 'https://10.evil.example/v1', 'not a url', ''):
    check(f'not local: {url!r}', not is_local(url))

def load_methods(rel: str, cls: str, names: set[str], extra: dict) -> type:
    """Builds a class of the same name holding only the named methods (so self.__x is mangled as in the module),
    without their decorators."""
    tree = ast.parse((BACKEND / rel).read_text(encoding='utf-8'))
    source = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    methods = [n for n in source.body if isinstance(n, ast.FunctionDef) and n.name in names]
    for m in methods:
        m.decorator_list = []
    node = ast.ClassDef(name=cls, bases=[], keywords=[], body=methods, decorator_list=[])
    space = dict(extra)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), rel, 'exec'), space)
    return space[cls]

class Registry:
    """src.extensions.registry(): every hook is installed; records the ctx each one gets."""
    def __init__(self): self.ctx = []
    def has(self, hook): return True
    def filter(self, hook, value, ctx): self.ctx.append((hook, ctx)); return value
    def collect(self, hook, ctx): self.ctx.append((hook, ctx)); return [True]
REG = Registry()
sys.modules['src'] = type(sys)('src'); sys.modules['src'].__path__ = []
sys.modules['src.extensions'] = type(sys)('src.extensions'); sys.modules['src.extensions'].registry = lambda: REG
sys.modules['src'].extensions = sys.modules['src.extensions']
from types import SimpleNamespace as NS

# T-5: the dialogue_events hook is told which events go on the talk's first message (stored menu dialogue) and which
# were added during the talk (a typed event shaped like dialogue must not be summarized into memory at once)
Conv = load_methods('src/conversation/conversation.py', 'Conversation', {'update_game_events', '__extension_dialogue_events'}, {'logger': log, 'UserMessage': object})
class Events:
    def __init__(self): self.pending = []
    def get_context_ingame_events(self): return list(self.pending)
    def clear_context_ingame_events(self): self.pending = []
class Message:
    def __init__(self): self.events = []
    def add_event(self, events): self.events += events
    def count_ingame_events(self): return len(self.events)
    def get_ingame_events_text(self): return '\n'.join(self.events)
talk = Conv.__new__(Conv)
ctx_events = Events()
ctx_events.config = NS(max_count_events=20)
ctx_events.npcs_in_conversation = NS(get_player_character=lambda: NS(name='Dovah'), get_non_player_characters=lambda: [NS(name='Lydia')])
ctx_events.world_id, ctx_events.game_days = 'w', 1.0
talk._Conversation__context = ctx_events
talk._Conversation__output_manager = NS(discarded_character_name=None)
talk._Conversation__is_player_interrupting = False
talk._Conversation__first_events_sent = False
talk._Conversation__rememberer = None
check('the first events start as not sent', 'self.__first_events_sent: bool = False' in (BACKEND / 'src/conversation/conversation.py').read_text(encoding='utf-8'))
firsts = []
for text in ('Dovah: Hello. Lydia: Greetings.', 'Dovah: I typed this. Lydia: Sure.', 'Later event.'):
    ctx_events.pending = [text]
    REG.ctx.clear()
    talk.update_game_events(Message())
    firsts.append(REG.ctx[0][1].get('is_first') if REG.ctx and REG.ctx[0][0] == 'dialogue_events' else 'missing')
check('dialogue_events: is_first only on the first message', firsts == [True, False, False], firsts)

# T-12: an NPC who leaves a talk that goes on is saved as a finished talk for them (departed), not as a reload
Summ = load_methods('src/remember/summaries.py', 'Summaries', {'save_conversation_state'}, {'src_extensions': sys.modules['src.extensions'], 'Dict': dict, 'List': list,
                    'message_thread': object, 'Character': object, 'Characters': object})
summ = Summ.__new__(Summ)
summ._Summaries__client = None
def hook_ctx(**kw):
    REG.ctx.clear()
    summ.save_conversation_state(None, [], None, 'w', **kw)
    return REG.ctx[0][1]
left = hook_ctx(is_reload=True, departed=True)
check('departure: not a reload for the extension, marked departed', left['is_reload'] is False and left['departed'] is True, left)
trim = hook_ctx(is_reload=True)
check('trim mid-talk: still a reload, not departed', trim['is_reload'] is True and trim['departed'] is False, trim)
end = hook_ctx(is_reload=False)
check('end of talk: neither', end['is_reload'] is False and end['departed'] is False, end)
check('the extension gets an empty list for failed summaries, a new one per save',
      all(c['failed'] == [] for c in (left, trim, end)) and left['failed'] is not trim['failed'], end)
REG.collect = lambda hook, ctx: (ctx['failed'].append('Lydia'), [True])[1]
failed_names = summ.save_conversation_state(None, [], None, 'w')
REG.collect = lambda hook, ctx: [True]
check('the names an extension adds are returned; none for a saved talk', failed_names == ['Lydia'] and summ.save_conversation_state(None, [], None, 'w') == [], failed_names)
del REG.collect
# the stock summary: a request that gives nothing is a failed save, a talk too short for a summary is not
Stock = load_methods('src/remember/summaries.py', 'Summaries', {'save_conversation_state', '__create_new_conversation_summary'},
                     {'src_extensions': NS(registry=lambda: NS(has=lambda hook: False)), 'Dict': dict, 'List': list, 'message_thread': object,
                      'Character': object, 'Characters': object, 'CharacterSummaryParameters': object, 'GameEnum': NS(FALLOUT4='fo4'),
                      'logger': log, 'time': None, 'MIN_TEXT_LENGTH': 5})
def stock_save(answer, lines):
    stock, saved = Stock.__new__(Stock), []
    thread = type('T', (), {'__len__': lambda self: lines, 'get_talk_only': lambda self: [], 'transform_to_dict_representation': lambda self, talk: 'x' * lines * 10})()
    for name, value in {'__config': NS(game=NS(base_game='sse'), memory_prompt_datetime_prefix=False), '__memory_prompt': '', '__language_name': 'en',
                        '__append_new_conversation_summary': lambda *a: saved.append(a[:2]), '__client': None}.items():
        setattr(stock, '_Summaries' + name, value)
    stock.get_prompt_text = lambda *a: ''
    stock.get_threads_for_summarization = lambda *a: {'Lydia': NS(messages=thread, characters=[])}
    stock.group_shared_threads = lambda threads: [['Lydia']]
    stock.summarize_conversation = lambda said, prompt: answer
    return stock.save_conversation_state(None, [NS(name='Lydia', ref_id='1')], NS(get_player_name=lambda: 'Dovah'), 'w'), saved
check('stock summary: a failed request is reported, nothing written', stock_save('', 10) == (['Lydia'], []), stock_save('', 10))
check('stock summary: saved', stock_save('They met.', 10) == ([], [('They met.', 'Lydia')]), stock_save('They met.', 10))
check('stock summary: too short to summarize is not a failure', stock_save('', 2) == ([], []), stock_save('', 2))
conv_src = (BACKEND / 'src/conversation/conversation.py').read_text(encoding='utf-8')
check('departures pass departed to the save', 'departed=departed_npcs is not None' in conv_src)

# B01: with Mantella's "Conversation summaries" off, the summarize extensions still run (an extension's own memory and
# its per-talk resets live there); only the stock summary is skipped
saved_logs = NS(save_conversation_log=lambda *a: None, game_path='')
store = load('src/conversation/conversation.py', {'store_talk'}, {'conversation_log': saved_logs})['store_talk']
Saver = load_methods('src/conversation/conversation.py', 'Conversation', {'__save_conversation'},
                     {'logger': log, 'conversation_log': saved_logs, 'radiant': type('radiant', (), {}), 'Character': object,
                      'store_talk': store, 'remove_journal': lambda folder: None})
saves = []
class Rememberer:
    def save_conversation_state(self, *args, **kw): saves.append((args, kw))
shares = [[('Lydia', 'Jenassa', '0001A2B3')]]
people = NS(get_non_player_characters=lambda: [NS(name='Lydia', ref_id='1')], get_pending_shares=lambda: list(shares[0]),
            clear_pending_shares=lambda: shares.__setitem__(0, []))
saver = Saver.__new__(Saver)
saver._Conversation__context = NS(npcs_in_conversation=people, config=NS(conversation_summary_enabled=False), world_id='w', game_days=2.0)
saver._Conversation__messages = NS(transform_to_openai_messages=lambda m: [], get_talk_only=lambda: [])
saver._Conversation__conversation_type = object()
saver._Conversation__rememberer = Rememberer()
saver._Conversation__save_conversation(False)
check('summaries off: the save still reaches the summarize extensions, marked as no stock summary',
      len(saves) == 1 and saves[0][1].get('stock_summary') is False, saves)
check('summaries off: the pending shares go to the extensions and are cleared',
      saves and saves[0][0][5] == [('Lydia', 'Jenassa', '0001A2B3')] and shares[0] == [], (saves, shares))
saves.clear()
saver._Conversation__context.config.conversation_summary_enabled = True
saver._Conversation__save_conversation(False)
check('summaries on: a normal save with the stock summary', len(saves) == 1 and saves[0][1].get('stock_summary') is True, saves)
saves.clear()
saver._Conversation__context.config.conversation_summary_enabled = False
saver._Conversation__save_conversation(True)
check('summaries off, a reload: still saved with the stock summary (as before)', len(saves) == 1 and saves[0][1].get('stock_summary') is True, saves)
unhandled = []
REG.collect = lambda hook, ctx: (unhandled.append(ctx), [False])[1]  # no extension took the save
try:
    summ.save_conversation_state(None, [], None, 'w', stock_summary=False)
    stopped = True
except Exception as e:  # the stock summary would have read the message threads
    stopped = e
finally:
    del REG.collect
check('summaries off and no extension took it: no stock summary', stopped is True and len(unhandled) == 1, stopped)

# live test 4: the talk's memory text is built before the game writes the new talk's counter, so after an older save is
# loaded the extension needs Mantella's own game time of that request to tell which memories the loaded save has
Summ2 = load_methods('src/remember/summaries.py', 'Summaries', {'get_prompt_text', 'note_game_days'}, {'src_extensions': sys.modules['src.extensions'], 'Character': object})
summ2 = Summ2.__new__(Summ2)
summ2._Summaries__get_latest_conversation_summary_file_path = lambda name, ref, world: ''
summ2._Summaries__read_summary_lines = lambda path, deduplicate=False: []
summ2._Summaries__game_days = None
summ2.note_game_days(3.25)
REG.ctx.clear()
summ2.get_prompt_text([NS(name='Gerdur', ref_id=1)], 'w')
mem_ctx = REG.ctx[0][1] if REG.ctx and REG.ctx[0][0] == 'memory_text' else {}
check('memory_text: the hook is given the game time of the request', mem_ctx.get('game_days') == 3.25, mem_ctx)
check('the conversation passes the game time of each update to the summaries', 'note_game_days' in conv_src and 'note(game_days)' in conv_src)

# B10: an event turn whose events did not resume the talk must not clear a real action's wait for its result (an
# Inventory action waiting for the game lost its follow-up reply when a World event turn came in between)
C = NS(KEY_REPLYTYPE='mantella_reply_type', KEY_REPLYTYPE_NPCACTION='mantella_npc_action',
       KEY_ACTOR_ACTIONS_REQUIRE_RESPONSE='mantella_actions_require_response')
route = load('src/http/routes/mantella_route.py', {'awaits_action_result'}, {'comm_consts': C, 'Any': object})
waits = route['awaits_action_result']
talk_reply = {C.KEY_REPLYTYPE: 'mantella_npc_talk'}
action_reply = lambda needs: {C.KEY_REPLYTYPE: C.KEY_REPLYTYPE_NPCACTION, C.KEY_REPLYTYPE_NPCACTION: {C.KEY_ACTOR_ACTIONS_REQUIRE_RESPONSE: needs}}
check('event turn: a real action still waiting keeps waiting', waits(True, talk_reply) is True)
check('event turn: no action waiting before, none now: cleared (as before)', waits(False, talk_reply) is False and waits(False, None) is False)
check('event turn: this reply sends an action that needs its result: it waits', waits(False, action_reply(True)) is True)
check('event turn: an action that needs no result: cleared', waits(False, action_reply(False)) is False)
route_src = (BACKEND / 'src/http/routes/mantella_route.py').read_text(encoding='utf-8')
check('the route keeps the earlier wait instead of always clearing it',
      'talk._Conversation__awaiting_action_result = awaits_action_result(was_awaiting, reply)' in route_src
      and 'talk._Conversation__awaiting_action_result = False' not in route_src)

# a group / radiant talk keeps the player's own reply limit (by either name), raised to 250 at least, in one key
cb = load('src/llm/client_base.py', {'GROUP_MIN_TOKENS', '_limit_value', 'token_limit', 'group_max_tokens'}, {})
group = cb['group_max_tokens']
check('group talk: max_completion_tokens 1000 stays 1000, with no second max_tokens',
      group({'max_completion_tokens': 1000}) == {'max_completion_tokens': 1000})
check('group talk: a low limit is raised to 250 in the key the player used', group({'max_completion_tokens': 100}) == {'max_completion_tokens': 250}
      and group({'max_tokens': 120}) == {'max_tokens': 250} and group({}) == {'max_tokens': 250})
check('group talk: both names set: each is raised to 250 at least (Anthropic (Native) sends the later one)',
      group({'max_tokens': 800, 'max_completion_tokens': 100}) == {'max_tokens': 800, 'max_completion_tokens': 250})
settings = {'extra_body': {'max_tokens': 100}}
check('group talk: a limit in extra_body is raised there, and the settings themselves are left as they were',
      group(dict(settings)) == {'extra_body': {'max_tokens': 250}} and settings == {'extra_body': {'max_tokens': 100}})
check('group talk: a whole-number float limit counts', group({'max_tokens': 500.0}) == {'max_tokens': 500} and cb['token_limit']({'max_tokens': 500.0}) == 500)

# Player2 goes through the local Player2 App: the port it writes to %APPDATA%\game.player2.client\api.port, else 4315
p2 = load('src/utils.py', {'PLAYER2_DEFAULT_PORT', 'player2_port_file', 'player2_port', 'player2_endpoint', 'is_player2_endpoint',
                           'resolve_service_endpoint', '_KNOWN_SERVICES', '_PLAYER2_NAMES', 'ANTHROPIC_ENDPOINT', 'ANTHROPIC_NATIVE_ENDPOINT'},
          {'os': os, 'Path': Path})
saved_appdata = os.environ.get('APPDATA')
with tempfile.TemporaryDirectory() as appdata:
    os.environ['APPDATA'] = appdata
    resolve = p2['resolve_service_endpoint']
    check('player2: app not running -> default port 4315', p2['player2_port']() is None and resolve('Player2') == 'http://127.0.0.1:4315/v1')
    port_file = Path(appdata) / 'game.player2.client' / 'api.port'
    port_file.parent.mkdir()
    port_file.write_text('4321\n', encoding='utf-8')
    check('player2: port read from api.port', resolve('Player2') == 'http://127.0.0.1:4321/v1' and resolve(' Player 2 ') == resolve('PLAYER2') == 'http://127.0.0.1:4321/v1')
    check('player2: the old web API address now means the local app too',
          resolve('https://api.player2.game/v1') == resolve('https://api.player2.game/v1/') == 'http://127.0.0.1:4321/v1')
    check('player2: recognised by is_player2_endpoint', p2['is_player2_endpoint']('http://127.0.0.1:4321/v1')
          and not p2['is_player2_endpoint']('http://127.0.0.1:5001/v1') and not p2['is_player2_endpoint']('https://openrouter.ai/api/v1'))
    for junk in ('', 'abc', '0', '70000', '-5'):
        port_file.write_text(junk, encoding='utf-8')
        check(f'player2: bad api.port {junk!r} -> 4315', resolve('Player2') == 'http://127.0.0.1:4315/v1')
    check('other services unchanged', resolve('OpenRouter') == 'https://openrouter.ai/api/v1' and resolve('koboldcpp') == 'http://127.0.0.1:5001/v1'
          and resolve('http://my.server/v1') == 'http://my.server/v1')
if saved_appdata is None:
    os.environ.pop('APPDATA', None)
else:
    os.environ['APPDATA'] = saved_appdata

# Player2 refuses (422) a message with null or missing content: the assistant turn that only called an action
p2m = load('src/llm/client_base.py', {'player2_messages'}, {})['player2_messages']
call = {'id': 'call_1', 'type': 'function', 'function': {'name': 'Follow', 'arguments': '{}'}}
history = [{'role': 'system', 'content': 'You are Lydia.'},
           {'role': 'user', 'content': [{'type': 'text', 'text': 'Follow me.'}]},
           {'role': 'assistant', 'content': None, 'tool_calls': [call]},
           {'role': 'assistant', 'tool_calls': [call]},
           {'role': 'tool', 'tool_call_id': 'call_1', 'content': 'done'},
           {'role': 'assistant', 'content': 'As you wish.'}]
fixed = p2m(history)
check('player2: null content becomes empty text, tool calls kept', fixed[2] == {'role': 'assistant', 'content': '', 'tool_calls': [call]}, fixed[2])
check('player2: missing content becomes empty text', fixed[3] == {'role': 'assistant', 'content': '', 'tool_calls': [call]}, fixed[3])
check('player2: other messages passed on unchanged', [fixed[i] is history[i] for i in (0, 1, 4, 5)] == [True] * 4)
check('player2: the history itself is not changed', history[2]['content'] is None and 'content' not in history[3])
check('player2: empty history', p2m([]) == [])

print('RESULT:' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
