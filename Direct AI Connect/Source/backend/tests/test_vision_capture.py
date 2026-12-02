"""Offline tests for src/image/image_manager.py (vision capture): only the game's own window is captured, found by its
title and its program, and nothing is sent when it cannot be found or is not the window in front (an image of the screen
area would show whatever other window covers the game). Windows, the screen grab and the image libraries are faked.
Run with a Python 3.11: test_vision_capture.py <repo Source/backend dir>"""
import importlib.util, logging, sys, types
from enum import Enum
from pathlib import Path

BACKEND = Path(sys.argv[1])

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


# --- stand-ins for Mantella's modules and the libraries the frozen Mantella ships -------------------------------------
lines = []
class Collect(logging.Handler):
    def emit(self, record):
        lines.append(record.getMessage())
log = logging.getLogger('vision-test'); log.setLevel(1); log.addHandler(Collect())

src = types.ModuleType('src'); src.__path__ = []
utils = types.ModuleType('src.utils')
utils.get_logger = lambda: log
utils.time_it = lambda f: f
utils.play_error_sound = lambda: None
class GameEnum(Enum):
    SKYRIM = 'Skyrim'
    SKYRIM_VR = 'SkyrimVR'
    FALLOUT4 = 'Fallout4'
    FALLOUT4_VR = 'Fallout4VR'
    @property
    def display_name(self):
        return self.value
game_defs = types.ModuleType('src.config.definitions.game_definitions'); game_defs.GameEnum = GameEnum
for name, module in {'src': src, 'src.utils': utils, 'src.config': types.ModuleType('src.config'),
                     'src.config.definitions': types.ModuleType('src.config.definitions'),
                     'src.config.definitions.game_definitions': game_defs}.items():
    sys.modules[name] = module

grabs = []
class Shot:
    width, height = 1920, 1080
class Sct:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def grab(self, params):
        grabs.append(dict(params))
        return Shot()
mss = types.ModuleType('mss'); mss.mss = Sct
numpy = types.ModuleType('numpy'); numpy.ndarray = object; numpy.array = lambda shot: 'pixels'
cv2 = types.ModuleType('cv2')
for const in ('INTER_NEAREST', 'INTER_LINEAR', 'INTER_CUBIC', 'INTER_LANCZOS4', 'IMWRITE_JPEG_QUALITY'):
    setattr(cv2, const, 0)
cv2.resize = lambda image, size, interpolation=0: image
cv2.imencode = lambda ext, image, params: (True, b'jpeg-bytes')

class Win32:
    """A fake desktop: windows by handle with a title, a program, shown or not, minimised or not; one in front."""
    def __init__(self):
        self.windows, self.front = {}, None
    def add(self, hwnd, title, program, shown=True, minimised=False):
        self.windows[hwnd] = dict(title=title, program=program, shown=shown, minimised=minimised)
    def EnumWindows(self, callback, extra):
        for hwnd in self.windows:
            callback(hwnd, extra)
    def GetWindowText(self, hwnd): return self.windows[hwnd]['title']
    def IsWindowVisible(self, hwnd): return self.windows.get(hwnd, {}).get('shown', False)
    def IsIconic(self, hwnd): return self.windows.get(hwnd, {}).get('minimised', False)
    def GetForegroundWindow(self): return self.front
    def GetWindowRect(self, hwnd): return (100, 50, 2020, 1130)
    def GetClientRect(self, hwnd): return (0, 0, 1920, 1080)
    def ClientToScreen(self, hwnd, point): return (100, 50)
    def FindWindow(self, cls, title):  # stock Mantella's lookup: the first window with that title, any program
        return next((h for h, w in self.windows.items() if w['title'] == title), 0)
desk = Win32()
win32gui = types.ModuleType('win32gui')
for name in ('EnumWindows', 'GetWindowText', 'IsWindowVisible', 'IsIconic', 'GetForegroundWindow', 'GetWindowRect',
             'GetClientRect', 'ClientToScreen', 'FindWindow'):
    setattr(win32gui, name, getattr(desk, name))
for name, module in {'mss': mss, 'numpy': numpy, 'cv2': cv2, 'win32gui': win32gui}.items():
    sys.modules[name] = module


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


patched = load(BACKEND / 'src/image/image_manager.py', 'image_manager_patched')
stock = load(BACKEND.parent / 'upstream/src/image/image_manager.py', 'image_manager_stock')

class FakeDesktop(patched.WindowsDesktop):
    """The patched WindowsDesktop's own window checks over the fake desktop; only the program lookup is faked."""
    def __init__(self):
        pass
    def process_name(self, hwnd):
        return desk.windows.get(hwnd, {}).get('program', '')
patched.WindowsDesktop = FakeDesktop


def manager(module, game=GameEnum.SKYRIM):
    # high-resolution mode: the fake pixels are only resized (the low-resolution crop would slice them)
    return module.ImageManager(game, 'unused\\', False, 50, False, 'Nearest', {}, False, None)


def reset(*windows, front=None):
    desk.windows.clear()
    for w in windows:
        desk.add(*w)
    desk.front = front
    grabs.clear()
    lines.clear()


# the session's case: an editor window titled like the game is listed first, the game itself is behind it
reset((7, 'Skyrim Special Edition', 'notepad.exe'), (9, 'Skyrim Special Edition', 'SkyrimSE.exe'), front=9)
check('stock Mantella takes the first window with the title, whatever program owns it (the bug)', desk.FindWindow(None, 'Skyrim Special Edition') == 7)
image = manager(patched).get_image()
check('patched: the game window (by its program) is captured', image is not None and len(grabs) == 1, (image, grabs))
check('...its client area', grabs and grabs[0] == {'left': 100, 'top': 50, 'width': 1920, 'height': 1080}, grabs)
check('...and the log says an image of the game window was taken', any('image of the game window taken (1920x1080)' in l for l in lines), lines)

reset((9, 'Skyrim Special Edition', 'SkyrimSE.exe'), (5, 'Terminal', 'WindowsTerminal.exe'), front=5)
check('another window in front of the game: nothing is captured or sent', manager(patched).get_image() is None and not grabs, grabs)
check('...and the log says why', any('the game window is not in front' in l for l in lines), lines)
check('stock Mantella grabs the screen area anyway (what reached the model in the session)',
      manager(stock).get_image() is not None and len(grabs) == 1, grabs)

reset((9, 'Skyrim Special Edition', 'SkyrimSE.exe', True, True), front=9)
check('the game minimised: nothing sent', manager(patched).get_image() is None and not grabs)
reset((9, 'Skyrim Special Edition', 'SkyrimSE.exe', False), front=9)
check('the game window hidden: nothing sent', manager(patched).get_image() is None and not grabs)
reset((7, 'Skyrim Special Edition', 'explorer.exe'), front=7)
check('only another program with the game title (a folder window): nothing sent', manager(patched).get_image() is None and not grabs)
check('...and the log says the game window was not found', any('of the game program not found: no image sent' in l for l in lines), lines)
reset(front=None)
check('no game running: nothing sent', manager(patched).get_image() is None and not grabs)

reset((9, 'Skyrim Special Edition GOG', 'SkyrimSE.exe'), front=9)
check('the GOG title still works', manager(patched).get_image() is not None)
reset((4, 'Skyrim VR', 'SkyrimVR.exe'), front=4)
check('Skyrim VR: its own program', manager(patched, GameEnum.SKYRIM_VR).get_image() is not None)
reset((4, 'Skyrim VR', 'SkyrimSE.exe'), front=4)
check('Skyrim VR title on another program: nothing sent', manager(patched, GameEnum.SKYRIM_VR).get_image() is None)

# the window can change between images: worked out again every time
reset((9, 'Skyrim Special Edition', 'SkyrimSE.exe'), front=9)
m = manager(patched)
check('first image while the game is in front', m.get_image() is not None)
desk.front = 5
grabs.clear()
check('the next one after another window came in front: nothing (no stale window position is reused)', m.get_image() is None and not grabs)
desk.front = 9
check('the game in front again: images again', m.get_image() is not None)

# the window left the front while the image was taken: dropped
reset((9, 'Skyrim Special Edition', 'SkyrimSE.exe'), front=9)
original = Sct.grab
def grab_and_switch(self, params):
    desk.front = 5
    return original(self, params)
Sct.grab = grab_and_switch
check('the game left the front during the grab: the image is dropped', manager(patched).get_image() is None and len(grabs) == 1)
check('...and the log says so', any('left the front while it was taken' in l for l in lines), lines)
Sct.grab = original

# the setting names and defaults are unchanged (vision_definitions is untouched by this fix)
check('the constructor takes the same settings as stock', patched.ImageManager.__init__.__code__.co_varnames[:10]
      == stock.ImageManager.__init__.__code__.co_varnames[:10])

print('RESULT:' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
