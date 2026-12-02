"""The Simple / Advanced switch at the top of the Living World tab. Pages make the parts most players never need with
advanced() (hidden until the switch says Advanced) and parts only Simple shows with simple(); wire() hooks the switch to
all of them. The last choice is kept (Hub settings, ui_mode) and the next page load opens in it."""

import logging

SIMPLE = 'Simple'
ADVANCED = 'Advanced'
MODES = (SIMPLE, ADVANCED)
SWITCH_INFO = 'Simple shows what most players need. Advanced shows every option.'

_blocks: list = []  # (component, shown in Simple) of the page set being built


def reset() -> None:
    """Starts a new page set: blocks made before belong to an older build."""
    _blocks.clear()
    _advanced_pages.clear()


def _make(gr, kind: str, shown_in_simple: bool, args: tuple, kwargs: dict):
    component = getattr(gr, kind)(*args, visible=shown_in_simple, **kwargs)
    _blocks.append((component, shown_in_simple))
    return component


def advanced(gr, kind: str, *args, **kwargs):
    """A gr.<kind> (Column, Group, Accordion, Row, Tab or a field) shown only in Advanced."""
    return _make(gr, kind, False, args, kwargs)


def simple(gr, kind: str, *args, **kwargs):
    """A gr.<kind> shown only in Simple (a note standing in for hidden parts)."""
    return _make(gr, kind, True, args, kwargs)


def components() -> list:
    return [component for component, _ in _blocks]


def visibility(mode) -> list[bool]:
    """Whether each block is shown in this mode, in components() order. Anything but Advanced is Simple."""
    is_simple = mode != ADVANCED
    return [shown_in_simple == is_simple for _, shown_in_simple in _blocks]


def known(mode) -> str:
    """A saved mode as one of MODES; anything else is Simple."""
    return mode if mode in MODES else SIMPLE


def build_switch(gr, saved=None):
    """The switch. saved: a function giving the last chosen mode, called on every page load; the change it makes there
    shows and hides the blocks like a click does."""
    value = (lambda: known(saved())) if saved else SIMPLE
    return gr.Radio(choices=list(MODES), value=value, show_label=False, info=SWITCH_INFO, interactive=True,
                    elem_classes=['lw-mode'])


FIRST_PAGE = 'Status'


def track(tab, page: str, current) -> None:
    """Remembers which page is open, so switching modes can keep it (Gradio goes back to the first page whenever a page's
    visibility changes)."""
    select = getattr(tab, 'select', None)  # every real Gradio tab has it; a bare stand-in may not
    if select and current is not None:
        select(lambda: page, outputs=[current], show_api=False)


def kept_page(mode, page) -> str:
    """The page to show after a mode change: the open one, unless Simple hides it, then the first page."""
    hidden_now = {name for name in _advanced_pages} if mode != ADVANCED else set()
    return FIRST_PAGE if not page or page in hidden_now else page


_advanced_pages: set = set()


def advanced_page(gr, title: str, current):
    """An Advanced-only page (a gr.Tab), tracked like the others."""
    _advanced_pages.add(title)
    tab = advanced(gr, 'Tab', title, id=title)
    track(tab, title, current)
    return tab


def wire(gr, switch, tabs=None, current=None, remember=None) -> None:
    """One change handler shows and hides every block of the page set; with tabs and current, it also keeps the open
    page open. remember(mode) keeps the choice for the next page load; a failure there never stops the switch."""
    blocks = components()
    if not blocks:
        return
    def store(mode):
        if remember is None:
            return
        try:
            remember(known(mode))
        except Exception as e:  # a read-only folder: the switch still works, it is only not remembered
            logging.getLogger(__name__).warning(f"Living World: could not remember the Simple / Advanced choice ({e})")
    def apply(mode, page=None):
        store(mode)
        updates = [gr.update(visible=shown) for shown in visibility(mode)]
        return updates + [gr.update(selected=kept_page(mode, page))] if tabs is not None else updates
    keep = tabs is not None and current is not None
    switch.change(apply, inputs=[switch, current] if keep else [switch], outputs=blocks + [tabs] if keep else blocks,
                  show_api=False)
