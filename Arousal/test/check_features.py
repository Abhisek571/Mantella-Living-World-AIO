"""Offline checks for the Arousal module (no game needed): settings keys, the touch-arousal table, the public rule for
exhibitionists, the "in no mood" gate on raises, event registration and line endings.

usage: python check_features.py [<Arousal module folder>]
"""
import json, os, re, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, 'Source', 'Scripts', 'MantellaOSLA_Main.psc')
SETTINGS = os.path.join(ROOT, 'SKSE', 'Plugins', 'StorageUtilData', 'MantellaOSLA', 'settings.json')
SECTION = {'GetIntValue': 'int', 'GetFloatValue': 'float', 'StringListHas': 'stringList', 'StringListCount': 'stringList',
           'StringListGet': 'stringList'}
# Read with a default on purpose and not shipped in the file.
UNSHIPPED = {('stringList', 'insatiable')}

passed = failed = 0


def check(label, ok, detail=''):
    global passed, failed
    if ok:
        passed += 1
        print('PASS', label)
    else:
        failed += 1
        print('FAIL', label, detail)


def read(path):
    with open(path, encoding='utf-8', newline='') as f:
        return f.read()


def function_body(source, name):
    match = re.search(r'^(?:\w+(?:\[\])? )?(?:Function|Event) ' + name + r'\(.*?^End(?:Function|Event)', source,
                      re.M | re.S | re.I)
    return match.group(0) if match else ''


def property_text(source, name):
    match = re.search(r'string Property ' + name + r' = "([^"]*)"', source)
    return match.group(1) if match else ''


def touch_arousal(source, summary):
    """The same rule as TouchArousal in the script, driven by the script's own mood lists and step."""
    step = float(re.search(r'float Property KissStep = ([\d.]+)', source).group(1))
    fields = dict(part.split('=', 1) for part in summary.split(';') if '=' in part)
    mood = ';' + fields.get('mood', '') + ';'
    if mood in property_text(source, 'ANGRY_MOODS'):
        return -2.0 * step
    if mood not in property_text(source, 'WARM_MOODS'):
        return 0.0
    amount = 0.0
    if int(fields.get('kisses', 0)) + int(fields.get('pecks', 0)) > 0:
        amount += step
    if int(fields.get('french', 0)) > 0:
        amount += step
    if amount > 0 and mood in property_text(source, 'PEAK_MOODS'):
        amount += step
    return amount


def reluctant_raise(blocked, amount, share):
    """ReluctantRaise: a blocked NPC gets the share (kept within 0..1) of a raise, others all of it."""
    if not blocked:
        return amount
    return amount * min(max(share, 0.0), 1.0)


def main():
    source = read(MAIN)
    settings = json.loads(read(SETTINGS))

    # every settings key the script reads is in the shipped file, in the right section
    used = set(re.findall(r'JsonUtil\.(\w+)\(SETTINGS_FILE, "(\w+)"[,)]', source))
    missing = sorted(f'{SECTION[fn]}/{key}' for fn, key in used if fn in SECTION and (SECTION[fn], key) not in UNSHIPPED
                     and key not in settings.get(SECTION[fn], {}))
    check('every settings key read is shipped', not missing, missing)
    for key in ('touch_arousal', 'mood_blockers', 'exhibitionists_in_public', 'couple_glances', 'seen_undressed'):
        check(f'toggle {key} ships on', settings['int'].get(key) == 1)
    check('combat window is short', 0 < settings['float'].get('combat_hours', 0) <= 1.0)
    check('vampirism is not an illness anyone sees', 'Sanguinare Vampiris' in settings['stringList'].get('disease_ignore', []))

    # touch session -> arousal change
    cases = {'kisses=1;french=1;mood=melting': 15.0, 'pecks=2;mood=smiling': 5.0, 'french=1;mood=relaxed': 5.0,
             'kisses=3;mood=curious': 0.0, 'gentle=4;mood=blissful': 0.0, 'pokes=3;mood=furious': -10.0,
             'kisses=1;mood=had enough': -10.0, 'kisses=1': 0.0, '': 0.0}
    for summary, want in cases.items():
        got = touch_arousal(source, summary)
        check(f'touch "{summary}" -> {want:+}', got == want, f'got {got}')
    touch = read(os.path.join(os.path.dirname(ROOT), 'Touch', 'Source', 'Scripts', 'MLWT_Touch.psc')) \
        if os.path.isfile(os.path.join(os.path.dirname(ROOT), 'Touch', 'Source', 'Scripts', 'MLWT_Touch.psc')) else ''
    if touch:  # the Awwww moods the Touch module knows: each one is warm, angry or deliberately neutral (curious)
        moods = re.findall(r'SetMood\(\d+, "([^"]+)"', touch)
        known = property_text(source, 'WARM_MOODS') + property_text(source, 'ANGRY_MOODS')
        unknown = [m for m in moods if f';{m};' not in known and m != 'curious']
        check('every Awwww mood is placed', moods and not unknown, unknown)
    check('touch raise is capped once a game hour', 'SinceStamp(npc, KEY_KISS_AT, now) >= 1.0 / 24.0' in source)
    check('touch skips strangers and children',
          'IsMinor(npc) || GetStanding(npc) == STANDING_STRANGER' in function_body(source, 'OnAwwwEnded'))
    check('Awwww end event registered', 'RegisterForModEvent(EVENT_AWWW_ENDED, "OnAwwwEnded")' in source
          and property_text(source, 'EVENT_AWWW_ENDED') == 'Awww_SceneEnded')
    check('Awwww handler has the string/float/form signature',
          re.search(r'Event OnAwwwEnded\(string \w+, string \w+, float \w+, Form \w+\)', source) is not None)

    # exhibitionists and the public rule
    tier = function_body(source, 'TierFor')
    check('TierFor uses PublicHushes, not InPublic', 'PublicHushes(akActor)' in tier and 'InPublic(' not in tier)
    hushes = function_body(source, 'PublicHushes')
    check('exhibitionist checked before the bystander scan',
          hushes.find('IsExhibitionist') >= 0 and hushes.find('IsExhibitionist') < hushes.find('InPublic('))
    check('duty and spouse still hush exhibitionists', 'IsOnDuty(akActor) || SpouseNearby(akActor) || PublicHushes' in tier)
    check('couple partner is not their own bystander', 'other != akAlso' in function_body(source, 'InPublic'))

    # in no mood
    shift = function_body(source, 'ShiftArousal')
    check('no mood is not a hard gate: raises are only made smaller', 'MoodBlocker(npc) != ""' not in shift
          and 'amount = ReluctantRaise(npc, amount)' in shift and 'amount > 0.0 && !AllowsIntimacy(npc)' in shift)
    check('cooling is never reduced', re.search(r'if amount > 0\.0\r?\n\t+amount = ReluctantRaise', shift) is not None)
    reluctant = function_body(source, 'ReluctantRaise')
    check('reluctance reads mood_blockers through MoodBlocker and the share setting',
          'MoodBlocker(akNpc) == ""' in reluctant and '"mood_raise_share", 0.5' in reluctant)
    check('the share is kept within 0 and 1', 'share < 0.0' in reluctant and 'share > 1.0' in reluctant)
    check('mood_raise_share ships as half', settings['float'].get('mood_raise_share') == 0.5)
    for share, raise_, expected in ((0.5, 10.0, 5.0), (0.0, 10.0, 0.0), (2.0, 10.0, 10.0), (-1.0, 10.0, 0.0)):
        check(f'reluctant raise model share={share}', reluctant_raise(True, raise_, share) == expected)
    check('in the mood: the whole raise', reluctant_raise(False, 10.0, 0.5) == 10.0)
    check('the reason is still told, as reluctance', 'would need some persuading' in function_body(source, 'BlockedLine'))
    blocker = function_body(source, 'MoodBlocker')
    for part in ('IsInCombat', 'GetActorValuePercentage("Health") < 0.5', 'DiseaseName', 'KEY_GRIEF_UNTIL'):
        check(f'mood blocker reads {part}', part in blocker)
    check('no peak begging while in no mood', 'if blocker == ""\r\n\t\tpeakLine = PeakLongLine(slot)' in source)
    check('cause told only on a rise',
          re.search(r'if band > oldBand\r\n\t+line \+= CauseText\(slot\)', function_body(source, 'LevelLine')) is not None)

    # seen undressed: strangers only, once
    check('seen undressed only for strangers', 'if stranger\r\n\t\tNoteSeenUndressed(slot)' in source)
    seen = function_body(source, 'NoteSeenUndressed')
    check('seen undressed told once', 'KEY_SEEN_UNDRESSED, 0) == 1' in seen and 'SetIntValue(npc, KEY_SEEN_UNDRESSED, 1)' in seen)
    check('scene partners are left out', 'KEY_SCENE_PARTNER, 0) == 1' in seen)

    # couples
    check('couples checked on the timer', 'CheckCouples()\r\n\tRegisterForSingleUpdate' in source)
    check('couples muted with a child in the talk', 'MinorInTalk()' in function_body(source, 'CheckCouples'))
    check('couples told once per talk', '_couplesSent = ""' in function_body(source, 'ClearTracked'))

    # new per-slot arrays exist on old saves and are cleared per talk
    alloc = function_body(source, 'AllocateTracked')
    check('old saves get the new arrays', '_causes = new string[10]' in alloc and '_blockSent = new string[10]' in alloc)

    # line endings stay CRLF
    for path in (MAIN, SETTINGS, os.path.join(ROOT, 'test', 'run-tests.sh'),
                 os.path.join(ROOT, 'test', 'Source', 'Scripts', 'MantellaOSLA_Test.psc')):
        text = read(path)
        check(f'CRLF only: {os.path.relpath(path, ROOT)}', text.count('\n') == text.count('\r\n'))

    print(f'{passed} passed, {failed} failed')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
