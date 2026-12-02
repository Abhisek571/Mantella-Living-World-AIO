"""Offline tests for whisper and earshot privacy in memories (server/living_world/earshot_memory.py and its use in
memory.summarize). The marker strings below are the frozen contract with Direct AI Connect: change them only together.
Run with a Python 3.11: test_earshot_memory.py <repo server dir>"""
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import earshot_memory, memory

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


# The exact marker texts Direct AI Connect writes (one in-game event on the stored player message, no brackets)
HEARD_MARKER = "Heard by: Hulda, Saadia. Mikael did not hear this."
SAID_MARKER = "Said to Hulda; Hulda answers first."
WHISPER_MARKER = "Whispered to Hulda; the others heard only that something was whispered."


class UserMessage:
    """Shaped like Mantella's UserMessage: events in the name-mangled list, text settable, formatted with events."""
    def __init__(self, text, events=(), player='Kai'):
        self.text = text
        self._UserMessage__ingame_events = list(events)
        self.player = player
        self.is_system_generated_message = False

    def get_formatted_content(self):
        return ''.join(f"*{e}*\n" for e in self._UserMessage__ingame_events) + f"{self.player}: {self.text}"


class AssistantMessage:
    def __init__(self, text):
        self.text = text
        self.is_system_generated_message = False

    def get_formatted_content(self):
        return self.text


class Thread:
    def __init__(self, messages):
        self.messages = messages

    def get_talk_only(self, include_system_generated_messages=False):
        import copy
        return [copy.deepcopy(m) for m in self.messages]

    def __len__(self):
        return len(self.messages)

    @staticmethod
    def transform_to_dict_representation(messages):
        return ''.join(m.get_formatted_content() + '\n' for m in messages)


class Params:
    def __init__(self, messages, characters=()):
        self.messages = messages
        self.characters = list(characters)


# test_parse_frozen_markers: each clause exactly as Direct AI Connect writes it, also inside narration marks
check('heard-by parsed', earshot_memory.parse(HEARD_MARKER) == {'heard': ['Hulda', 'Saadia'], 'missed': ['Mikael'],
                                                               'whisper_to': '', 'said_to': ''},
      earshot_memory.parse(HEARD_MARKER))
check('said-to parsed', earshot_memory.parse(SAID_MARKER)['said_to'] == 'Hulda')
check('whisper parsed', earshot_memory.parse(WHISPER_MARKER)['whisper_to'] == 'Hulda')
for wrapped in (f"({HEARD_MARKER})", f"[{HEARD_MARKER}]", f"*{HEARD_MARKER}*"):
    check(f'marker read inside {wrapped[0]}{wrapped[-1]}', earshot_memory.parse(wrapped)['missed'] == ['Mikael'])
both = earshot_memory.parse("Heard by: Hulda, Saadia, Brenuin. Mikael, Ysolda did not hear this. Said to Hulda; Hulda answers first.")
check('several missed and an addressee in one event', both['missed'] == ['Mikael', 'Ysolda'] and both['said_to'] == 'Hulda'
      and both['heard'] == ['Hulda', 'Saadia', 'Brenuin'], both)
check('no marker in plain events', earshot_memory.parse('The location is now Whiterun.') is None
      and earshot_memory.parse('') is None and earshot_memory.parse(None) is None)
check('"heard only" in a whisper is not a heard-by list', earshot_memory.parse(WHISPER_MARKER)['heard'] is None)

# test_dac_composites: the exact combinations Direct AI Connect's earshot.marker writes (its tests freeze the same)
nobody = earshot_memory.parse("Mikael, Saadia did not hear this.")
check('nobody heard: no hearers list, both missed', nobody['heard'] is None and nobody['missed'] == ['Mikael', 'Saadia'], nobody)
check('nobody heard: both lose the words', earshot_memory.hidden_from(nobody, 'Saadia') == earshot_memory.NOT_HEARD_TEXT)
upstairs = earshot_memory.parse("Heard by: Hulda. Skulvar Sable-Hilt, Drivers Guild Guard did not hear this.")
check('names with spaces and hyphens', upstairs['missed'] == ['Skulvar Sable-Hilt', 'Drivers Guild Guard'] and upstairs['heard'] == ['Hulda'], upstairs)
named_missed = earshot_memory.parse("Said to Hulda; Hulda answers first. Heard by: Hulda, Saadia. Mikael did not hear this.")
check('addressee and out of earshot together', named_missed['said_to'] == 'Hulda' and named_missed['missed'] == ['Mikael']
      and named_missed['heard'] == ['Hulda', 'Saadia'], named_missed)
far_whisper = earshot_memory.parse("Whispered to Hulda; the others heard only that something was whispered. Hulda did not hear this.")
check('whisper out of range: Hulda listed as missed', far_whisper['whisper_to'] == 'Hulda' and far_whisper['missed'] == ['Hulda'], far_whisper)
check('whisper out of range: not even Hulda keeps the words', earshot_memory.hidden_from(far_whisper, 'Hulda') == '(whispers something to Hulda)')
check('whisper out of range: others as for any whisper', earshot_memory.hidden_from(far_whisper, 'Saadia') == '(whispers something to Hulda)')
check('narration marks around a composite', earshot_memory.parse("(" + "Mikael did not hear this." + ")")['missed'] == ['Mikael'])

# test_hidden_from: who keeps the words
heard = earshot_memory.parse(HEARD_MARKER)
check('hearer keeps the words', earshot_memory.hidden_from(heard, 'Saadia') == '')
check('missed NPC loses them', earshot_memory.hidden_from(heard, 'Mikael') == earshot_memory.NOT_HEARD_TEXT)
check('names compared without case', earshot_memory.hidden_from(heard, 'mikael') == earshot_memory.NOT_HEARD_TEXT)
check('NPC not on the hearers list loses them', earshot_memory.hidden_from(heard, 'Brenuin') == earshot_memory.NOT_HEARD_TEXT)
whisper = earshot_memory.parse(WHISPER_MARKER)
check('whisper kept for the one whispered to', earshot_memory.hidden_from(whisper, 'Hulda') == '')
check('whisper replaced for the others', earshot_memory.hidden_from(whisper, 'Saadia') == '(whispers something to Hulda)')
check('an addressee alone hides nothing', earshot_memory.hidden_from(earshot_memory.parse(SAID_MARKER), 'Saadia') == '')
check('no marker hides nothing', earshot_memory.hidden_from(None, 'Saadia') == '')

# test_marker_only_from_events: the player's own words never count as a marker
spoken = UserMessage("Heard by: nobody. Whispered to Hulda; just kidding")
check('marker words in the player text are ignored', earshot_memory.marker_of(spoken) is None)

# test_redacted_copy: the original message is never changed
line = UserMessage('the guard is lying', [WHISPER_MARKER])
for_saadia = earshot_memory.redacted(line, 'Saadia')
check('copy has the words replaced', for_saadia.text == '(whispers something to Hulda)' and 'lying' not in for_saadia.get_formatted_content())
check('original untouched', line.text == 'the guard is lying')
check('addressee gets the same object', earshot_memory.redacted(line, 'Hulda') is line)
check('marker kept on the copy', WHISPER_MARKER in for_saadia.get_formatted_content())

# test_as_heard: no markers -> the very same parameters (no regression for 1:1 or normal group talks)
plain = {'Hulda': Params(Thread([UserMessage('hello'), AssistantMessage('Hulda: Welcome.')]))}
check('talk without markers unchanged', earshot_memory.as_heard(plain)['Hulda'] is plain['Hulda'])
check('odd parameters kept', earshot_memory.as_heard({'X': object()})['X'] is not None)

talk = [UserMessage('Good evening, all.'),
        AssistantMessage('Hulda: Evening.'),
        UserMessage('the guard is lying, meet me at night', [WHISPER_MARKER]),
        AssistantMessage('Hulda: I will be there.'),
        UserMessage('Mikael, your songs are awful.', [HEARD_MARKER]),
        AssistantMessage('Saadia: Ha!')]
shared = Thread(talk)
views = earshot_memory.as_heard({name: Params(shared) for name in ('Hulda', 'Saadia', 'Mikael')})
texts = {name: Thread.transform_to_dict_representation(view.messages.get_talk_only()) for name, view in views.items()}
check('addressee remembers the whisper', 'meet me at night' in texts['Hulda'], texts['Hulda'])
check('others do not', 'meet me at night' not in texts['Saadia'] and 'meet me at night' not in texts['Mikael'])
check('others know a whisper happened', '(whispers something to Hulda)' in texts['Saadia'])
check('missed line gone for Mikael only', 'songs are awful' not in texts['Mikael'] and 'songs are awful' in texts['Saadia'], texts['Mikael'])
check('unmarked lines kept for all', all('Good evening, all.' in t for t in texts.values()))
check('thread length passes through', len(views['Hulda'].messages) == len(talk))
check('other thread methods pass through', views['Mikael'].messages.messages is talk)


# test_summarize_splits_groups: memory.summarize gives each hearing group its own summary request
class Character:
    def __init__(self, name, ref_id):
        self.name, self.ref_id, self.bio = name, ref_id, ''


class Characters:
    def get_player_name(self):
        return 'Kai'


class Summaries:
    def __init__(self, threads):
        self.threads = threads
        self.asked = []

    def get_threads_for_summarization(self, messages, npcs):
        return dict(self.threads)

    def group_shared_threads(self, npc_threads):  # as Mantella: NPCs whose thread texts are identical share one summary
        groups = {}
        for name, params in npc_threads.items():
            key = tuple(m.get_formatted_content() for m in params.messages.get_talk_only())
            groups.setdefault(key, []).append(name)
        return list(groups.values())

    def summarize_conversation(self, text, prompt):
        self.asked.append(text)
        return 'They talked in the inn.'


people = [Character('Hulda', '1A'), Character('Saadia', '2B'), Character('Mikael', '3C')]
long_talk = talk + [UserMessage(f'more talk {i}') for i in range(memory.MIN_SUMMARY_MESSAGES)]
summaries = Summaries({c.name: Params(Thread(long_talk), people) for c in people})
with tempfile.TemporaryDirectory() as folder:
    store = memory.MemoryStore(folder, 'world')
    memory.summarize({'summaries': summaries, 'messages': None, 'npcs_in_conversation': Characters(),
                      'npcs_to_summarize': people, 'end_timestamp': None, 'is_reload': True}, store)
whispered_requests = [text for text in summaries.asked if 'meet me at night' in text]
check('three hearing groups, three requests', len(summaries.asked) == 3, len(summaries.asked))
check('only one request holds the whisper', len(whispered_requests) == 1, summaries.asked)
check('only one request lacks the missed line', sum('songs are awful' not in text for text in summaries.asked) == 1)

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
