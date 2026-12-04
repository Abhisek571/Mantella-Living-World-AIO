"""Offline tests: with the legacy microphone (not Dual Input) the microphone is closed once the player's words are in,
also when the wait was long enough that the game has to refresh its in-game events first. Before, that path returned
before stop_listening; the game then sent the text back (which skips the microphone branch), so the microphone stayed
open, the next turn never started listening again, and a test feeder that plays one file per listen hung the talk.
Conversation.process_player_input is taken out of conversation.py, so none of Mantella's imports are needed.
Run with a Python 3.11: test_mic_listen.py <repo Source/backend dir>"""
import ast, logging, sys, threading
from pathlib import Path
from types import SimpleNamespace as NS

BACKEND = Path(sys.argv[1]).resolve()
FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)

log = logging.getLogger('mic-listen-test')
REL = 'src/conversation/conversation.py'

def load_methods(names: set[str], extra: dict) -> type:
    tree = ast.parse((BACKEND / REL).read_text(encoding='utf-8'))
    source = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Conversation')
    methods = [n for n in source.body if isinstance(n, ast.FunctionDef) and n.name in names]
    for m in methods:
        m.decorator_list = []
    node = ast.ClassDef(name='Conversation', bases=[], keywords=[], body=methods, decorator_list=[])
    space = dict(extra)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), REL, 'exec'), space)
    return space['Conversation']


class FakeSTT:
    """Hands out one transcription; records start/stop calls in order."""
    def __init__(self, text):
        self.text, self.calls, self.running = text, [], False
    @property
    def is_listening(self): return self.running
    def start_listening(self, prompt=''): self.calls.append('start'); self.running = True
    def stop_listening(self): self.calls.append('stop'); self.running = False
    def get_latest_transcription(self, silence_timeout=0): self.calls.append('get'); return self.text


class FakeMessage:
    def __init__(self, config, text, name, is_system): self.text, self.events = text, []
    def add_event(self, events): self.events += events


fake_time = NS(now=1000.0)
time_module = NS(time=lambda: fake_time.now, sleep=lambda s: None)
Conv = load_methods({'process_player_input'}, {
    'logger': log, 'time': time_module, 'UserMessage': FakeMessage, 'utils': NS(clean_text=lambda t: t),
    'hear_player': lambda text, npcs, multiple, on: {'words': text, 'told': text, 'addressee': None, 'marker': '', 'hearing': None},
    'earshot_enabled': lambda config: True, '_publish_hearing': lambda result: None, 'goodbye_kind': lambda ejected, ended, multi: '',
    'capture_dual_input_once': None, 'dual_input_silence_timeout': None, 'Sentence': object,
})


def make_talk(stt, events_refresh_time):
    talk = Conv.__new__(Conv)
    player = NS(name='Dovah', is_player_character=True)
    npcs = NS(get_player_character=lambda: player, contains_multiple_npcs=lambda: False,
              get_non_player_characters=lambda: [NS(name='Lydia')])
    started = []
    attrs = {
        '__context': NS(npcs_in_conversation=npcs, config=NS()),
        '__dual_input': False, '__awaiting_player_input': True, '__generation_start_lock': threading.Lock(),
        '__stop_generation': lambda: None, '__sentences': NS(clear=lambda: None), '__mic_input': True,
        '__output_manager': NS(listen_requested=False, clear_listen_requested=lambda: None), '__stt': stt,
        '__allow_mic_input': True, '__get_mic_prompt': lambda: 'prompt',
        '__silence_auto_response_enabled': False, '__silence_auto_response_count': 0,
        '__silence_auto_response_max_count': 0, '__silence_auto_response_timeout': 0,
        '__silence_auto_response_message': '...', '__events_refresh_time': events_refresh_time,
        '__messages': NS(add_message=lambda m: None), '__get_player_voiceline': lambda p, t: None,
        '__does_dismiss_npc_from_conversation': lambda t: None, '__has_conversation_ended': lambda t: False,
        '__start_generating_npc_sentences': lambda: started.append(True), '__addressee': None,
        '__prepare_eject_npc_from_conversation': lambda n: None, 'initiate_end_sequence': lambda: None,
        'update_game_events': lambda m: m, '__request_image_when_useful': lambda text: None,
        '__add_whisper_reminder': lambda message, heard: None,  # (test_earshot.py)
        '__write_journal': lambda: None,  # the unfinished-talk file (test_recovery.py)
    }
    for name, value in attrs.items():
        setattr(talk, '_Conversation' + name if name.startswith('__') else name, value)
    return talk, started


# 1. the long wait: the game refreshes its events, so the text goes back to the game first
stt = FakeSTT('How much for a ride to Riften?')
talk, started = make_talk(stt, events_refresh_time=0)
text, refresh, _ = talk.process_player_input('')
check('long wait: the words are handed back for the events refresh', text == 'How much for a ride to Riften?' and refresh is True, (text, refresh))
check('long wait: the microphone is closed before the refresh', stt.calls == ['start', 'get', 'stop'] and not stt.running, stt.calls)
check('long wait: no reply started yet', started == [])

# 2. the game sends the text back with fresh events: no microphone use, the reply starts
stt.calls.clear()
text, refresh, _ = talk.process_player_input('How much for a ride to Riften?')
check('text sent back: the microphone is not touched', stt.calls == [], stt.calls)
check('text sent back: the reply starts', started == [True])

# 3. the next turn opens the microphone again (the hang: it stayed open, so start_listening was never called)
stt.calls.clear(); started.clear()
text, refresh, _ = talk.process_player_input('')
check('next turn: listening starts again', stt.calls[:1] == ['start'], stt.calls)

# 4. a quick answer: closed once, reply starts at once (unchanged behaviour)
stt = FakeSTT('Hello.')
talk, started = make_talk(stt, events_refresh_time=10_000)
text, refresh, _ = talk.process_player_input('')
check('quick answer: no refresh', refresh is False)
check('quick answer: start, get, stop, then the reply', stt.calls == ['start', 'get', 'stop'] and started == [True], (stt.calls, started))

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
