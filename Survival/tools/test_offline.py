"""Offline checks for the Survival module, no game needed: the action files, the settings file, and that the fact
strings the scripts write parse with the Hub's own reader (lw_state.game_facts). Run from the project root:
    py -3 tools/test_offline.py"""
import functools, glob, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUB = os.path.join(os.path.dirname(ROOT), 'Integration Hub', 'server')
ACTIONS_DIR = 'SKSE/Plugins/MantellaSoftware/data/actions'
fails = 0


@functools.lru_cache(maxsize=None)
def read(path):
    """A project file's text (path relative to the project root, or absolute); each file is read once."""
    with open(os.path.join(ROOT, path), encoding='utf-8') as f:
        return f.read()


def load_json(path):
    return json.loads(read(path))


def check(name, ok):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name)
    fails += not ok


actions = glob.glob(os.path.join(ROOT, ACTIONS_DIR, '*.json'))
check('three action files (EatThis is ShareFood player_eats; OfferFood for NPCs outside the party)', len(actions) == 3)
share = load_json(f'{ACTIONS_DIR}/mantella_mlws_share_food.json')
check('ShareFood directions: npc_gives, player_gives, player_eats', share['parameters']['direction']['enum'] == ['npc_gives', 'player_gives', 'player_eats'])
for path in actions:
    a = load_json(path)
    name = os.path.basename(path)
    check(f'{name}: identifier matches file', a['identifier'] + '.json' == name)
    check(f'{name}: requires a response', a.get('requires_response') is True)
    check(f'{name}: gated', bool(a.get('lw_gate')))
    check(f'{name}: prompt has key', '{key}' in a['prompt'])

settings = load_json('SKSE/Plugins/StorageUtilData/MantellaLivingWorld/survival_settings.json')
check('settings: PapyrusUtil layout', set(settings) <= {'int', 'float', 'string', 'stringList'})
check('settings: pure-bloods listed', 'Serana' in settings['stringList']['pure_bloods'])
check('settings: close means lover or spouse (followers get rank 3 on recruit)', settings['int']['close_rank'] == 4)
check("settings: Better Vampires' Victim Damage is never named", 'Victim Damage' in settings['stringList'].get('disease_ignore', []))

# Every key a script reads with SettingInt/SettingFloat has a default in the file.
src = ''.join(read(p) for p in glob.glob(os.path.join(ROOT, 'Source/Scripts/*.psc')))
for kind, key in re.findall(r'Setting(Int|Float)\("(\w+)"', src):
    check(f'settings: {key} present as {kind.lower()}', key in settings[kind.lower()])

# Fact names are all fact_surv_*, so they never collide with another module's.
names = set(re.findall(r'"(fact_\w+)"', src))
facts_src = read('Source/Scripts/MLWS_Facts.psc')
check('join commits after every job, then saves',
      0 <= facts_src.find('Actions.WriteFacts') < facts_src.find('\tCommit(path)') < facts_src.find('JsonUtil.Save(path)'))
check('the vampire job writes first, so the late signs are not cut by conditions',
      0 <= facts_src.find('Vampire.WriteFacts') < facts_src.find('Condition.WriteFacts'))
actions_src = read('Source/Scripts/MLWS_Actions.psc')
bodies = re.findall(r'^Event On\w+\(.*?^EndEvent', actions_src, re.M | re.S)
check('every action rewrites the facts after it is done (one helper, called by every action event)',
      actions_src.count('Facts.Write(akNpc)') == 1 and len(bodies) == 8
      and all(b.find('ActionDone(') < b.find('WriteFactsAfter(akSpeaker as Actor)') for b in bodies)
      and all('WriteFactsAfter(akSpeaker as Actor)' in b for b in bodies))
check('ShareFood and EatThis refuse NPCs outside the party', actions_src.count('is not travelling with') == 2)
offer = load_json(f'{ACTIONS_DIR}/mantella_mlws_offer_food.json')
check('OfferFood is gated on surv_offer', offer['lw_gate'] == 'surv_offer=1')
gate_fn = actions_src[actions_src.find('Function WriteFacts('):]
check('surv_offer: outside the party, never a vampire player, setting offer_food, the hunger anyone sees',
      '!abParty && !abPlayerVampire && MLWS_Util.SettingInt("offer_food", 1) == 1' in gate_fn
      and 'StageOn(0, abSurvivalOn) >= HUNGER_SEEN' in gate_fn and 'JsonUtil.SetIntValue(asPath, "surv_offer", canOffer as int)' in gate_fn)
offer_fn = actions_src[actions_src.find('string Function OfferFood('):actions_src.find('EndFunction', actions_src.find('string Function OfferFood('))]
check('OfferFood checks hunger and the hidden vampire itself, and gives through the ShareFood path',
      'hunger >= 0 && hunger < 2' in offer_fn and 'KnowsPlayerVampire(akNpc)' in offer_fn and 'GiveFood(akNpc, PlayerRef, akNpc, item)' in offer_fn)
check('the surv_offer key is written for every NPC (so a stale 1 never stays)', 'If ' not in gate_fn[:gate_fn.find('surv_offer')].split('canWarm as int)')[1])
share_event = actions_src[actions_src.find('Event OnShareAdvanced'):actions_src.find('EndEvent', actions_src.find('Event OnShareAdvanced'))]
check('ShareFood player_eats runs EatThis, the other directions ShareFood', 'If direction == "player_eats"' in share_event
      and 'EatThis(akSpeaker as Actor)' in share_event and 'ShareFood(akSpeaker as Actor, direction)' in share_event)
eat_bodies = [b for b in bodies if b.startswith('Event OnEat')]
check('the EatThis action of the previous version is still answered (advanced and legacy) by EatThis, then done',
      'RegisterForModEvent(ADVANCED + ACTION_EAT, "OnEatAdvanced")' in actions_src
      and 'RegisterForModEvent(LEGACY + ACTION_EAT, "OnEatLegacy")' in actions_src and len(eat_bodies) == 2
      and all('EatThis(akSpeaker as Actor)' in b and 'ActionDone(ACTION_EAT)' in b for b in eat_bodies))
check('legacy ShareFood prompt describes only npc_gives (the legacy handler always passes it)',
      'gives you' not in share['prompt'] and 'hand the player food' in share['prompt'])
condition_src = read('Source/Scripts/MLWS_Condition.psc')
util_src = read('Source/Scripts/MLWS_Util.psc')


def body(text, start):
    """The Papyrus function or event starting at the given header text, up to its end."""
    at = text.find(start)
    if at < 0:
        return ''
    end = re.search(r'^End(Function|Event)', text[at:], re.M)
    return text[at:at + end.end()] if end else text[at:]


say_fn = body(util_src, 'bool Function SayToPlayer')
check('a radiant talk gets no line for the player (shared talk start)', 'If !talk.IsPlayerInConversation()' in say_fn
      and say_fn.find('IsPlayerInConversation') < say_fn.find('Send(asLine)'))
check('the talk start keeps the Hub pacing and puts the line first',
      'MLW_Pace.TrySpeak("survival", aiPriority, akSpeaker, afPaceCooldown)' in say_fn and say_fn.rfind('Send(asLine)') < say_fn.find('talk.StartConversation'))
check('the critical warning starts its talk through the shared helper', 'MLWS_Util.SayToPlayer(follower, line, PACE_COOLDOWN, 3)' in condition_src
      and 'StartConversation' not in condition_src)
warn_fn = body(condition_src, 'bool Function Warn(')
check('critical_warning off: no walk-up, checked before the follower is picked or spoken for',
      0 <= warn_fn.find('SettingInt("critical_warning", 1) != 1') < warn_fn.find('PartyNear(') < warn_fn.find('SayToPlayer('))
for key in ('woke_together', 'critical_warning', 'night_watch', 'innkeeper_nights', 'offer_food'):
    check(f'switch the Hub can flip ships on in survival_settings.json: {key}', settings['int'].get(key, 0) >= 1)

# Beds: the night (cut short, watch, drinks, owner, innkeeper) and Sleep in Bed SKSE
beds_src = read('Source/Scripts/MLWS_Beds.psc')
stop_fn = body(beds_src, 'Function SleepStop(')
cut_fn = body(beds_src, 'int Function CutKind(')
check('SleepStop uses abInterrupted (a night cut short)', 'CutKind(abInterrupted, now)' in stop_fn)
check('a wake at the hour asked for is no cut', 'afNow >= desiredEnd - CUT_SLACK' in cut_fn and '!abInterrupted' in cut_fn)
check('cut short by an attack: combat now or at the one look after waking', 'PlayerRef.IsInCombat()' in cut_fn
      and 'MarkAttack()' in body(beds_src, 'Event OnUpdate()'))
check('a later night (or a party member\'s own sleep) clears the cut', 'StorageUtil.SetIntValue(akWho, KEY_CUT, 0)' in body(beds_src, 'Function Apply(')
      and 'StorageUtil.GetFloatValue(PlayerRef, "MLWS_BedAt", -1.0) != lastStopAt' in body(beds_src, 'Function MarkAttack('))
start_fn = body(beds_src, 'Function SleepStart(')
check('night watch only outdoors, without a real bed, setting night_watch',
      '!PlayerRef.IsInInterior() && startKind <= 2 && MLWS_Util.SettingInt("night_watch", 1) == 1' in start_fn)
feet_fn = body(beds_src, 'Actor[] Function OnTheirFeet(')
check('watchers are awake and not in furniture, at the start and again at the end',
      'GetSleepState() != ASLEEP' in feet_fn and '!akParty[i].GetFurnitureReference()' in feet_fn
      and 'OnTheirFeet(watchers)' in body(beds_src, 'Function NoteWatch('))
owner_fn = body(beds_src, 'Function NoteOwner(')
check('a bed owner is told only when near, not in the party, never for the player\'s home or an inn bed',
      'startKind != 6' in owner_fn and 'startKind != 5' in owner_fn and '!MLWS_Util.IsParty(host)' in owner_fn)
guest_fn = body(beds_src, 'Function NoteGuest(')
check('the innkeeper hears only of the first few nights, unless the player drank heavily there',
      'nights > MLWS_Util.SettingInt("innkeeper_nights", 3) && !drank' in guest_fn and '0x05091B' in guest_fn)
check('Sleep in Bed found by its SKSE plugin name (no plugin file)', 'SIB_PLUGIN = "SleepInBedSKSE"' in beds_src
      and 'SKSE.GetPluginVersion(SIB_PLUGIN) >= 0' in beds_src)
check('without Sleep in Bed: no bedmates, no line on waking, no bedtime fact',
      re.search(r'If SleepInBedLoaded\(\)\s+NoteBedmates\(startBed, true\)', start_fn) is not None
      and 'If SleepInBedLoaded()' in stop_fn and 'wokeMate = RememberBedmates' in stop_fn
      and '!SleepInBedLoaded()' in body(beds_src, 'Function BedtimeFact('))
mates_fn = body(beds_src, 'Function NoteBedmates(')
check('bedmates are asleep, and a party member or close (spouse)', 'who.GetSleepState() == ASLEEP' in mates_fn
      and '(MLWS_Util.IsParty(who) || who.GetRelationshipRank(PlayerRef) >= rank)' in mates_fn)
wake_fn = body(beds_src, 'Function SayOnWaking(')
check('the line on waking: setting, once a night, through the shared talk start', 'SettingInt("woke_together", 1) != 1' in wake_fn
      and 'LINE_GAP_DAYS' in wake_fn and 'MLWS_Util.SayToPlayer(akMate, line, PACE_COOLDOWN, 2)' in wake_fn)
check('no line after a night cut short', 'RememberBedmates(now, hours, player, cut == 0)' in stop_fn)
bedtime_fn = body(beds_src, 'Function BedtimeFact(')
check('bedtime is only for no armour on the body (clothing or nothing)', 'body.GetWeightClass() <= 1' in bedtime_fn)
facts_fn = body(beds_src, 'Function WriteFacts(')
check('bedtime is told to anyone, before the party check', 0 <= facts_fn.find('BedtimeFact(') < facts_fn.find('If !abParty'))
nonparty = facts_fn[facts_fn.find('If !abParty'):facts_fn.find('Return', facts_fn.find('If !abParty'))]
check('a spouse at home, a bed owner and an innkeeper are told outside the party',
      all(f'"{n}"' in nonparty and 'Recall(' in nonparty for n in ('fact_surv_beside', 'fact_surv_my_bed', 'fact_surv_guest')))
check('the same night is told once (beside, watch or shared) in the bed fact', 'besideTold = true' in facts_fn
      and 'ClearFact(asPath, "fact_surv_beside")' in facts_fn)
check('a heavy night is told for a morning only', 'Recall(akNpc, asPath, MEM_DRANK, "fact_surv_drank", afNow, MORNING_DAYS)' in facts_fn
      and 'MORNING_DAYS = 0.25' in beds_src)
food_src = read('Source/Scripts/MLWS_Food.psc')
vampire_src = read('Source/Scripts/MLWS_Vampire.psc')
check('follower hunger and vampire blood hunger only with Survival Mode on',
      'If abSurvivalOn && hungry >=' in food_src and 'If abParty && abSurvivalOn' in vampire_src)
check('jobs only gather facts, Commit writes the file', 'JsonUtil.SetStringValue' not in util_src and 'JsonUtil.UnsetStringValue' not in util_src)
prios = re.findall(r'Set(?:Now)?Fact\(asPath, .*?, ([0-9]), ', src)
check('every fact priority is 1-3', bool(prios) and all(p in '123' for p in prios))
check('fact names prefixed', names and all(n.startswith('fact_surv_') for n in names))

# 2026-11-08 fixes the model (simulate_survival.py) cannot see in the source itself
cpp = read('plugin/src/Survival.cpp')
witness_fn = cpp[cpp.find('WitnessesNear(RE::StaticFunctionTag*'):]
witness_fn = witness_fn[:witness_fn.find('FoodCount(')]
check('witnesses must detect the player', 'RequestDetectionLevel(player) > 0' in witness_fn)
is_close = util_src[util_src.find('bool Function IsClose'):util_src.find('EndFunction', util_src.find('bool Function IsClose'))]
check('MLW_IsClose counts only with Arousal loaded', re.search(r'PluginLoaded\("Mantella Living World - Arousal\.esp"\) && StorageUtil\.GetIntValue\(akActor, "MLW_IsClose"', is_close) is not None)
check('MRB_Close counts only with Relationships loaded', re.search(r'PluginLoaded\("Mantella Living World - Relationships\.esp"\) && StorageUtil\.GetIntValue\(akActor, "MRB_Close"', is_close) is not None)
check('NPC feeding from Vampire Feed Proxy is heard', 'RegisterForModEvent("NpcVampireFeed", "OnNpcFeed")' in vampire_src)
check('the late-stage signs are hidden by a hood', '!MLWS_Util.FaceHidden(PlayerRef)' in vampire_src)
check('no warning in beast form or while movement is disabled',
      'MLWS_Util.InBeastForm(PlayerRef) || !Game.IsMovementControlsEnabled()' in condition_src)
check('the vampire races have a warm homeland',
      all(i in condition_src for i in ('0x08883A', '0x08883D', '0x088840', '0x088844', '0x088845', '0x088846', '0x088884')))

def file_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


# make_records.py writes exactly the shipped files: run it in an empty folder and compare every output byte for byte
# (the repo stores LF; a checkout with core.autocrlf may have added CRs to the shipped copy).
with tempfile.TemporaryDirectory() as out:
    run = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'make_records.py')], cwd=out,
                         capture_output=True, text=True, timeout=60)
    check('make_records.py runs', run.returncode == 0)
    generated = sorted(os.path.relpath(os.path.join(parent, name), out) for parent, _, files in os.walk(out) for name in files)
    check('make_records.py writes files', bool(generated))
    for rel in generated:
        shipped = os.path.join(ROOT, rel)
        check(f'make_records.py output {rel} is shipped with the same bytes', os.path.isfile(shipped)
              and file_bytes(os.path.join(out, rel)) == file_bytes(shipped).replace(b'\r\n', b'\n'))
    check('every shipped action file comes from make_records.py',
          all(os.path.relpath(p, ROOT) in generated for p in actions))

sys.path.insert(0, HUB)
try:
    from living_world import lw_state
except Exception as e:  # the Hub repository is optional for this test
    print('SKIP hub reader:', e)
else:
    facts = lw_state.game_facts({
        'fact_surv_hunger': '-1|42|2|Inga is famished.',
        'fact_surv_food_player': '41|43|1|Inga last ate Apple, raw',
        'fact_surv_meal': '40|-1|1|You and Inga shared a meal of Venison Stew',
        'fact_surv_bed': '40|41|1|You slept in a bedroll, 6 hours',  # expired by day 42
    }, 42)
    texts = [f['text'] for f in facts]
    check('hub reads now-facts', 'Inga is famished.' in texts)
    check('hub keeps last food within 2 days', 'Inga last ate Apple, raw' in texts)
    check('hub drops an expired bed', 'You slept in a bedroll, 6 hours' not in texts)
    check('hub sorts priority 2 first', texts[0] == 'Inga is famished.')
    # the night's facts as MLWS_Beds writes them: Recall dates them at the night and expires them MEMORY_DAYS later
    night = lw_state.game_facts({
        'fact_surv_beside': "40|42|2|You slept beside Inga in the same bed, in Inga's home at Breezehome, 8 hours",
        'fact_surv_guest': '40|42|2|Inga spent the night at your inn, 8 hours, after drinking heavily here (5 drinks).',
        'fact_surv_bed': '40|41|2|You kept watch while Inga slept in a bedroll at Pale, 7 hours, cut short by an attack',
        'fact_surv_bedtime': '-1|42|3|Inga is lying in bed for the night, undressed.',
    }, 42)
    night_texts = [f['text'] for f in night]
    check('hub keeps a 2-day night memory on day 42', any(t.startswith('You slept beside Inga') for t in night_texts)
          and any(t.startswith('Inga spent the night') for t in night_texts))
    check('hub drops the 1-day bed fact by day 42', not any(t.startswith('You kept watch') for t in night_texts))
    check('hub puts the bedtime reason first', night_texts[0] == 'Inga is lying in bed for the night, undressed.')
    check('hub drops the night memories after 2 days', not lw_state.game_facts({
        'fact_surv_beside': "40|42|2|You slept beside Inga in the same bed, at an inn at Whiterun, 8 hours"}, 43))

print('offline tests:', 'all passed' if not fails else f'{fails} failed')
sys.exit(1 if fails else 0)
