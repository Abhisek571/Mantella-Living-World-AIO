"""Offline checks of the party actions against Mantella's own Follow and Unfollow.
usage: python test_follower_actions.py <server folder>"""
import sys

sys.path.insert(0, sys.argv[1])
from living_world import action_filter as F

failed = 0


def check(what, ok, seen=''):
    global failed
    failed += not ok
    print('PASS' if ok else 'FAIL', what, '' if ok else f' -> {seen}')


def tools(*names):
    return [{'function': {'name': n}} for n in names]


def names(found):
    return [t['function']['name'] for t in found]


GATES = {'FollowerOrder': 'nff=1'}
MEMBER, STRANGER = {'name': 'Lydia', 'nff': 1}, {'name': 'Ysolda', 'nff': 0}
ALL = tools('Follow', 'Unfollow', 'FollowerOrder', 'Trade')

check('a party member gets only the party actions', names(F.without_basic_follow(ALL, [MEMBER], GATES)) == ['FollowerOrder', 'Trade'])
check('an NPC outside the party keeps Follow and Unfollow', F.without_basic_follow(ALL, [STRANGER], GATES) == ALL)
check('a mixed group keeps them', F.without_basic_follow(ALL, [MEMBER, STRANGER], GATES) == ALL)
check('without the Followers module they stay', F.without_basic_follow(tools('Follow', 'Unfollow'), [MEMBER], {}) == tools('Follow', 'Unfollow'))
check('no known speaker: nothing is taken out', F.without_basic_follow(ALL, [], GATES) == ALL)


def action(identifier, *source, **more):
    return {'identifier': identifier, 'arguments': {'source': list(source)}, **more}


JOIN, FOLLOW = action('mantella_mlw_join', 'Lydia'), action('mantella_npc_follow', 'lydia')
check('joining and following in one reply: only the join is sent', F.without_double_follow([JOIN, FOLLOW]) == [JOIN])
check('a follow alone is sent', F.without_double_follow([FOLLOW]) == [FOLLOW])
other = action('mantella_npc_follow', 'Ysolda')
check('someone else who follows still does', F.without_double_follow([JOIN, other]) == [JOIN, other])
check('a follow that names nobody goes with the join', F.without_double_follow([JOIN, {'identifier': 'mantella_npc_follow'}]) == [JOIN])
check('arguments of the wrong shape do no harm', F.without_double_follow([{'identifier': 'mantella_npc_follow', 'arguments': 'x'}, 'y'])
      == [{'identifier': 'mantella_npc_follow', 'arguments': 'x'}, 'y'])

print('RESULT:', f'{failed} FAILED' if failed else 'ALL PASS')
sys.exit(bool(failed))
