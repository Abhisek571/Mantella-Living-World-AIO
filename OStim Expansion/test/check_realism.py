"""Static checks for the scene realism features (no game needed).

1. Times together (MAE_Together): the NPC-file fact has the Hub's "day|expires|priority|text" form and parses with the
   Hub's own reader when the Integration Hub is next to this repo; its key belongs to this module there; nothing is
   counted for a child or the player; a real scene counts only when something sexual happened, Skip counts apart; the
   note rides on the scene's first line only.
2. Aftercare (MAE_Aftercare): the window opens the close kinds only (the intimate kinds still need the intimate
   standing), ends with a fight, a new scene or its time, never opens for a child, and the files are rewritten when it
   closes.
3. How she is holding up: told once per change, only up, never in the seconds around a climax, never asking for a turn.
4. Where it happened: each furniture type has its words (and is an OStim furniture type when OStim is found), beds go
   by owner, the summary uses it.
5. The player close to climax: one roll per scene.
6. ScenePace: the action file (gate, words), the handler (only the player's partner, child and climax guards, her
   excitement only, never into a climax by itself), and its MCM toggle (record and settings page).
7. Someone walks in: a child in range ends the scene through the climax guard whatever the setting; each adult once
   per scene; the MCM toggle.
8. She picks the place: SexWithPlayer's optional place words match the furniture types; furniture someone else owns is
   never used; the start falls back to where they stand; every consent and child check still comes before the start.

usage: py -3 check_realism.py [--hub <Integration Hub>] [--ostim <OStim Standalone mod folder>]
Exit code 1 on any failure.
"""
import argparse, importlib.util, json, os, re, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(REPO, 'Source', 'Scripts')
ACTIONS = os.path.join(REPO, 'SKSE', 'Plugins', 'MantellaSoftware', 'data', 'actions')
SETTINGS = os.path.join(REPO, 'SKSE', 'Plugins', 'OStim', 'settings', 'Mantella Living World settings.json')
GLOBALS = os.path.join(REPO, 'esp', 'Globals')
AFF = os.path.join(REPO, 'SKSE', 'Plugins', 'StorageUtilData', 'MantellaAdultExpansion', 'affection.json')
PLUGIN = 'Mantella Living World - OStim Expansion.esp'
fails = []


def check(ok, msg):
    if ok:
        print('  ok   ' + msg)
    else:
        fails.append(msg)
        print('  FAIL ' + msg)


def read(path):
    return open(path, encoding='utf-8', errors='replace').read()


def code(name):
    """The script without comments and doc blocks."""
    out = []
    for line in read(os.path.join(SCRIPTS, name)).split('\n'):
        quoted = False
        for i, ch in enumerate(line):
            if ch == '"':
                quoted = not quoted
            elif ch == ';' and not quoted:
                line = line[:i]
                break
        out.append(line)
    return re.sub(r'\{[^}]*\}', '', '\n'.join(out))


def function(src, name):
    m = re.search(r'^\s*(?:\w+(?:\[\])?\s+)?(?:Function|Event)\s+' + name + r'\(.*?^\s*End(?:Function|Event)', src, re.M | re.S | re.I)
    return m.group(0) if m else ''


def constant(src, name):
    m = re.search(r'Property\s+' + name + r'\s*=\s*("([^"]*)"|[-\d.]+)\s+AutoReadOnly', src)
    if not m:
        return None
    return m.group(2) if m.group(2) is not None else float(m.group(1))


def global_record(fid, editor_id):
    path = os.path.join(GLOBALS, f'{editor_id} - {fid}_{PLUGIN}.yaml')
    if not os.path.isfile(path):
        return None
    return read(path)


def setting(formid):
    data = json.loads(read(SETTINGS))
    return next((s for s in data['settings'] if s.get('variable', {}).get('formid', '').lower() == formid.lower()), None)


def hub_lw_state(hub):
    """The Hub's lw_state module, loaded on its own (it imports nothing else at load time), or None."""
    path = os.path.join(hub, 'server', 'living_world', 'lw_state.py')
    if not os.path.isfile(path):
        return None
    try:
        spec = importlib.util.spec_from_file_location('lw_state_check', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception as exc:  # a Hub that needs its package to load: the format check below still runs
        print(f'  note  the Hub reader could not be loaded alone ({exc.__class__.__name__}); format checked by pattern')
        return None


# ---------------------------------------------------------------------------

def together(hub):
    print('== times together')
    src = code('MAE_Together.psc')
    fact_key = re.search(r'FactKey\(\)[^\n]*\n\s*Return "([^"]+)"', src).group(1)
    check(fact_key.startswith('fact_'), f'fact key {fact_key} is a Hub fact key')
    m = re.search(r'Return lastDay \+ "(\|-1\|\d\|)([^"]+)" \+ TimesWord\(times\) \+ "([^"]*)"', function(src, 'Fact'))
    check(m is not None, 'Fact builds "<day>|-1|<priority>|<text>"')
    count = function(src, 'Count')
    check('IsChildActor' in count and 'Game.GetPlayer()' in count, 'Count never counts a child or the player')
    check('KeySkipped()' in count, 'Count keeps skipped scenes apart')
    start = function(src, 'StartNote')
    check('IsChildActor' in start and 'first time' in start, 'StartNote: first time said, nothing for a child')
    state = hub_lw_state(hub)
    if m and state is not None:
        sample = '40' + m.group(1) + m.group(2) + 'twice' + m.group(3)
        rows = state.game_facts({fact_key: sample}, 42)
        check(len(rows) == 1 and rows[0]['day'] == 40 and rows[0]['text'].endswith('the last time'),
              f'the Hub reads the fact: {rows}')
        check(state.fact_owner(fact_key) == 'OStim Expansion', f'the Hub counts {fact_key} as this module\'s')
        check(state.game_facts({fact_key: sample}, 42, installed={'Integration Hub'}) == [],
              'the Hub leaves the fact out when this module is not installed')
    live = code('MAE_Live.psc')
    summary = function(live, 'SendSummary')
    check('AfterScene()' in summary and summary.index('If !sexual') < summary.index('AfterScene()'),
          'a real scene is counted only when something sexual happened')
    check('MAE_Together.Count(partner, false)' in function(live, 'AfterScene'), 'a real scene counts as a real one')
    check('TogetherNotes()' in function(live, 'OnSceneChanged') and live.count('TogetherNotes()') == 2,
          'the note goes with the scene\'s first line only')
    ask = code('MAE_Ask.psc')
    check('MAE_Together.Count(akNpcs[i], true)' in function(ask, 'AfterSkip') and 'AfterSkip(akNpcs)' in function(ask, 'Skip'),
          'Skip counts a skipped scene')
    aff = code('MAE_Affection.psc')
    check('MAE_Together.WriteFact(npc, path)' in function(aff, 'OnNpcAdded'), 'the fact is written when she joins a talk')
    refresh = function(aff, 'Refresh')
    check('JsonUtil.JsonExists(path)' in refresh and 'LockFile()' in refresh and 'fileLock = false' in refresh,
          'Refresh writes only an existing NPC file, under the file lock')


def favourites(hub):
    print('== favourite positions on the character sheet')
    pos = code('MAE_Positions.psc')
    fact_key = constant(pos, 'FACT_FAVOURITES')
    check(fact_key == 'fact_mae_favourites', f'fact key {fact_key}')
    fact = function(pos, 'FavouritesFact')
    check('MAE_Text.IsChildActor(akNpc)' in fact and 'akNpc == PlayerRef' in fact, 'no line for a child or the player')
    check('Favourites(akNpc)' in fact and '"|-1|2|Favourite positions with " + PlayerRef.GetDisplayName() + ": "' in fact
          and 'list += ", " + fav[i]' in fact, 'the fact: "<day>|-1|2|Favourite positions with <player>: <name>, <name>."')
    write = function(pos, 'WriteFavourites')
    check('JsonUtil.UnsetStringValue(asPath, FACT_FAVOURITES)' in write and 'SameFact(' in write,
          'removed when none; not rewritten just for a new day')
    rate = function(pos, 'OnRateAdvanced')
    check('affection.Refresh(npc)' in rate and rate.index('matched > 0') < rate.index('affection.Refresh(npc)'),
          'a rating that matched writes the NPC file at once')
    aff = code('MAE_Affection.psc')
    check('Positions.WriteFavourites(npc, path)' in function(aff, 'OnNpcAdded'), 'written when she joins a talk')
    check('Positions.WriteFavourites(akNpc, path)' in function(aff, 'Refresh'), 'and at scene end (Refresh)')
    check('affection.Refresh(partner)' in code('MAE_Live.psc'), 'the scene end calls Refresh')
    state = hub_lw_state(hub)
    if state is not None:
        sample = '40|-1|2|Favourite positions with Inga: missionary, cowgirl.'
        check(state.fact_owner(fact_key) == 'OStim Expansion', 'the Hub counts it as this module\'s')
        check(state.game_facts({fact_key: sample}, 42, installed={'Integration Hub'}) == [],
              'the Hub leaves it out when this module is not installed')


def aftercare():
    print('== aftercare')
    src = code('MAE_Aftercare.psc')
    check('IsChildActor' in function(src, 'Open') and 'Game.GetPlayer()' in function(src, 'Open'), 'never opens for a child or the player')
    is_open = function(src, 'IsOpen')
    check('IsInCombat' in is_open and 'GetPlayer().IsInCombat' in is_open, 'a fight (hers or the player\'s) ends it')
    check('left > Seconds()' in is_open, 'a stamp from an earlier launch counts as closed')
    seconds = float(re.search(r'Function Seconds\(\) Global\s*\n\s*Return ([\d.]+)', src).group(1))
    check(60 <= seconds <= 300, f'the window is a few minutes ({seconds:.0f} s)')
    aff = code('MAE_Affection.psc')
    kinds = function(aff, 'KindsFor')
    check(re.search(r'IsIntimate\(akNpc\)\s*\n\s*Return StorageUtil\.GetStringValue\(akNpc, KEY_KINDS_INTIMATE', kinds) is not None
          and 'MAE_Aftercare.IsOpen(akNpc)' in kinds.split('KEY_KINDS_INTIMATE', 1)[1],
          'the window opens the close kinds, never the intimate ones')
    check('IntimateKind(asKind) && !Ask.IsIntimate(akNpc)' in function(aff, 'PickScene'), 'the intimate kinds still need the intimate standing')
    check('MAE_Aftercare.IsOpen(akNpc)' in function(aff, 'RequestScene'), 'the request honours the window')
    check('MAE_Aftercare.IsOpen(akNpc)' in function(aff, 'FactFor'), 'the fact names the kinds during the window')
    line = function(aff, 'AftercareLine')
    names = json.loads(read(AFF)).get('string', {})
    for kind in constant(read(os.path.join(SCRIPTS, 'MAE_Affection.psc')), 'AFTERCARE_KINDS').split(','):
        check(f'name_{kind}' in names, f'aftercare kind {kind} has a name in affection.json')
    check('KindsFor(akNpc)' in line, 'the aftercare line names only kinds she can share now')
    live = code('MAE_Live.psc')
    check('MAE_Aftercare.Close(actors[i])' in function(live, 'BeginScene'), 'a new scene closes the window')
    check('affection.Refresh(closed[i])' in function(live, 'CloseAftercare') and 'CloseAftercare()' in function(live, 'OnUpdate'),
          'files are rewritten when a window closes')
    check('MAE_Aftercare.OpenCount() > 0' in function(live, 'OnMenuClose'), 'windows from before a load are closed after it')
    check('sceneThread < 0' in function(live, 'WatchAftercare'), 'the aftercare check never replaces a running scene\'s poll')


def holding_up():
    print('== how she is holding up')
    src = code('MAE_Live.psc')
    raw = read(os.path.join(SCRIPTS, 'MAE_Live.psc'))
    poll = function(src, 'PollState')
    check('<= stateSaid[aiSlot]' in poll, 'told once per change, and only up')
    check('MAE_Text.ClimaxBusy(sceneThread)' in poll, 'not in the seconds around a climax')
    check('ConversationRunning()' in poll, 'only to a talk with the player')
    check('AddEvent(' in poll and 'SendLine(' not in poll and 'RequestTurn' not in poll, 'rides along, never asks for a turn')
    check(0 < constant(raw, 'WARM_MINUTES') < constant(raw, 'SPENT_MINUTES'), 'warm comes before spent')
    check('stateSaid = new int[6]' in function(src, 'BeginScene'), 'reset at each scene')


def place(ostim):
    print('== where it happened')
    raw = read(os.path.join(SCRIPTS, 'MAE_Live.psc'))
    types, words = constant(raw, 'PLACE_TYPES').split(','), constant(raw, 'PLACE_WORDS').split(',')
    check(len(types) == len(words), f'{len(types)} furniture types, {len(words)} phrases')
    check('bed' not in types and 'bedroll' in types, 'beds go by owner, a bedroll is just a bedroll')
    folder = os.path.join(ostim, 'SKSE', 'Plugins', 'OStim', 'furniture types')
    if os.path.isdir(folder):
        known = {f[:-5] for f in os.listdir(folder) if f.endswith('.json')}
        check(not set(types) - known, f'every type is an OStim furniture type: unknown {sorted(set(types) - known)}')
    else:
        print(f'  skip OStim furniture types not found at {folder}')
    src = code('MAE_Live.psc')
    check('PlacePhrase()' in function(src, 'SummaryLine'), 'the summary says where')
    bed = function(src, 'BedPhrase')
    for need in ('GetActorOwner', 'GetFactionOwner', 'LocTypeInn', 'PlayerRef.GetActorBase()'):
        check(need in bed, f'BedPhrase uses {need}')
    check('sceneFurniture = None' in function(src, 'BeginScene') and 'sceneFurniture = None' in function(src, 'TestSummary'),
          'no place left from an earlier scene')


def player_close():
    print('== the player close to climax')
    src = code('MAE_Live.psc')
    poll = function(src, 'PollPlayerClose')
    check('playerCloseSaid' in poll and 'playerCloseSaid = true' in poll, 'one roll per scene')
    check('BAND_CLOSE' in poll and 'MAE_TalkBandChance' in poll and 'MAE_TalkGap' in poll, 'same band, chance and gap as her own lines')
    check('playerCloseSaid = false' in function(src, 'BeginScene'), 'reset at each scene')


def scene_pace():
    print('== ScenePace')
    action = json.loads(read(os.path.join(ACTIONS, 'mantella_mae_scene_pace.json')))
    check(action['identifier'] == 'mantella_mae_scene_pace' and action['lw_gate'] == 'intimate+scene', 'action file: identifier and gate')
    check(action['radiant'] is False, 'action file: never in a radiant talk')
    params = action['parameters']
    src = code('MAE_Positions.psc')
    raw = read(os.path.join(SCRIPTS, 'MAE_Positions.psc'))
    check(constant(raw, 'ACTION_PACE') == action['identifier'] and 'ACTION_PACE, "OnPaceAdvanced"' in src, 'handler registered')
    step = function(src, 'PaceStep')
    check(all(f'"{w}"' in step for w in params['pace']['enum'] if w != 'same'), 'every pace word is handled')
    move = function(src, 'MoveExcitement')
    check(all(f'"{w}"' in move for w in params['excitement']['enum'] if w != 'same'), 'every excitement word is handled')
    handler = function(src, 'OnPaceAdvanced')
    for need in ('OActor.GetThreadID(npc) != threadID', 'npc == PlayerRef', 'MAE_Text.ChildInThread', 'MAE_Text.MinorInTalk',
                 'MAE_Text.IsAffectionThread', 'MAE_Text.ClimaxBusy(threadID)'):
        check(need in handler, f'handler checks {need}')
    check('ModifyExcitement(akNpc' in move and 'ModifyExcitement(PlayerRef' not in src, 'only her own excitement, never the player\'s')
    check(constant(raw, 'EXCITEMENT_CEILING') < 99, 'never pushes her into a climax by itself (below the climax guard\'s 99)')
    check(constant(raw, 'PACE_GAP') >= 15 and constant(raw, 'EXCITEMENT_GAP') >= 20, 'at most one pace step per 15 s, one excitement change per 20 s')
    change = function(src, 'ChangePace')
    check('PartnerSetsPace()' in change and 'GetMaxSpeed' in change and 'wanted < 0' in change, 'the pace follows the toggle and stays in the scene\'s speeds')
    check('0x000813' in function(src, 'PartnerSetsPace'), 'the toggle is global 0x813')
    check(global_record('000813', 'MAE_PartnerPace') is not None, 'global 0x813 MAE_PartnerPace is in the plugin YAML')
    check(setting('0x813') is not None, 'the toggle is on the MCM page')


def onlookers(hub):
    print('== someone walks in')
    src = code('MAE_Live.psc')
    poll = function(src, 'PollOnlookers')
    check('MAE_Text.ActorsAround(PlayerRef, ONLOOKER_RADIUS)' in poll, 'looks around the player, across cell borders too')
    child_at, toggle_at = poll.find('IsChildActor(someone)'), poll.find('ElseIf noticed')
    check(0 <= child_at < toggle_at, 'a child ends the scene whatever the setting')
    check('affection.StopThread(thread)' in function(src, 'EndForChild') and 'sceneThread = -1' in function(src, 'EndForChild'),
          'the scene is forgotten and stopped through the climax guard')
    check('SendLine' not in function(src, 'EndForChild'), 'no line about the child')
    end = function(src, 'EndForChild')
    check('Debug.Notification(' in end and end.find('StopThread(thread)') < end.find('Debug.Notification('), 'the player sees a HUD note after the stop (the stop is unchanged)')
    new = function(src, 'IsNewOnlooker')
    for need in ('onlookersSeen.Find(akActor) >= 0', 'GetSleepState() < 3', 'MAE_Text.InTalk(akActor)', 'CanNoticePlayer(akActor)', 'OActor.IsInOStim(akActor)'):
        check(need in new, f'an onlooker is new, awake, outside the talk and the scene, and sees the player: {need}')
    notice = function(src, 'CanNoticePlayer')
    check(0 <= notice.find('HasLOS(PlayerRef)') < notice.find('PlayerHidden()'), 'an onlooker needs line of sight first')
    check('PlayerRef.IsDetectedBy(akActor)' in notice, 'a hidden player is seen only by someone who detects them')
    hidden = function(src, 'PlayerHidden')
    check('PlayerRef.IsSneaking()' in hidden, 'sneaking counts as hidden')
    check('0x01EA6F, "Skyrim.esm"' in hidden and 'HasMagicEffectWithKeyword(invisible)' in hidden,
          'invisibility counts as hidden (MagicInvisibility, Skyrim.esm 0x01EA6F)')
    check('CanNoticePlayer' not in poll[:toggle_at], 'a child ends the scene whether or not it sees the player')
    child_line = next((line for line in poll.splitlines() if 'IsChildActor(someone)' in line), '')
    check('OnlookersNoticed() && !UnderCover()' in poll and 'UnderCover' not in child_line and 'noticed' not in child_line,
          'under the Hub\'s cover nobody is named; a child still ends the scene')
    cover = function(src, 'UnderCover')
    check('JsonUtil.Unload(COVER_PATH, false)' in cover and cover.find('Unload') < cover.find('GetFloatValue'),
          'the cover file is read fresh (the Hub writes it outside the game)')
    check('"until"' in cover and '"from"' in cover and 'Utility.GetCurrentGameTime()' in cover, 'the cover lasts its game time')
    check('InCoverPlace(PlayerRef.GetCurrentLocation())' in cover and 'JsonUtil.Save(COVER_PATH)' in cover,
          'leaving the place ends the cover for good')
    where = function(src, 'InCoverPlace')
    check('If place != ""' in where and 'akHere.GetName() == place' in where, 'a named location matches by name; an empty one never does')
    check('"hold_form"' in where and '"Skyrim.esm"' in where and 'hold.IsChild(akHere)' in where,
          'outdoors the cover holds the whole hold (the Hub\'s hold location, the same test as MLW_Channel)')
    effects_py = os.path.join(hub, 'server', 'living_world', 'effects.py')
    channel_psc = os.path.join(hub, 'Source', 'Scripts', 'MLW_Channel.psc')
    if os.path.exists(effects_py) and os.path.exists(channel_psc):
        hub_forms = {k: int(v, 16) for k, v in re.findall(r"'(\w+)': 0x([0-9A-Fa-f]+)", open(effects_py, encoding='utf-8').read().split('HOLD_FORMS = ', 1)[1].split('}', 1)[0])}
        game_forms = {k: int(v, 16) for k, v in re.findall(r'SetHold\(\d+, "(\w+)", 0x([0-9A-Fa-f]+)', open(channel_psc, encoding='utf-8').read())}
        check(hub_forms and hub_forms == game_forms, "the Hub's hold locations for a cover are the ones MLW_Channel uses")
    check('If PollOnlookers()' in function(src, 'OnUpdate'), 'the poll stops once the scene is ending')
    check(global_record('000814', 'MAE_Onlookers') is not None and setting('0x814') is not None, 'the toggle (0x814) is in the plugin YAML and the MCM')


def place_pick():
    print('== she picks the place')
    action = json.loads(read(os.path.join(ACTIONS, 'mantella_npc_sex.json')))
    place_param = action['parameters'].get('place', {})
    check('place' not in action['required'], 'place is optional')
    raw = read(os.path.join(SCRIPTS, 'MAE_Ask.psc'))
    types = constant(raw, 'PLACE_TYPES').split(',')
    check(set(place_param.get('enum', [])) == set(types) | {'here'}, f'place words {place_param.get("enum")} = furniture types {types} + here')
    src = code('MAE_Ask.psc')
    may = function(src, 'MayUse')
    check('GetActorOwner' in may and 'GetFactionOwner' in may and 'Return false' in may, 'furniture someone else owns is never used')
    start = function(src, 'StartAt')
    check(start.count('OThread.QuickStart(') == 2 and 'If thread < 0' in start, 'falls back to a start where they stand')
    scene = function(src, 'RequestScene')
    start_at = scene.find('StartAt(actors, akNpcs, asPlace)')
    last_check = scene.rfind('MAE_Text.MinorInTalk() || !MAE_Text.PlayerCanConsent()')
    check(0 <= last_check < start_at, 'the consent and child re-checks come before the start')
    check('OThread.QuickStart(' not in scene, 'no other start path in RequestScene')
    check(start.find('PartnerPicksPlace()') >= 0 and start.find('PartnerPicksPlace()') < start.find('PlaceFurniture('), 'the toggle is read before a bed or chair is searched')
    toggle = function(src, 'PartnerPicksPlace')
    check('0x000815' in toggle and '!setting ||' in toggle, 'the toggle is global 0x815, on when it cannot be read')
    record = global_record('000815', 'MAE_PartnerPlace')
    check(record is not None and 'Data: 1' in record, 'global 0x815 MAE_PartnerPlace is in the plugin YAML, on by default')
    check(setting('0x815') is not None and setting('0x815')['defaultValue'] is True, 'the toggle is on the MCM page, on by default')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--hub', default=os.path.join(os.path.dirname(REPO), 'Integration Hub'))
    ap.add_argument('--ostim', default='', help='an installed OStim Standalone, to check its furniture types too')
    a = ap.parse_args()
    together(a.hub)
    favourites(a.hub)
    aftercare()
    holding_up()
    place(a.ostim)
    player_close()
    scene_pace()
    onlookers(a.hub)
    place_pick()
    print(f'\n{len(fails)} failures')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
