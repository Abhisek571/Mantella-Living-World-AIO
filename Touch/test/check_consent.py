"""Offline checks for the touch rules (MLWT_Consent.psc) and their wiring (no game needed). The tables are read from
the script, so the ports below follow it.

1. Awwww's API: the compile stub is only in build/stubs (never shipped) and matches the API's signatures; the keys
   in the table are exactly Awwww's; events, the StopTouch action and its gate are wired.
2. When the rules are set: on aim (throttled, close only) and at a scene start, before any touch; a scene refused
   as a whole ends at once; Awwww forgets refusals on load, so this script's record goes too.
3. The decision (port of ApplyRules): children only pat, hug, boop (no switch); busy refuses every touch and the
   scene; tiers; privacy by trait; a marriage in crisis; disliked touches; every switch off leaves only the child
   rule; the first rule's reason wins; one refusal per reason group.
4. Escalation (port): annoy and end counts by tier, liking and a retry; the end ends the scene, starts the no-touch
   window and counts as a no; the annoy line is told live; ordinals.
5. Retry and preferences (port): a no within RETRY_SECONDS makes a retry, upsetting only with touch_upset; scores
   move a step per warm or angry scene, fade a step a week, cross into liked or disliked once.
6. Busy: the work keywords are the vanilla ones, Awwww's own scene does not count.
7. Switches: every key read is a row of the Hub's Annoyances table, and the rows name only keys the script reads.
8. Records: the quest runs MLWT_Consent with PlayerRef; the alias re-registers it on load.

usage: py -3 check_consent.py
Exit code 1 on any failure.
"""
import json, os, re, sys

TOUCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(TOUCH)
SCRIPTS = os.path.join(TOUCH, 'Source', 'Scripts')
fails = []


def read(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as f:
        return f.read()


def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok:
        fails.append(msg)


def body(src, header):
    start = src.find(header)
    if start < 0:
        return ''
    end_kw = 'EndEvent' if header.lstrip().startswith('Event') else 'EndFunction'
    return src[start:src.find(end_kw, start)]


SRC = read(SCRIPTS, 'MLWT_Consent.psc')
TOUCH_SRC = read(SCRIPTS, 'MLWT_Touch.psc')
AWWW_KEYS = ['pat', 'kiss', 'french', 'peck', 'chin', 'caress', 'poke', 'pinch', 'flick', 'boop', 'ears', 'hug', 'lap',
             'sit', 'feetup', 'thigh']  # the API's asWhat keys, groups left out

ROW = re.compile(r'SetTouch\((\d+), "(\w+)", (\d), (true|false), (true|false), (\d+), (\d+), "([^"]*)", "([^"]*)", "([^"]*)", "([^"]*)"\)')
TABLE = {m[1]: dict(i=int(m[0]), tier=int(m[2]), intimate=m[3] == 'true', child=m[4] == 'true', annoy=int(m[5]),
                    end=int(m[6]), part=m[7], done=m[8], noun=m[9], plural=m[10]) for m in ROW.findall(SRC)}
KEYS = sorted(TABLE, key=lambda k: TABLE[k]['i'])
REL = dict(zip(re.findall(r'relNames\[\d\] = "(\w+)"', SRC), map(int, re.findall(r'relTiers\[\d\] = (\d)', SRC))))


def prop(name):
    found = re.search(rf'(?:int|float|string) Property {name} = ("?)([^"\s]+)\1 AutoReadOnly', SRC)
    return found.group(2) if found else None


def check_api():
    print('1. Awwww API')
    stub = os.path.join(TOUCH, 'build', 'stubs', 'Awww.psc')
    check(os.path.isfile(stub), 'the Awww stub is in build/stubs')
    check(not os.path.isfile(os.path.join(SCRIPTS, 'Awww.psc')), 'the stub is not in Source/Scripts (never shipped)')
    text = read(stub)
    for sig in ('bool Function Refuse(Actor akActor, string asWhat = "", string asReason = "", float afSeconds = 0.0) global native',
                'bool Function Allow(Actor akActor, string asWhat = "") global native',
                'bool Function Interrupt(Actor akActor, string asReason = "", bool abEndScene = false) global native'):
        check(sig in text, 'stub signature as in the API: ' + sig.split('(')[0].split()[-1])
    ignore = read(TOUCH, '.gitignore')
    check('!build/stubs/' in ignore, 'build/stubs stays in the repository')
    check(KEYS == AWWW_KEYS, f'the table holds exactly Awwww\'s 16 keys in order: {KEYS}')
    reg = body(SRC, 'Function Register()')
    for event, handler in (('Awww_SceneStarted', 'OnAwwwSceneStarted'), ('Awww_TouchStarted', 'OnAwwwTouchStarted')):
        check(f'RegisterForModEvent("{event}", "{handler}")' in reg and f'Event {handler}(string asEventName, string asArgs, float' in SRC,
              f'{event} is heard with the mod event signature')
    action = prop('ACTION_STOP')
    path = os.path.join(TOUCH, 'SKSE', 'Plugins', 'MantellaSoftware', 'data', 'actions', action + '.json')
    check(os.path.isfile(path), 'the StopTouch action file exists')
    data = json.loads(read(path))
    check(data['identifier'] == action and data['name'] == 'StopTouch', 'action identifier matches the script')
    check(data.get('lw_gate') == 'awww=1', 'StopTouch is offered only while the npc file says awww=1')
    check(not data.get('parameters') and data['enabled'] and not data['radiant'], 'no parameters, on, not in radiant talks')
    check('"MantellaConversation_Advanced_Action_" + ACTION_STOP' in reg and '"MantellaConversation_Action_" + ACTION_STOP' in reg,
          'both Mantella action events are heard')
    check('ModEvent.PushString(handle, ACTION_STOP)' in body(SRC, 'Function ActionDone'), 'the action is answered as done')
    stop = body(SRC, 'Function StopTouch')
    check('akNpc != Touch().AwwwTarget(None)' in stop and 'Return' in stop, 'stop only acts on the NPC in the scene')
    mark = body(SRC, 'Function MarkInScene')
    check('JsonUtil.SetIntValue(path, "awww", value)' in mark and '!JsonUtil.JsonExists(path)' in mark,
          'the field is written only to a file that exists, unless asked to create it')
    check('MarkInScene(akNpc, false)' in body(SRC, 'string Function SceneOver'), 'the scene end clears the field')
    check('MarkInScene(marked, false)' in reg, 'a load clears a field left at 1')
    check('MarkInScene(npc, true, true)' in body(SRC, 'Event OnNpcAdded'), 'a join during the scene writes the field')
    hub_filter = read(REPO, 'Integration Hub', 'server', 'living_world', 'action_filter.py')
    check('#   awww ' in hub_filter, 'the Hub documents the awww field')


def check_when():
    print('2. when the rules are set')
    aim = body(SRC, 'Event OnCrosshairRefChange')
    check('RegisterForCrosshairRef()' in body(SRC, 'Function Register()'), 'aiming is heard')
    check('PlayerRef.GetDistance(npc) > AIM_RANGE' in aim and 'AIM_EVERY' in aim and 'ApplyRules(npc, "", false)' in aim,
          'aim: close only, throttled, then the rules')
    start = body(SRC, 'Event OnAwwwSceneStarted')
    check(start.find('ApplyRules(npc, rel, lover)') < start.find('Awww.Interrupt(npc, sceneReason, true)'),
          'scene start: rules first, then a refused scene ends at once')
    check(float(prop('REFUSAL_SECONDS')) <= 120.0, 'rule refusals are short-lived and set again')
    check('ForgetRefusals()' in body(SRC, 'Function Register()'), 'after a load the record of refusals goes')
    alias = read(SCRIPTS, 'MLWT_PlayerAlias.psc')
    check('as MLWT_Consent' in alias and 'consent.Register()' in alias, 'the player alias re-registers the rules on load')
    refresh = body(SRC, 'Function Refresh')
    check(0 <= refresh.find('Awww.Allow(akNpc, before)') < refresh.find('Awww.Refuse('), 'old refusals lifted before new ones')
    check('REFUSAL_SECONDS)' in refresh, 'every rule refusal is timed')
    apply = body(SRC, 'string Function ApplyRules')
    order = [apply.find(s) for s in ('ChildReason()', 'BusyReason(akNpc)', 'ConsentReasons(', 'PrivacyReasons(',
                                     'PreferenceReasons(', 'Refresh(', 'NoTouchLeft(')]
    check(all(i >= 0 for i in order) and order == sorted(order), 'order: child, busy, consent, privacy, preferences, then the window')
    check(re.search(r'If minor\s+SetReasons\(reasons, ChildReason\(\), "child"\)', apply) is not None, 'the child rule has no switch')
    check('!minor && On("touch_consent")' in apply and '!minor && On("touch_privacy")' in apply, 'a child skips the adult rules')
    check(all(TABLE[k]['child'] == (k in ('pat', 'hug', 'boop')) for k in KEYS), 'a child: only pat, hug and boop')
    touch_ev = body(SRC, 'Event OnAwwwTouchStarted')
    check('touch.IsMinor(npc) && !keyChildOk[i]' in touch_ev and 'Awww.Interrupt(npc, ChildReason())' in touch_ev,
          'a child touch that slipped through is stopped')


# --- port of ApplyRules ------------------------------------------------------------------------------------------------
def decide(minor=False, busy='', tier=0, crisis=False, trait=1, private=True, prefs=None, off=(), window=0.0):
    """Port: {key: reason} for the refused keys, and the scene's reason."""
    prefs = prefs or {}
    on = lambda key: key not in off
    reasons = dict.fromkeys(KEYS, '')

    def fill(reason, which):
        for k in KEYS:
            if reason and not reasons[k] and (which == 'all' or (which == 'child' and not TABLE[k]['child'])):
                reasons[k] = reason
    if minor:
        fill('child', 'child')
    scene = ''
    if on('touch_busy'):
        scene = busy
        fill(busy, 'all')
    if not minor and on('touch_consent'):
        for k in KEYS:
            if not reasons[k] and TABLE[k]['tier'] > tier:
                needed = TABLE[k]['tier']
                reasons[k] = 'crisis' if crisis and needed >= 3 else ('partner' if needed >= 3 else 'friend')
    if not minor and on('touch_privacy'):
        intimate_left = any(TABLE[k]['intimate'] and not reasons[k] for k in KEYS)
        needs = trait == 0 or (trait == 1 and tier < 3)
        if intimate_left and needs and not private:
            for k in KEYS:
                if not reasons[k] and TABLE[k]['intimate']:
                    reasons[k] = 'shy' if trait == 0 else 'watched'
    if on('touch_preferences'):
        for k in KEYS:
            if not reasons[k] and prefs.get(k, 0) <= int(prop('PREF_DISLIKED')):
                reasons[k] = 'dislike'
    if window > 0 and not scene:
        scene = 'window'
    return {k: r for k, r in reasons.items() if r}, scene


def check_decision():
    print('3. the decision')
    r, scene = decide(minor=True, tier=3)
    check(set(KEYS) - set(r) == {'pat', 'hug', 'boop'} and not scene, 'a child, even rated a partner: pat, hug, boop only')
    r, _ = decide(minor=True, off=('touch_busy', 'touch_consent', 'touch_privacy', 'touch_preferences', 'touch_escalation'))
    check(set(KEYS) - set(r) == {'pat', 'hug', 'boop'}, 'the child rule holds with every switch off')
    r, scene = decide(busy='She is fighting.', tier=3)
    check(len(r) == 16 and scene == 'She is fighting.' and set(r.values()) == {'She is fighting.'}, 'busy refuses everything and the scene')
    r, scene = decide(busy='She is working.', tier=3, off=('touch_busy',))
    check(not scene and not r, 'busy off: a partner at work allows everything')
    r, _ = decide(tier=0)
    check(set(KEYS) - set(r) == {'pat', 'poke', 'boop', 'ears'}, 'a stranger: pat, poke, boop and ears')
    r, _ = decide(tier=1)
    check(set(KEYS) - set(r) == {'pat', 'poke', 'boop', 'ears', 'caress', 'pinch', 'flick', 'hug'}, 'a friend adds caress, pinch, flick, hug')
    check(r['kiss'] == 'partner' and r['chin'] == 'partner', 'a kiss or a chin touch needs a partner')
    r, _ = decide(tier=3)
    check(not r, 'a partner, in private, normal trait: everything')
    r, _ = decide(tier=3, private=False)
    check(not r, 'a partner of normal trait does not mind onlookers')
    r, _ = decide(tier=3, private=False, trait=0)
    intimate = {k for k in KEYS if TABLE[k]['intimate']}
    check(set(r) == intimate and set(r.values()) == {'shy'}, 'a shy partner: no intimate touch with onlookers')
    check(intimate == {'kiss', 'french', 'peck', 'lap', 'feetup', 'thigh'}, f'intimate = kisses, lap, thigh, feet up: {sorted(intimate)}')
    r, _ = decide(tier=3, private=False, trait=2)
    check(not r, 'a bold partner never needs privacy')
    r, _ = decide(tier=1, crisis=True)
    check(r['kiss'] == 'crisis' and 'hug' not in r, 'a marriage in crisis: friendly touches only, said so')
    r, _ = decide(tier=3, prefs={'poke': -3, 'boop': -2})
    check(r == {'poke': 'dislike'}, 'only a touch at the dislike mark is refused')
    r, _ = decide(tier=3, prefs={'poke': -5}, off=('touch_preferences',))
    check(not r, 'preferences off: nothing refused for a dislike')
    r, _ = decide(busy='She is fighting.', minor=True)
    check(all(v == 'child' for k, v in r.items() if not TABLE[k]['child']) and r['pat'] == 'She is fighting.', 'the first rule\'s reason wins')
    _, scene = decide(tier=3, window=60.0)
    check(scene == 'window', 'the no-touch window refuses the scene')
    check(REL == {'stranger': 0, 'guard': 0, 'friend': 1, 'follower': 2, 'spouse': 3, 'wife': 3}, f'Awwww rel words and tiers: {REL}')
    tier = body(SRC, 'int Function Tier(')
    check('maras == 2 || maras == 3' in tier and 'maras == 4 && tier > TIER_FRIEND' in tier, 'Relationships: engaged or married a partner, crisis a friend')
    check('NpcFileInt(akNpc, "maras")' in tier and 'JsonUtil.JsonExists(path)' in body(SRC, 'int Function NpcFileInt'),
          'Relationships is read from the npc file only when it is there (no dependency)')
    check('Game.GetFormFromFile(0x000823, HUB_PLUGIN) as MLW_Channel' in body(SRC, 'string Function NpcPath'), 'the npc file name comes from the Hub')
    grouping = body(SRC, 'Function Refresh')
    check('FirstWithReason(akReasons, reason) == i' in grouping, 'one Refuse per reason group')
    trait = body(SRC, 'int Function TraitFrom')

    def trait_from(confidence, form_id):
        if confidence <= 1:
            return 0
        if confidence >= 4:
            return 2
        roll = (form_id & 0x7FFFFFFF) % 6
        return 0 if roll == 0 else 2 if roll == 1 else 1
    check('aiConfidence <= 1' in trait and 'aiConfidence >= 4' in trait and '% 6' in trait, 'trait from Confidence, else the form id')
    counts = [trait_from(2, i) for i in range(6000)]
    check(counts.count(0) == counts.count(2) == 1000, 'average confidence: one in six shy, one in six bold')
    check(trait_from(0, 5) == 0 and trait_from(4, 0) == 2, 'cowardly is shy, foolhardy is bold')


def ordinal(n):
    if 11 <= n % 100 <= 13:
        return f'{n}th'
    return f'{n}' + {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')


def thresholds(key, tier, liked=False, retry=False):
    annoy, end = TABLE[key]['annoy'], TABLE[key]['end']
    if end <= 0:
        return None
    scale = 0.5 if tier == 0 else 2.0 if tier == 3 else 1.0
    if liked:
        scale *= 2.0
    annoy = min(max(int(annoy * scale), 1), 1000)
    end = min(max(int(end * scale), 2), 1000)
    if retry:
        annoy, end = 1, min(max(end // 3, 2), 1000)
    return annoy, end


def check_escalation():
    print('4. escalation')
    check(thresholds('poke', 1) == (5, 10), 'a friend: the 5th poke annoys, the 10th ends it')
    check(thresholds('poke', 0) == (2, 5), 'a stranger bears half')
    check(thresholds('poke', 3) == (10, 20), 'a partner twice as much')
    check(thresholds('poke', 3, liked=True) == (20, 40), 'a liked touch twice again')
    check(thresholds('poke', 1, retry=True) == (1, 3), 'a retry: annoyed at once, ends at a third')
    check(thresholds('kiss', 3) is None and thresholds('hug', 1) is None, 'kisses and hugs never escalate')
    check(all(TABLE[k]['annoy'] < TABLE[k]['end'] for k in KEYS if TABLE[k]['end']), 'annoy always comes before the end')
    esc = body(SRC, 'Function Escalate(')
    check('aiCount == endAt' in esc and 'EndForNow(' in esc and 'aiCount == annoyAt' in esc and 'TellLive(' in esc,
          'the end count ends it, the annoy count is told live')
    check('Clamp(endAt / 3, 2, 1000)' in esc and 'annoyAt = 1' in esc, 'retry thresholds as ported')
    end = body(SRC, 'Function EndForNow')
    check(all(s in end for s in ('Awww.Interrupt(akNpc, reason, true)', 'StartNoTouch(akNpc, reason)', 'RecordNo(akNpc)', 'KEY_END_NOTE')),
          'ending: the whole scene, the no-touch window, a no, the note for the line')
    check('Awww.Refuse(akNpc, "all", asReason, NO_TOUCH_SECONDS)' in body(SRC, 'Function StartNoTouch'), 'the window refuses every touch for a while')
    check(float(prop('NO_TOUCH_SECONDS')) <= 300.0, 'the window is short')
    check([ordinal(n) for n in (1, 2, 3, 4, 10, 11, 12, 13, 21, 22, 112)] ==
          ['1st', '2nd', '3rd', '4th', '10th', '11th', '12th', '13th', '21st', '22nd', '112th'], 'ordinals')
    papyrus = body(SRC, 'string Function Ordinal')
    check('lastTwo >= 11 && lastTwo <= 13' in papyrus, 'Ordinal handles 11th to 13th')
    line = 'Hadvar has ' + TABLE['poke']['done'].replace("@'s", "Lydia's") + ' 5 times now. She is getting annoyed.'
    check(line == "Hadvar has poked Lydia's cheek 5 times now. She is getting annoyed.", 'annoy line: ' + line)
    check('If aiCount <= 1' in body(SRC, 'string Function AnnoyLine'), 'no "1 times": a retry\'s first touch has its own line')
    check(all('@' in TABLE[k]['done'] for k in KEYS), 'every done text names the NPC through "@"')


def faded(score, days, fade=7.0, limit=5):
    steps = int(days / fade) if days > 0 else 0
    return min(max(score - steps, 0), limit) if score > 0 else min(max(score + steps, -limit), 0)


def check_learning():
    print('5. retry and preferences')
    retry = body(SRC, 'Function NoteRetry')
    check('If !On("touch_retry")' in retry and 'since > RETRY_SECONDS' in retry, 'a retry needs the switch and a recent no')
    check(retry.find('On("touch_upset")') < retry.find('Touch().Score(akNpc, -1.0)'), 'it costs care only with touch_upset')
    check('since < 0.0' in retry, 'a no from a later save is not a retry')
    over = body(SRC, 'string Function SceneOver')
    check('"enough"' in over and 'RecordNo(akNpc)' in over, 'pulling away counts as a no')
    check(over.find('KEY_END_NOTE)') < over.find('KEY_RETRY) > 0') < over.find('Learn('), 'one note: how it ended, else a retry, else learned')
    check(faded(-4, 6.9) == -4 and faded(-4, 7.0) == -3 and faded(-4, 100) == 0 and faded(3, 14) == 1, 'scores fade a step a week')
    check('steps = (afDays / PREF_FADE_DAYS) as int' in body(SRC, 'int Function Faded'), 'Faded as ported')
    learn = body(SRC, 'string Function Learn')
    check('afMoodWeight == 0.0' in learn and 'Clamp(before + stepBy, -PREF_LIMIT, PREF_LIMIT)' in learn, 'a step per scene, capped; a neutral end teaches nothing')
    note = body(SRC, 'string Function PreferenceNote')
    check('aiBefore > PREF_DISLIKED && aiAfter <= PREF_DISLIKED' in note and 'aiBefore < PREF_LIKED && aiAfter >= PREF_LIKED' in note,
          'the note comes once, when the mark is crossed')
    check('Not the " + asPart + " again."' in body(SRC, 'string Function DislikeReason'), 'a disliked touch: "Not the cheek again."')
    check(TABLE['poke']['plural'] == 'cheek pokes' and all(TABLE[k]['plural'] for k in KEYS), 'every touch has a plural for the note')
    check("Consent().SceneOver(npc, asSummary, MoodWeight(" in body(TOUCH_SRC, 'Event OnAwwwEnded'), 'the scene line asks for the note')
    awww_end = body(TOUCH_SRC, 'Event OnAwwwEnded')
    check(awww_end.find('SceneOver') < awww_end.find('IsMinor(npc)'), 'the scene state is cleared for children too')
    check('line += consentNote + HistoryNote' in awww_end, 'the note joins the line')


def prefs_text(scores, liked=3, disliked=-3, shown=4):
    """Port of PreferencesText: table order, at most shown of each, "a, b and c"."""
    def join(parts):
        return parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' and ' + parts[-1]
    likes = [TABLE[k]['plural'] for k in KEYS if scores.get(k, 0) >= liked][:shown]
    dislikes = [TABLE[k]['plural'] for k in KEYS if scores.get(k, 0) <= disliked][:shown]
    parts = (['Likes ' + join(likes)] if likes else []) + (['dislikes ' + join(dislikes)] if dislikes else [])
    text = '; '.join(parts)
    return (text[0].upper() + text[1:] + '.') if text else ''


def check_sheet_preferences():
    print('9. preferences on the character sheet')
    check(prop('FACT_PREFS') == 'fact_mlwt_prefs' and prop('PREFS_SHOWN') == '4', 'the fact key and at most 4 of each')
    hub = read(REPO, 'Integration Hub', 'server', 'living_world', 'lw_state.py')
    check("('fact_mlwt_', 'Touch')" in hub, 'the Hub counts fact_mlwt_ as Touch\'s (dropped without Touch)')
    over = body(SRC, 'string Function SceneOver')
    check(0 <= over.find('Learn(akNpc') < over.find('WritePreferences(akNpc)'), 'rebuilt at every scene end, after learning')
    write = body(SRC, 'Function WritePreferences')
    check('Touch().IsMinor(akNpc)' in write and 'On("touch_preferences")' in write, 'no line for a child or with preferences off')
    check('!JsonUtil.JsonExists(path)' in write, 'written only to an NPC file that exists')
    check('JsonUtil.UnsetStringValue(path, FACT_PREFS)' in write and 'JsonUtil.Save(path)' in write, 'removed when empty, saved')
    check('"|-1|2|"' in body(SRC, 'string Function PreferencesFact'), 'the Hub fact form "<day>|-1|2|<text>"')
    text = body(SRC, 'string Function PreferencesText')
    check('"Likes " + liked + "; dislikes " + disliked + "."' in text and '"Dislikes " + disliked + "."' in text
          and '"Likes " + liked + "."' in text, 'the wording: likes; dislikes')
    pick = body(SRC, 'string Function PreferenceList')
    check('n < PREFS_SHOWN' in pick and 'score >= PREF_LIKED' in pick and 'score <= PREF_DISLIKED' in pick
          and 'Preference(akNpc, touchKeys[i])' in pick and 'keyPlural[i]' in pick, 'the faded scores pick the plurals')
    got = prefs_text({'pat': 3, 'boop': 5, 'pinch': -3, 'hug': 2})
    check(got == 'Likes head pats and nose boops; dislikes cheek pinches.', 'port: ' + got)
    check(prefs_text({'pinch': -4}) == 'Dislikes cheek pinches.' and prefs_text({}) == '', 'only dislikes; nothing')
    check(prefs_text({k: 5 for k in KEYS}).count(',') == 2, 'at most 4 likes named')


def check_busy():
    print('6. busy')
    ids = set(int(x, 16) for x in re.findall(r'workKeywordIds\[\d+\] = 0x([0-9A-F]+)', SRC))
    vanilla = {0x088105, 0x088108, 0x0ADB78, 0x0F46CE, 0x0A5CCE, 0x07866A, 0x0A5CB3, 0x0EB60B, 0x0CAE0A, 0x0D932E,
               0x09C6C3, 0x0727A0, 0x02A40B, 0x06E2A3, 0x09C6DE, 0x068ADA, 0x072DFB, 0x088107, 0x0A82C3, 0x0613A8,
               0x0C432A, 0x0C4329}  # read from Skyrim.esm's keywords
    check(ids == vanilla, 'work furniture keywords are the vanilla ones')
    claims = read(TOUCH, 'README.md') + read(TOUCH, 'CHANGELOG.md').split('## 1.0.0', 1)[1]
    check('IsEating' not in SRC and 'GetPackageType' not in SRC and ', eating' not in claims,
          'eating is no reason and not claimed (Eat packages also run whole evenings at an inn)')
    busy = body(SRC, 'string Function BusyWith')
    for need in ('IsInCombat()', 'IsBleedingOut()', 'InOtherScene(akNpc)', 'IsWorking(akNpc)', 'OnGuardDuty(akNpc)'):
        check(need in busy, 'busy: ' + need)
    check('current.GetOwningQuest() != awwwQuest' in body(SRC, 'bool Function InOtherScene'), 'Awwww\'s own scene is not busy')
    guard = body(SRC, 'bool Function OnGuardDuty')
    check('!akNpc.IsPlayerTeammate()' in guard and 'GetSitState() == 0' in guard, 'a follower guard or a seated one is off duty')


def check_switches():
    print('7. switches')
    used = set(re.findall(r'On\("(touch_\w+)"\)', SRC)) | set(re.findall(r'"(touch_earshot)"', TOUCH_SRC))
    rows = read(REPO, 'Integration Hub', 'Source', 'Scripts', 'MLW_Annoyances.psc')
    listed = dict((key, group) for group, key in re.findall(r'"(\w+)\|json\|" \+ TJ \+ "\|(touch_\w+)\|1"', rows))
    check(used == set(listed), f'switches read == Annoyances rows: {sorted(used ^ set(listed))}')
    check('string TJ = "Mantella Living World - Touch.esp|MantellaLivingWorld/touch_settings.json"' in rows, 'the rows name Touch\'s file')
    check(prop('SETTINGS') == 'MantellaLivingWorld/touch_settings.json', 'the script reads the same file')
    check(listed.get('touch_upset') == 'favour' and listed.get('touch_earshot') == 'hearing'
          and all(listed[k] == 'scenes' for k in listed if k not in ('touch_upset', 'touch_earshot')),
          'groups: refusals under scenes, care loss under favour, earshot under talk limits')
    check('JsonUtil.GetIntValue(SETTINGS, asKey, 1) != 0' in body(SRC, 'bool Function On('), 'a missing switch is on')


def check_records():
    print('8. records')
    rec = read(TOUCH, 'tools', 'make_records.py')
    check(r'- Name: MLWT_Consent\n    Properties:' in rec and r'Name: PlayerRef\n      Object: 000014:Skyrim.esm\n  FileName' in rec,
          'make_records: the quest runs MLWT_Consent with PlayerRef')
    quest = read(TOUCH, 'esp', 'Quests', 'MLWT_QuestTouch - 000800_Mantella Living World - Touch.esp.yaml')
    check('- Name: MLWT_Consent' in quest, 'the YAML is regenerated')
    check(not re.search(r'^\s*(?:Quest|ObjectReference|Form)\s+(awww|furniture)\b', SRC + TOUCH_SRC, re.M | re.I),
          'no local variable named like a script or type (awww, furniture)')


def main():
    check_api()
    check_when()
    check_decision()
    check_escalation()
    check_learning()
    check_sheet_preferences()
    check_busy()
    check_switches()
    check_records()
    print(f'\n{len(fails)} failure(s)')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
