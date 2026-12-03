"""Offline tests for the module switches other modules read on the game side (server/living_world/module_switches.py).
Run with a Python 3.11: test_module_switches.py <repo server dir>"""
import json
import os
import sys
import tempfile
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import lw_state, module_switches

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


with tempfile.TemporaryDirectory() as tmp:
    lw_state.DATA_DIR = tmp
    # test_missing_file_is_on
    check('missing file: every switch on', all(module_switches.current('followers_settings.json').values()))
    check('no file written while nothing changed', not module_switches.save('missives_settings.json', {'carry_count': True, 'follower_jobs': True})
          and not os.path.exists(os.path.join(tmp, 'missives_settings.json')))

    # test_save_writes_papyrusutil_json: the shape JsonUtil.GetIntValue reads (MLWM_Jobs.SettingOn, MLWF_Facts.IsOn)
    check('a change is written', module_switches.save('missives_settings.json', {'carry_count': False, 'follower_jobs': True}))
    with open(os.path.join(tmp, 'missives_settings.json'), encoding='utf-8') as f:
        data = json.load(f)
    check('PapyrusUtil int block, every switch', data == {'int': {'carry_count': 0, 'follower_jobs': 1}}, data)
    check('read back', module_switches.current('missives_settings.json') == {'carry_count': False, 'follower_jobs': True},
          module_switches.current('missives_settings.json'))
    check('a missing switch in an existing file is on', module_switches.save('followers_settings.json', {'habits': False})
          and module_switches.current('followers_settings.json')['orders'] is True)

    # test_switch_names_match_the_game_side: the names each module's Papyrus reads
    repo = SERVER.resolve().parent.parent
    sources = {'missives_settings.json': repo / 'Missives' / 'Source' / 'Scripts' / 'MLWM_Jobs.psc',
               'followers_settings.json': repo / 'Followers' / 'Source' / 'Scripts' / 'MLWF_Facts.psc',
               'world_settings.json': repo / 'World' / 'Source' / 'Scripts' / 'MLWW_Recognition.psc'}
    for file_name, source in sources.items():
        if source.is_file():
            text = source.read_text(encoding='utf-8', errors='replace')
            if file_name == 'world_settings.json':  # its switches are read across World's scripts
                text += ' '.join(p.read_text(encoding='utf-8', errors='replace') for p in source.parent.glob('*.psc'))
            names = [entry[0] for entry in module_switches.SWITCHES[file_name][1]]
            check(f'{file_name}: the game side reads this file', file_name in text)
            check(f'{file_name}: every switch is read by the game side', all(f'"{n}"' in text for n in names),
                  [n for n in names if f'"{n}"' not in text])

    # test_survival_switches: the file name is in MLWS_Util, the switches are read across its scripts
    survival = repo / 'Survival' / 'Source' / 'Scripts'
    if survival.is_dir():
        text = ' '.join(p.read_text(encoding='utf-8', errors='replace') for p in survival.glob('*.psc'))
        check('survival file name matches', 'MantellaLivingWorld/survival_settings.json' in text)
        names = [entry[0] for entry in module_switches.SWITCHES['survival_settings.json'][1]]
        check('every survival switch is read', all(f'"{n}"' in text for n in names), [n for n in names if f'"{n}"' not in text])

    # test_number_switch: innkeeper_nights is a number 0..10, default 3 (as MLWS_Beds reads it)
    check('number switch default', module_switches.current('survival_settings.json')['innkeeper_nights'] == 3)
    check('number switch saved in range', module_switches.save('survival_settings.json', {'innkeeper_nights': 25, 'offer_food': False}))
    with open(os.path.join(tmp, 'survival_settings.json'), encoding='utf-8') as f:
        data = json.load(f)
    check('clamped to 10, others kept on', data == {'int': {'woke_together': 1, 'night_watch': 1, 'offer_food': 0, 'innkeeper_nights': 10}}, data)
    check('zero is kept as zero', module_switches.save('survival_settings.json', {'innkeeper_nights': 0})
          and module_switches.current('survival_settings.json')['innkeeper_nights'] == 0)
    check('a value left out keeps what is saved', module_switches.current('survival_settings.json')['offer_food'] is False)

    # test_other_values_kept: only this page's keys change; lists, other maps and unknown keys stay
    shipped = {'int': {'woke_together': 1, 'hand_edited': 7}, 'float': {'cold_rate': 0.5},
               'stringList': {'pure_bloods': ['Serana', 'Harkon'], 'disease_ignore': ['Vampirism']}, 'note': 'kept'}
    with open(os.path.join(tmp, 'survival_settings.json'), 'w', encoding='utf-8') as f:
        json.dump(shipped, f)
    check('change saved into a full file', module_switches.save('survival_settings.json', {'night_watch': False}))
    with open(os.path.join(tmp, 'survival_settings.json'), encoding='utf-8') as f:
        after = json.load(f)
    check('lists, other maps and unknown keys kept', after['stringList'] == shipped['stringList'] and after['float'] == shipped['float']
          and after['note'] == 'kept', after)
    check('other int keys kept, own keys written', after['int'].get('hand_edited') == 7 and after['int'].get('night_watch') == 0
          and after['int'].get('woke_together') == 1, after['int'])
    with open(os.path.join(tmp, 'survival_settings.json'), 'w', encoding='utf-8') as f:
        f.write('{"int": {"night_watch": 0,}, broken')
    check('unreadable file is never replaced', not module_switches.save('survival_settings.json', {'night_watch': True}))
    with open(os.path.join(tmp, 'survival_settings.json'), encoding='utf-8') as f:
        check('unreadable file left as it was', 'broken' in f.read())

    # test_bad_file_never_raises
    with open(os.path.join(tmp, 'followers_settings.json'), 'w', encoding='utf-8') as f:
        f.write('{broken')
    check('broken file reads as all on', all(module_switches.current('followers_settings.json').values()))

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
