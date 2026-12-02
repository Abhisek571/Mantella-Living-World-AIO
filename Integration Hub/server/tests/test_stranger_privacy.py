"""Offline tests: the player's name never reaches an NPC who knows the player only as a hooded stranger or a stranger.
A talk Direct AI Connect saves after a crash (departed, ending on its cut-off line) is saved with that talk's own hood
lines and each NPC's memory, never the state of the talk going on now; proof: and deal: mask the name for such a
listener; the Now writer's Background and the sheet's preference and knowledge lines are masked too.
Run with a Python 3.11: test_stranger_privacy.py <repo server dir>"""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

SERVER = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(SERVER))
import living_world as LW
from living_world import (bio_evolve, bio_optimise, cache_watch, characters, command, effects, embed, events as E, lw_state,
                          memory, npc_block, sheet)
memory.SUMMARY_RETRY_SECONDS = 0
embed.use(None)

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)[:600]) if not cond else ''))
    if not cond:
        FAILS.append(name)


PLAYER = 'Kai'
WORLD = {'hold': 'Whiterun', 'fame': {'Whiterun': 1}, 'thane': []}  # not famous here: a hood hides who the player is


class Char:
    def __init__(self, name, ref_id, base_id):
        self.name, self.ref_id, self.base_id, self.hub_base_id, self.bio = name, ref_id, base_id, base_id, ''


class UserMessage:
    """Shaped like Mantella's UserMessage: in-game events in the name-mangled list, text formatted with them."""
    def __init__(self, text, events=()):
        self.text, self._UserMessage__ingame_events, self.is_system_generated_message = text, list(events), False

    def get_formatted_content(self):
        return ''.join(f"*{e}*\n" for e in self._UserMessage__ingame_events) + self.text


class AssistantMessage:
    def __init__(self, text):
        self.text, self.is_system_generated_message = text, False

    def get_formatted_content(self):
        return self.text


class Thread:
    def __init__(self, lines):
        self.lines = list(lines)

    def get_talk_only(self, include_system_generated_messages=False):
        return list(self.lines)

    def __len__(self):
        return len(self.lines)

    def __getitem__(self, index):
        return self.lines[index]

    @staticmethod
    def transform_to_dict_representation(messages):
        return ' | '.join(m.get_formatted_content() for m in messages)


class Summaries:
    def __init__(self, folder, threads):
        self._Summaries__game = SimpleNamespace(conversation_folder_path=folder)
        self._Summaries__language_name = 'English'
        self.threads = threads

    def get_threads_for_summarization(self, messages, npcs):
        return dict(self.threads)

    def group_shared_threads(self, npc_threads):
        return [[name] for name in npc_threads]

    def summarize_conversation(self, text, prompt):
        return 'Kai asked me about a room for the night.'


class People:
    def get_player_name(self):
        return PLAYER


def recovered_thread(hood_line: bool, cut_off: bool = True) -> Thread:
    """A talk rebuilt from Direct AI Connect's journal: its events only as "*event*" lines in the player's text."""
    first = ("*(Hulda does not recognise Kai: a hood hides their face.)*\n" if hood_line else '') + 'Kai: I need a room.'
    lines = [UserMessage(first)]
    for i in range(memory.MIN_SUMMARY_MESSAGES + 2):
        lines.append(AssistantMessage(f'Hulda: answer {i}') if i % 2 == 0 else UserMessage(f'Kai: line {i} about a room'))
    lines.append(UserMessage('', [LW.CUT_OFF_EVENT] if cut_off else []))
    return Thread(lines)


def patch(module, **values):
    old = {k: getattr(module, k) for k in values}
    for k, v in values.items():
        setattr(module, k, v)
    return lambda: [setattr(module, k, v) for k, v in old.items()]


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    lw_state.DATA_DIR = str(tmp / 'data')
    (tmp / 'data').mkdir()
    characters.PATH, characters.DEFAULTS_PATH = str(tmp / 'chars.json'), str(tmp / 'defaults.json')
    calls = []
    undo = [
        patch(lw_state, load_player_name=lambda: PLAYER, load_world=lambda: dict(WORLD),
              load_conversation=lambda: [{'name': 'Ysolda', 'ref_id': '013BAB', 'minor': 0}],
              load_npc=lambda base, name=None, full_id=None: {'name': name, 'minor': 0, 'base_id': base},
              note_live_player=lambda name: calls.append(('note_live_player', name))),
        patch(command, note_time=lambda value: calls.append(('note_time', value))),
        patch(bio_evolve, after_summary=lambda ctx, store, values: calls.append(('after_summary', ctx['now_context']))),
        patch(bio_optimise, after_talk=lambda *a, **k: None),
        patch(cache_watch, check=lambda: None),
    ]
    try:
        # --- 1. a talk saved after a crash ----------------------------------------------------------------------------
        check('a departed save ending on the cut-off line is a recovered talk',
              LW._recovered_talk({'departed': True, 'messages': recovered_thread(True)}))
        check('...an NPC leaving a talk that goes on is not',
              not LW._recovered_talk({'departed': True, 'messages': recovered_thread(True, cut_off=False)}))
        check('...nor a talk that ended normally', not LW._recovered_talk({'departed': False, 'messages': recovered_thread(True)}))
        check('the hood line is found in the plain text of a recovered player line',
              LW._hooded_in_thread(recovered_thread(True)) == {'Hulda'}, LW._hooded_in_thread(recovered_thread(True)))

        folder = str(tmp / 'conv')
        new_store = memory.MemoryStore(folder, 'w')  # the talk going on now, with Ysolda
        LW._last_store.update(store=new_store, people=[('Ysolda', '013BAB')], game='the new talk game')
        LW._hooded_talk.clear()
        LW._nameless_talk.clear()
        LW._hooded_talk.add('Ysolda')  # the new talk's greeting: these belong to that talk only
        LW._nameless_talk.add('Ysolda')
        E.end_talk()
        E.process(['Kai pays for a room.\n'], {'player': PLAYER, 'is_first': True, 'game_days': 5.5 + memory.MANTELLA_DAY,
                                               'characters': [Char('Ysolda', '013BAB', '013BAB')], 'speakers': []}, new_store)
        live_row = E.load(new_store)[-1]

        hulda, braith = Char('Hulda', '01A6A1', '01A6A1'), Char('Braith', '013BB7', '013BB7')
        thread = recovered_thread(True)
        summaries = Summaries(folder, {'Hulda': SimpleNamespace(messages=thread, characters=[hulda]),
                                       'Braith': SimpleNamespace(messages=thread, characters=[braith])})
        calls.clear()
        handled = LW._summarize({'summaries': summaries, 'messages': thread, 'npcs_in_conversation': People(),
                                 'npcs_to_summarize': [hulda, braith], 'world_id': 'w', 'is_reload': False,
                                 'departed': True, 'end_timestamp': None, 'is_radiant': False})
        saved = memory.MemoryStore(folder, 'w')
        hulda_entry = (saved.load('Hulda', '01A6A1')['recent'] or [{}])[-1]
        braith_entry = (saved.load('Braith', '013BB7')['recent'] or [{}])[-1]
        check('recovered hooded talk: handled, memory masked', handled is True and hulda_entry.get('text')
              and 'Kai' not in hulda_entry['text'] and 'hooded stranger' in hulda_entry['text'].lower(), hulda_entry)
        check('...marked unrecognised', hulda_entry.get('unrecognised') is True, hulda_entry)
        check('...an NPC who never learned the name (from memory, not the new talk) is masked as the stranger',
              braith_entry.get('text') and 'Kai' not in braith_entry['text'] and braith_entry.get('nameless') is True, braith_entry)
        check("...the talk going on keeps its store, game and greeting state",
              LW._last_store['store'] is new_store and LW._last_store['game'] == 'the new talk game'
              and LW._hooded_talk == {'Ysolda'} and LW._nameless_talk == {'Ysolda'}, LW._last_store)
        check('...no live player name or game time taken from it',
              not [c for c in calls if c[0] in ('note_live_player', 'note_time')], calls)
        live_row = next(r for r in E.load(new_store) if r['id'] == live_row['id'])
        check("...the new talk's custom event is not linked to the recovered NPCs' memories",
              live_row.get('remembered') == [] and live_row.get('status') == 'active', live_row)

        # --- 3. the Now writer for a stranger NPC never gets the name ---------------------------------------------
        sigrun = Char('Sigrun', '0A0001', '0A0001')
        met = dict(memory.empty(), recent=[{'day': 3, 'hour': 12, 'text': 'Kai came to the inn asking for mead.',
                                            'flags': ['first_meeting'], 'unrecognised': True}])
        saved.save('Sigrun', '0A0001', met)
        context = LW._now_context(saved, [])(sigrun)
        check('Now writer: a hooded-stranger NPC gets the masked Background', context['facts'] and 'Kai' not in context['facts']
              and 'hooded stranger' in context['facts'].lower() and context['hooded'] is True, context['facts'])
        named = dict(memory.empty(), recent=[{'day': 3, 'hour': 12, 'text': 'Kai came to the inn asking for mead.',
                                              'flags': ['first_meeting']}])
        saved.save('Sigrun', '0A0001', named)
        check('...one who knows the name keeps it', 'Kai came to the inn' in LW._now_context(saved, [])(sigrun)['facts'],
              LW._now_context(saved, [])(sigrun)['facts'])

        # --- 2. proof: and deal: for a listener who knows the player only as a (hooded) stranger ------------------
        store = memory.MemoryStore(str(tmp / 'effects'), 'P1')
        lydia, ysolda = {'name': 'Lydia', 'ref_id': '0A2C94'}, {'name': 'Ysolda', 'ref_id': '013BAB'}
        masks = {'Lydia': npc_block.HOODED_WORD}
        mask_ctx = lambda t: {'player': PLAYER, 'is_first': False, 'game_days': t + memory.MANTELLA_DAY, 'speakers': [],
                              'characters': [Char('Lydia', '0A2C94', '0A2C94'), Char('Ysolda', '013BAB', '013BAB')],
                              'mask_for': lambda name, ref: masks.get(name, '')}
        E.end_talk()
        E.process(['proof: Kai is the Thane of Whiterun\n'], dict(mask_ctx(12.0), is_first=True), store)
        proof_row = E.load(store)[-1]
        E.process(['deal: I owe Lydia 50 gold for the sword\n'], mask_ctx(12.1), store)
        deal_row = E.load(store)[-1]
        lydia_mem, ysolda_mem = store.load('Lydia', '0A2C94'), store.load('Ysolda', '013BAB')
        lydia_texts = [e['text'] for e in lydia_mem['recent']] + [f['text'] for f in lydia_mem['facts']]
        check('the row keeps who heard it as a stranger', proof_row.get('masks') == masks and deal_row.get('masks') == masks,
              (proof_row.get('masks'), deal_row.get('masks')))
        check('proof: and deal: for a hooded listener: no real name in memory', lydia_texts
              and not any('Kai' in t for t in lydia_texts) and any('Thane of Whiterun' in t for t in lydia_texts)
              and any('owes Lydia 50 gold' in t for t in lydia_texts), lydia_texts)
        check('...the debt is not kept as made by the player by name',
              all(f.get('by') != PLAYER for f in lydia_mem['facts']), lydia_mem['facts'])
        knows = sheet.knows_lines(lydia_mem)
        lines = sheet.player_lines(lydia_mem, lydia, {}, PLAYER, known_as=npc_block.HOODED_WORD)
        check('...nor in the sheet Knows or Debt lines', knows and not any('Kai' in l for l in knows + lines)
              and any(l.startswith('- Debt:') and 'hooded stranger owes lydia' in l.lower() for l in lines), (knows, lines))
        check('...a listener who knows the player keeps the name',
              any('Kai' in e['text'] and 'Thane' in e['text'] for e in ysolda_mem['recent']), ysolda_mem['recent'])
        E.process(['undo\n', 'undo\n'], mask_ctx(12.2), store)
        hidden = [e for e in store.load('Lydia', '0A2C94')['recent'] if 'Thane' in e['text']]
        check('...taking the proof back still hides the masked memory', hidden and all(e.get('hidden') for e in hidden), hidden)

        # the Hub's mask word for a listener of the talk going on
        LW._last_store.update(store=store, people=[('Lydia', '0A2C94'), ('Braith', '013BB7')])
        LW._hooded_talk.clear()
        LW._hooded_talk.add('Lydia')
        mask_for = LW._mask_word_for(['(Braith does not recognise Kai: a hood hides their face.)'])
        check('mask word: hooded at the greeting or in these events, else the stranger when nameless',
              mask_for('Lydia', '0A2C94') == npc_block.HOODED_WORD and mask_for('Braith', '013BB7') == npc_block.HOODED_WORD
              and mask_for('Hod', '0BBB01') == 'the stranger', (mask_for('Lydia', '0A2C94'), mask_for('Hod', '0BBB01')))
        store.save('Hod', '0BBB01', dict(memory.empty(), recent=[{'day': 2, 'hour': 9, 'text': 'Kai bought bread.'}]))
        check('...someone who learned the name gets none', mask_for('Hod', '0BBB01') == '', mask_for('Hod', '0BBB01'))

        # --- 5. preference and knowledge lines are masked ---------------------------------------------------------
        npc = {'name': 'Lydia', 'fact_mae_favourites': f'4|-1|2|Favourite positions with {PLAYER}: spooning.'}
        legacy = dict(memory.empty(), recent=[{'day': 1, 'hour': 1, 'text': f'{PLAYER} showed you clear proof, so you know it '
                                                f'is true: {PLAYER} slew the dragon', 'tags': ['proof']}])
        lines = characters.fact_lines(npc, {}, PLAYER, None, legacy, known_as='the stranger', installed={'OStim Expansion'})
        check('preference and knowledge lines: masked for a stranger NPC',
              any('Favourite positions with the stranger' in l for l in lines)
              and any(l.startswith('- Knows:') and 'the stranger slew the dragon' in l for l in lines)
              and not any(PLAYER in l for l in lines), lines)
        lines = characters.fact_lines(npc, {}, PLAYER, None, legacy, installed={'OStim Expansion'})
        check('...unchanged for an NPC who knows the name', any(f'Favourite positions with {PLAYER}' in l for l in lines), lines)
    finally:
        for restore in undo:
            restore()

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
