"""Offline tests for knowledge levels (server/living_world/awareness.py): templates, the saved file, user over automatic,
and levels worked out from a Knowledge profile. Run with a Python 3.11: test_awareness.py <repo server dir>"""
import json, os, sys, tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import awareness as A, fill_all, ui_overrides as U

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


def level_values(levels):
    return [v for group in ('areas', 'topics') for v in levels[group].values()]


# --- the contract and the templates --------------------------------------------------------------------------------------
check('areas and topics as agreed', A.AREAS == ('village', 'hold', 'skyrim', 'tamriel')
      and A.TOPICS == ('politics', 'magic', 'daedra', 'ancient', 'underworld', 'wilds'))
wanted = {'default', 'farmer', 'labourer', 'guard', 'soldier', 'merchant', 'innkeeper', 'bard', 'priest', 'court mage',
          'scholar', 'noble', 'jarl', 'thief', 'hunter', 'child', 'ancient being'}
check('every agreed template is there', wanted <= set(A.TEMPLATES), wanted - set(A.TEMPLATES))
for name, t in A.TEMPLATES.items():
    check(f'template {name} complete', set(t) == {'areas', 'topics'} and tuple(t['areas']) == A.AREAS
          and tuple(t['topics']) == A.TOPICS, t)
    check(f'template {name} in range', all(isinstance(v, int) and 1 <= v <= 5 for v in level_values(t)), t)
check('ancient being knows ancient lore and the daedra',
      A.TEMPLATES['ancient being']['topics']['ancient'] == 5 and A.TEMPLATES['ancient being']['topics']['daedra'] == 5)
check('a child knows little', max(level_values(A.TEMPLATES['child'])) <= 3)
check('the rating text names every template, area and topic',
      all(f'"{n}"' in A.RATE_SCHEMA_TEXT for n in list(A.TEMPLATES) + list(A.AREAS) + list(A.TOPICS)), A.RATE_SCHEMA_TEXT)
check('the rating text gives each level a meaning', all(f'{n} ' in A.RATE_SCHEMA_TEXT for n in range(1, 6)))
check('the rating text fits inside the Fill everything request', not A.RATE_SCHEMA_TEXT.endswith('.'))
check('fill_all reads a template name the model returns', fill_all._template('Court Mage') == 'court mage')
check('the key is the NPC page key', A.key(' Lydia ', 'Nord') == U.npc_key({'name': 'Lydia', 'race': 'Nord'}))

# --- normalising -----------------------------------------------------------------------------------------------------------
n = A.normalize({'template': 'Farmer', 'areas': {'village': 9, 'hold': '2', 'skyrim': True}, 'topics': {'magic': 0}})
check('normalize clamps, reads numbers and fills from the template',
      n['template'] == 'farmer' and n['areas']['village'] == 5 and n['areas']['hold'] == 2
      and n['areas']['skyrim'] == A.TEMPLATES['farmer']['areas']['skyrim'] and n['topics']['magic'] == 1
      and n['topics']['wilds'] == 3 and n['source'] == 'user', n)
check('normalize on rubbish gives the default template', A.normalize('x', 'odd')['template'] == 'default'
      and A.normalize(None)['source'] == 'user')

with tempfile.TemporaryDirectory() as tmp:
    A.PATH = str(Path(tmp) / 'data' / 'living_world_awareness.json')

    # --- the file --------------------------------------------------------------------------------------------------------
    check('nothing saved yet', A.get('lydia|nord') is None)
    A.save('Lydia|Nord', {'template': 'soldier', 'areas': {'skyrim': 5}})
    got = A.get('lydia|nord')
    check('save and get round trip', got and got['template'] == 'soldier' and got['areas']['skyrim'] == 5
          and got['source'] == 'user' and got['topics'] == A.TEMPLATES['soldier']['topics'], got)
    check('the file is plain JSON next to the other per-NPC data',
          json.loads(Path(A.PATH).read_text(encoding='utf-8'))['npcs']['lydia|nord']['template'] == 'soldier')
    got['areas']['skyrim'] = 1
    check('get hands out a copy', A.get('lydia|nord')['areas']['skyrim'] == 5)
    check('a race spelled otherwise still finds the only NPC of that name', A.get('lydia|dark elf') is not None)

    A.save('lydia|nord', {'template': 'farmer'}, source='auto')
    check('an automatic save never replaces the user', A.get('lydia|nord')['template'] == 'soldier')
    A.save('hulda|nord', {'template': 'innkeeper'}, source='auto')
    check('automatic levels are kept as auto', A.get('hulda|nord')['source'] == 'auto')
    A.save('hulda|nord', {'template': 'merchant'}, source='user')
    check('the user replaces automatic levels', A.get('hulda|nord')['template'] == 'merchant'
          and A.get('hulda|nord')['source'] == 'user')
    check('remove forgets', A.remove('hulda|nord') and A.get('hulda|nord') is None and not A.remove('hulda|nord'))

    Path(A.PATH).write_text('{ not json', encoding='utf-8')
    check('a corrupt file reads as nothing saved', A.get('lydia|nord') is None)
    check('levels_for still answers with a corrupt file', A.levels_for('lydia|nord')['source'] == 'default')
    aside = [p for p in os.listdir(Path(A.PATH).parent) if '.unreadable-' in p]
    check('the corrupt file is copied aside', len(aside) == 1, os.listdir(Path(A.PATH).parent))
    A.save('lydia|nord', {'template': 'noble'})
    check('saving after a corrupt file works', A.get('lydia|nord')['template'] == 'noble')
    Path(A.PATH).write_text('[1, 2]', encoding='utf-8')
    check('a file of the wrong shape reads as nothing saved', A.get('lydia|nord') is None)

    # --- levels_for -------------------------------------------------------------------------------------------------------
    A.save('lydia|nord', {'template': 'soldier'})
    check('saved levels win over a profile', A.levels_for('lydia|nord', {'profession': 'farmer'})['template'] == 'soldier')
    check('a profile gives automatic levels', A.levels_for('sven|nord', {'profession': 'bard'})['template'] == 'bard'
          and A.levels_for('sven|nord', {'profession': 'bard'})['source'] == 'auto')
    check('nothing known: the default template', A.levels_for('nyri|succubus')['template'] == 'default'
          and A.levels_for('nyri|succubus')['source'] == 'default')
    A.save('nyri|succubus', {'template': 'ancient being'})
    check('a custom NPC the user rated', A.levels_for('nyri|succubus')['topics']['ancient'] == 5)

    # --- levels_for from the NPC file (modded NPCs without a Knowledge profile) ---------------------------------------
    MOD_GUARD = {'class': 'Guard', 'hold': 'Whiterun', 'guard': 1}
    modguy = A.levels_for('modguy|nord', None, MOD_GUARD)
    check('a modded guard from the NPC file: the guard template', modguy['template'] == 'guard'
          and modguy['areas'] == A.TEMPLATES['guard']['areas'] and modguy['source'] == 'auto', modguy)
    check('the npc file by keyword too', A.levels_for('modguy|nord', npc=MOD_GUARD)['template'] == 'guard')
    A.save('modguy|nord', {'template': 'scholar'})
    check('a saved user level wins over the NPC file', A.levels_for('modguy|nord', None, MOD_GUARD)['template'] == 'scholar')
    check('a class alone picks the template', A.levels_for('modmage|breton', None, {'class': 'Mage'})['template'] == 'mage')
    check('a vanilla job word wins over the class',
          A.levels_for('modsmith|nord', None, {'class': 'Citizen', 'work': 'blacksmith'})['template'] == 'merchant')
    check('the game\'s groups from the NPC file set floors',
          A.levels_for('modthief|nord', None, {'class': 'Citizen', 'groups': ['Thieves Guild']})['topics']['underworld'] == 5)
    check('a child in the NPC file stays a child',
          A.levels_for('modkid|nord', None, {'class': 'Guard', 'guard': 1, 'minor': 1})['template'] == 'child')
    check('a Knowledge profile with only groups still gets the job from the NPC file',
          A.levels_for('modguy2|nord', {'groups': ['Legion']}, MOD_GUARD)['template'] == 'guard')
    check('a Knowledge profession wins over the NPC file',
          A.levels_for('modguy3|nord', {'profession': 'bard'}, MOD_GUARD)['template'] == 'bard')
    check('an unknown class with nothing else: the default template',
          A.levels_for('mododd|nord', None, {'class': 'Juggler'})['template'] == 'default')
    check('a rubbish NPC file never raises', A.levels_for('modbad|nord', None, 'x')['source'] == 'default'
          and A.levels_for('modbad|nord', None, {'class': 7, 'groups': 'x', 'guard': 'yes'})['template'] == 'default')

# --- deriving from a profile -----------------------------------------------------------------------------------------------
FARMER = {'name': 'Pelagia', 'profession': 'farmer', 'standing': 'common', 'education': 2, 'observation': 2,
          'travel': 'home', 'era': 'current', 'race': 'Nord'}
d = A.derive(FARMER)
check('a Whiterun farmer: the farmer template unchanged', d['template'] == 'farmer'
      and d['areas'] == A.TEMPLATES['farmer']['areas'] and d['topics'] == A.TEMPLATES['farmer']['topics'], d)
check('derived levels are automatic', d['source'] == 'auto')
check('travel widens the areas', A.derive(dict(FARMER, travel='province'))['areas']['skyrim'] == 4
      and A.derive(dict(FARMER, travel='province'))['areas']['tamriel'] == 2
      and A.derive(dict(FARMER, travel='regional'))['areas']['hold'] == 4)
check('education raises magic and ancient lore', A.derive(dict(FARMER, education=5))['topics']['ancient'] == 3
      and A.derive(dict(FARMER, education=4))['topics']['magic'] == 2)
check('no schooling lowers them, never below 1', A.derive(dict(FARMER, education=1))['topics']['magic'] == 1)
check('born abroad knows more of Tamriel', A.derive(dict(FARMER, race='Dunmer'))['areas']['tamriel'] == 2)
farengar = A.derive({'profession': 'court_wizard', 'standing': 'high', 'education': 5, 'travel': 'home',
                     'era': 'current', 'race': 'Nord'})
check('Farengar: court mage, deep in magic and ancient lore', farengar['template'] == 'court mage'
      and farengar['topics']['magic'] == 5 and farengar['topics']['ancient'] == 5, farengar)
brynjolf = A.derive({'profession': 'thief', 'standing': 'low', 'education': 2, 'race': 'Nord'})
check('Brynjolf: thief, underworld 5, still knows the politics everyone knows', brynjolf['template'] == 'thief'
      and brynjolf['topics']['underworld'] == 5 and brynjolf['topics']['politics'] == 2, brynjolf)
member = A.derive(dict(FARMER, groups=['Thieves Guild', 'College of Winterhold', 'Unknown Club']))
check('memberships set floors', member['topics']['underworld'] == 5 and member['topics']['magic'] == 4, member)
check('a guard', A.derive({'profession': 'guard'})['template'] == 'guard')
check('a jarl by standing', A.derive({'profession': 'court', 'standing': 'ruler'})['template'] == 'jarl')
check('a housecarl of the court is a noble', A.derive({'profession': 'court', 'standing': 'high'})['template'] == 'noble')
serana = A.derive({'profession': 'vampire', 'standing': 'high', 'education': 4, 'era': 'ancient', 'race': 'Nord'})
check('Serana: an ancient being, little of today\'s politics', serana['template'] == 'ancient being'
      and serana['topics']['ancient'] == 5 and serana['topics']['daedra'] == 5 and serana['topics']['politics'] <= 2, serana)
harkon = A.derive({'profession': 'vampire', 'standing': 'ruler', 'education': 5, 'era': 'current', 'race': 'Nord'})
check('Lord Harkon: an ancient being by job and standing', harkon['template'] == 'ancient being'
      and harkon['topics']['ancient'] == 5, harkon)
check('a dragon is an ancient being', A.derive({'profession': 'creature', 'race': 'Dragon'})['template'] == 'ancient being')
lars = A.derive({'profession': 'child', 'standing': 'high', 'education': 4, 'observation': 4, 'travel': 'province',
                 'race': 'Imperial', 'groups': ['Thieves Guild']})
check('a child stays low whatever else says', lars['template'] == 'child' and lars['areas']['skyrim'] == 1
      and lars['areas']['tamriel'] == 1 and lars['areas']['village'] <= 3 and max(lars['topics'].values()) <= 2, lars)
check('an unknown job is the default template', A.derive({'profession': 'juggler'})['template'] == 'default')
check('rubbish never raises', A.derive('x')['template'] == 'default'
      and A.derive({'education': 'lots', 'travel': 7, 'groups': 'Thieves Guild'})['template'] == 'default')
check('the same profile always gives the same levels', A.derive(dict(harkon)) == A.derive(dict(harkon)))

# --- the Knowledge add-on reads the same areas and topics ----------------------------------------------------------------
knowledge_server = SERVER.resolve().parent.parent / 'Knowledge' / 'server'
if (knowledge_server / 'lw_knowledge' / 'levels.py').is_file():
    sys.path.insert(0, str(knowledge_server))
    from lw_knowledge import levels as LV
    check('Knowledge tags the same areas and topics', LV.AREAS == A.AREAS and LV.TOPICS == A.TOPICS)
    check('a derived level set passes Knowledge\'s filter as expected',
          not LV.fits(LV.tags('skyrim', 'ancient', 3), A.derive(FARMER))
          and LV.fits(LV.tags('skyrim', 'ancient', 3), farengar))
else:
    print('SKIP Knowledge not next to the Hub')

print(f"\n{len(FAILS)} failed" if FAILS else "\nall passed")
sys.exit(1 if FAILS else 0)
