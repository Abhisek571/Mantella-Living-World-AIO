"""Offline tests for the page tutorials (tutorial.py): the steps, the Tutorial button's show/hide, and the Help page.
Run with a Python 3.11: test_tutorial.py <repo server dir>"""
import os
import sys
import unittest

sys.path.insert(0, sys.argv.pop(1) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from living_world import tutorial  # noqa: E402


class Comp:
    def __init__(self, kind, *args, **kwargs):
        self.kind, self.args, self.kwargs, self.fns = kind, args, kwargs, []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def click(self, fn, inputs=None, outputs=None, **kwargs):
        self.fns.append((fn, inputs, outputs))


class Gr:
    def __init__(self):
        self.made = []

    def update(self, **kwargs):
        return kwargs

    def __getattr__(self, kind):
        def make(*args, **kwargs):
            comp = Comp(kind, *args, **kwargs)
            self.made.append(comp)
            return comp
        return make


class StepsTests(unittest.TestCase):
    def test_numbered_steps_with_title(self):
        self.assertEqual(tutorial.steps_markdown('Title', ['one', 'two']), '**Title**\n\n1. one\n2. two')

    def test_every_page_has_steps(self):
        for page in ('Status', 'NPCs', 'Player', 'Annoyances', 'Events', 'World Knowledge', 'Settings'):
            with self.subTest(page=page):
                self.assertIn('1. ', tutorial.page_markdown(page))

    def test_unknown_page_has_none(self):
        self.assertEqual(tutorial.page_markdown('Nope'), '')


class ButtonTests(unittest.TestCase):
    def test_toggle(self):
        self.assertEqual(tutorial.toggle(False), (True, tutorial.HIDE))
        self.assertEqual(tutorial.toggle(True), (False, tutorial.BUTTON))

    def test_button_opens_and_closes_its_panel(self):
        gr = Gr()
        tutorial.button(gr, 'Player')
        button = next(c for c in gr.made if c.kind == 'Button')
        panel = next(c for c in gr.made if c.kind == 'Column')
        self.assertIs(panel.kwargs.get('visible'), False)
        fn, _, outputs = button.fns[0]
        self.assertIs(outputs[0], panel)
        self.assertEqual(fn(False), ({'visible': True}, {'value': tutorial.HIDE}, True))
        self.assertEqual(fn(True), ({'visible': False}, {'value': tutorial.BUTTON}, False))

    def test_no_button_without_a_tutorial(self):
        gr = Gr()
        tutorial.button(gr, 'Help')
        self.assertEqual(gr.made, [])

    def test_button_has_its_page_id_and_hover_text(self):
        gr = Gr()
        tutorial.button(gr, 'World Knowledge')
        button = next(c for c in gr.made if c.kind == 'Button')
        self.assertEqual(button.kwargs.get('elem_id'), 'lw-b-tutorial-world-knowledge')
        tips = next(c.args[0] for c in gr.made if c.kind == 'HTML')
        self.assertIn('#lw-b-tutorial-world-knowledge:hover::after{content:"' + tutorial.BUTTON_TIP + '"}', tips)

    def test_every_page_gets_its_own_button_id(self):
        ids = [tutorial.button_id(page) for page in tutorial.PAGES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(tutorial.button_id('  NPCs  '), 'lw-b-tutorial-npcs')


class HelpTests(unittest.TestCase):
    def test_getting_started_then_every_page_closed(self):
        gr = Gr()
        tutorial.build_help(gr)
        self.assertIn('Getting started', gr.made[0].args[0])
        sections = [c for c in gr.made if c.kind == 'Accordion']
        self.assertEqual([c.args[0] for c in sections], list(tutorial.PAGES))
        self.assertTrue(all(c.kwargs.get('open') is False for c in sections))


class ButtonTipTests(unittest.TestCase):
    def test_hover_text_per_button(self):
        from living_world import ui_help
        css = ui_help.button_tips({'lw-b-x': 'Saves it.', 'lw-b-y': 'Other.'})
        self.assertIn('#lw-b-x:hover::after{content:"Saves it."}', css)
        self.assertIn('#lw-b-y:hover::after{content:"Other."}', css)

    def test_quotes_and_tags_cannot_break_out(self):
        from living_world import ui_help
        css = ui_help.button_tips({'lw-b-x': 'Say "hi" </style>'})
        self.assertIn(r'content:"Say \"hi\" \3c /style>"', css)
        self.assertEqual(css.count('</style>'), 1)

    def test_no_tips_no_rules(self):
        from living_world import ui_help
        self.assertEqual(ui_help.button_tips({}), '<style></style>')


if __name__ == '__main__':
    unittest.main()
