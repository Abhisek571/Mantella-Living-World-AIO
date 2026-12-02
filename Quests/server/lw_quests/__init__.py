"""Mantella Living World - Quests: the game's own dialogue lines each NPC could say now, put into the talk once per change."""
import logging

from . import quests


def _warn(what: str, error: Exception) -> None:
    logging.getLogger('Mantella').warning(f"Living World Quests: {what} failed ({error}); left out")


def _dialogue_events(events, ctx):
    try:
        return quests.dialogue_events(events, ctx)
    except Exception as e:  # one failing block must not take the reply down
        _warn('the dialogue line events', e)
        return [event for event in events if not quests.is_marker(event)]


def _extra_user_text(ctx):
    try:
        return quests.extra_user_text(ctx)
    except Exception as e:
        _warn('the dialogue line block', e)
        return ''


def register(api):
    """Hooks for Mantella - Direct AI Connect: a changed line list goes into the talk's history as an in-game event (kept,
    so later replies read it from the cache); a list the history lacks is added to the newest message."""
    api.on('dialogue_events', _dialogue_events)
    api.on('extra_user_text', _extra_user_text)
