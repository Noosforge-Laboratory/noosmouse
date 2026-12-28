"""noosmouse: move and click the mouse from the keyboard (Windows).

Right Ctrl, tapped on its own   turn mouse mode on or off; a red ring marks the
        pointer while it is on
S       jump to the same spot on the next monitor, and switch to the window there
Tab     show or hide the grid, then type the two letters of a cell
A       label the buttons, links and fields of every window in view, menus and the taskbar
        too, then type a label to click it; Backspace takes back a letter or hides them
D       label whatever is drawn on this monitor, for apps where A finds too little
T       find text on this monitor: type how it starts, without accents or spaces, then
        Enter to click the marked match; the arrows mark the next or previous one, and
        Backspace takes back a letter
C       choose text in the window under the pointer, word by word, as in Vim: H J K L, W B,
        0 4 (line start, end) or the arrows move, T goes to the text you type, V marks where
        to begin, Y or Enter selects and copies; without V it is just the one word
X       split the monitor in nine, then narrow it down with Q W E, A S D, Z X C; Enter
        clicks, Backspace goes back, any other key ends it
V / G   remember this spot or forget it / label the remembered spots, to jump to one
Space   hold for a small map of the monitor around the pointer: move within it, with the
        arrows or the mouse, and let go to be at that place; Q W E go there and click
Arrows  move the pointer; it speeds up when held for 1.5 s
R / F   hold one to move faster / slower
Q W E   left, middle, right mouse button: hold to drag, Q Q double clicks.
        Q on text leaves mouse mode so you can type; Ctrl+Q is Ctrl+click
Alt+1   magnify a square around the pointer, and turn mouse mode on. While it is on:
        1 magnifies 2 times, 2 magnifies 4 times, 3 magnifies 8 times, Esc turns it
        off (mouse mode stays). Hold Z to keep it still and move the pointer over what it
        shows: Q W E work there, and letting go puts the pointer at that place
PageUp PageDown Home End scroll up, down, left, right (hold to repeat)
Esc     end whatever is on: labels, grid, finding or choosing text, map, lens. With
        nothing on it goes to the app, as usual
F12     quit noosmouse
Caps Lock, left Shift, shortcuts with Ctrl, Alt or Win, F1-F11, PrtSc and media keys work as usual.
"""
import ctypes
import math
import queue
import threading
import time
import tkinter as tk
import unicodedata
from contextlib import contextmanager
from ctypes import wintypes as w
from pathlib import Path
from tkinter import messagebox

LENSES = {ord("1"): 2, ord("2"): 4, ord("3"): 8}  # magnification; Alt+1 opens the lens
TOGGLE, TAP_SECONDS = 0xA3, .4  # Right Ctrl, held no longer than this
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
BACKSPACE, ESC, F12, GRID = 0x08, 0x1B, 0x7B, 0x09  # GRID is Tab
NEXT_MONITOR = ord("S")
SHOW_LABELS = ord("A")
SHOW_DRAWN, FIND, THIRDS, REMEMBER, SHOW_SPOTS, CHOOSE = map(ord, "DTXVGC")
ENTER = 0x0D
MAP, MAP_SCALE = 0x20, 4  # Space; the map is this many times smaller than the monitor
MAP_PACE = 2  # speed factor of the arrows on the map
HOLD_LENS = ord("Z")
ARROW = (0, 0), (0, 17), (4, 13), (7, 19), (9, 18), (7, 12), (12, 12)  # shape of a pointer
MARK, COPY = ord("V"), ord("Y")  # while choosing text
STEPS = {ord("H"): "back", ord("B"): "back", 0x25: "back", ord("L"): "on", ord("W"): "on", 0x27: "on",
         ord("K"): "up", 0x26: "up", ord("J"): "down", 0x28: "down",
         ord("0"): "start", 0x24: "start", ord("4"): "end", 0x23: "end"}  # 4 is $ without Shift
NINTHS = "QWEASDZXC"  # laid out as on the keyboard
LABEL_LETTERS = "FJDKSLAGHRUEIWOQPTYVMCNBXZ"  # easiest to reach first
# Background, text, border: stands out on light and dark apps alike, few of which use it.
LABEL_COLORS = "#d1006c", "white", "white"
UNUSED_KEY = 0xE8  # Windows assigns no meaning to it
# Mouse button held for as long as its key is: (down event, up event).
BUTTONS = {ord("Q"): (0x0002, 0x0004), ord("W"): (0x0020, 0x0040),
           ord("E"): (0x0008, 0x0010)}
ARROWS = {0x25: (-1, 0), 0x26: (0, -1), 0x27: (1, 0), 0x28: (0, 1)}
# In grid cell heights.
SPEED, ACCELERATION, STEADY_SECONDS = 7, 15, 1.5
PACES = {ord("R"): 3, ord("F"): .25}  # key held with the arrows: speed factor
# PageUp, PageDown, Home, End: (wheel event, amount). One notch is 120.
SCROLLS = {0x21: (0x0800, 120), 0x22: (0x0800, -120),
           0x24: (0x1000, -120), 0x23: (0x1000, 120)}
# Right Shift is easy to hit by mistake next to the arrows, so it does nothing.
# Esc is only swallowed when there is something of ours for it to end.
# Caps Lock, left Shift, Ctrl, Alt, Win, media keys, PrtSc and F1-F11 are never swallowed.
PASS = {ESC, UNUSED_KEY, 0x14, 0x10, 0xA0, 0x11, 0x12, 0x5B, 0x5C, *range(0xA2, 0xB8), 0x2C, *range(0x70, 0x7B)}
# After Q on text, a second Q this soon is a double click and not typing.
DOUBLE_SECONDS = .35


class Picker:
    """Turns key presses into a target rectangle (x, y, width, height)."""

    def __init__(self, screen):
        self.screen = screen
        self.column = None
        self.cells = []  # the cell around the pointer, or empty while the grid shows

    def cell(self, column, row):
        x, y, width, height = self.screen
        cw, ch = width / len(LETTERS), height / len(LETTERS)
        return x + column * cw, y + row * ch, cw, ch

    def center(self):
        x, y, width, height = self.cells[-1]
        return math.floor(x + width / 2), math.floor(y + height / 2)

    def around(self, x, y, width, height):
        return x - width / 2, y - height / 2, width, height

    def start_at(self, x, y):
        """Drop the grid, and go on from this point."""
        self.column = None
        self.cells = [self.around(x + .5, y + .5, *self.cell(0, 0)[2:])]

    def follow(self, x, y):
        self.cells[-1] = self.around(x + .5, y + .5, *self.cells[-1][2:])

    def glide(self, arrows, held, elapsed):
        """Move for `elapsed` seconds, the arrows having been down for `held` seconds."""
        x, y, width, height = self.cells[-1]
        left, top, across, down = self.screen
        dx, dy = (sum(axis) for axis in zip(*(ARROWS[vk] for vk in arrows)))
        speed = SPEED + ACCELERATION * max(0, held - STEADY_SECONDS)
        step = speed * height * elapsed / (math.hypot(dx, dy) or 1)
        # The center, which is the pointer, stays on the screen.
        x = min(max(x + width / 2 + dx * step, left + .5), left + across - .5)
        y = min(max(y + height / 2 + dy * step, top + .5), top + down - .5)
        self.cells[-1] = self.around(x, y, width, height)

    def press(self, vk):
        """Return "quit", or None to keep going."""
        if vk == F12:
            return "quit"
        if vk == BACKSPACE:
            self.column = None  # take back the first letter
            return None
        if self.cells:
            return None
        letter = LETTERS.find(chr(vk))
        if letter >= 0:
            if self.column is None:
                self.column = letter
            else:
                self.cells.append(self.cell(self.column, letter))
        return None


user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
HOOKPROC = ctypes.WINFUNCTYPE(w.LPARAM, ctypes.c_int, w.WPARAM, w.LPARAM)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, w.HINSTANCE, w.DWORD]
user32.SetWindowsHookExW.restype = w.HHOOK
user32.UnhookWindowsHookEx.argtypes = [w.HHOOK]
user32.CallNextHookEx.argtypes = [w.HHOOK, ctypes.c_int, w.WPARAM, w.LPARAM]
user32.CallNextHookEx.restype = w.LPARAM
user32.GetAncestor.argtypes = [w.HWND, w.UINT]
user32.GetAncestor.restype = w.HWND
user32.GetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.WindowFromPoint.argtypes = [w.POINT]
user32.WindowFromPoint.restype = w.HWND
user32.GetForegroundWindow.restype = w.HWND
user32.IsHungAppWindow.argtypes = [w.HWND]
user32.GetWindowThreadProcessId.argtypes = [w.HWND, w.LPDWORD]
user32.SetForegroundWindow.argtypes = [w.HWND]
user32.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
user32.EnumDisplayMonitors.argtypes = [w.HDC, w.LPVOID, w.LPVOID, w.LPARAM]
user32.CreateWindowExW.argtypes = [
    w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
user32.CreateWindowExW.restype = w.HWND
user32.SetWindowPos.argtypes = [w.HWND, w.HWND, *[ctypes.c_int] * 4, w.UINT]
user32.SetLayeredWindowAttributes.argtypes = [w.HWND, w.DWORD, w.BYTE, w.DWORD]
user32.InvalidateRect.argtypes = [w.HWND, w.LPVOID, w.BOOL]
user32.DestroyWindow.argtypes = [w.HWND]
gdi32 = ctypes.WinDLL("gdi32")
gdi32.CreateSolidBrush.restype = w.HANDLE
user32.GetDC.argtypes = [w.HWND]
user32.GetDC.restype = w.HDC
user32.ReleaseDC.argtypes = [w.HWND, w.HDC]
gdi32.CreateCompatibleDC.argtypes = [w.HDC]
gdi32.CreateCompatibleDC.restype = w.HDC
gdi32.CreateCompatibleBitmap.argtypes = [w.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = w.HBITMAP
gdi32.SelectObject.argtypes = [w.HDC, w.HGDIOBJ]
gdi32.SelectObject.restype = w.HGDIOBJ
gdi32.SetStretchBltMode.argtypes = [w.HDC, ctypes.c_int]
gdi32.StretchBlt.argtypes = [w.HDC, *[ctypes.c_int] * 4, w.HDC, *[ctypes.c_int] * 4, w.DWORD]
gdi32.GetDIBits.argtypes = [w.HDC, w.HBITMAP, w.UINT, w.UINT, w.LPVOID, w.LPVOID, w.UINT]
gdi32.DeleteObject.argtypes = [w.HGDIOBJ]
gdi32.DeleteDC.argtypes = [w.HDC]
combase = ctypes.WinDLL("combase")
combase.WindowsCreateString.argtypes = [w.LPCWSTR, w.UINT, w.LPVOID]
combase.WindowsDeleteString.argtypes = [w.LPVOID]
combase.WindowsGetStringRawBuffer.argtypes = [w.LPVOID, w.LPVOID]
combase.WindowsGetStringRawBuffer.restype = w.LPCWSTR
combase.RoGetActivationFactory.argtypes = [w.LPVOID, w.LPVOID, w.LPVOID]
combase.RoGetActivationFactory.restype = ctypes.HRESULT
magnification = ctypes.WinDLL("magnification")
magnification.MagSetWindowTransform.argtypes = [w.HWND, w.LPVOID]
magnification.MagSetWindowSource.argtypes = [w.HWND, w.RECT]
user32.SetWindowDisplayAffinity.argtypes = [w.HWND, w.DWORD]
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.SetPropW.argtypes = [w.HWND, w.LPCWSTR, w.HANDLE]
user32.LoadCursorW.argtypes = [w.HINSTANCE, w.LPVOID]
user32.LoadCursorW.restype = w.HANDLE
user32.SetProcessDpiAwarenessContext.argtypes = [w.HANDLE]
kernel32.GetModuleHandleW.argtypes = [w.LPCWSTR]
kernel32.GetModuleHandleW.restype = w.HMODULE

WNDPROC = ctypes.WINFUNCTYPE(w.LPARAM, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
user32.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.DefWindowProcW.restype = w.LPARAM
user32.LoadImageW.argtypes = [w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]
user32.LoadImageW.restype = w.HANDLE
user32.CreatePopupMenu.restype = w.HMENU
user32.AppendMenuW.argtypes = [w.HMENU, w.UINT, w.WPARAM, w.LPCWSTR]
user32.TrackPopupMenu.argtypes = [w.HMENU, w.UINT, *[ctypes.c_int] * 3, w.HWND, w.LPVOID]
user32.DestroyMenu.argtypes = [w.HMENU]
shell32 = ctypes.WinDLL("shell32")
oleaut32 = ctypes.WinDLL("oleaut32")
oleaut32.SafeArrayGetUBound.argtypes = [w.LPVOID, w.UINT, w.LPVOID]
oleaut32.SafeArrayAccessData.argtypes = [w.LPVOID, w.LPVOID]
oleaut32.SafeArrayUnaccessData.argtypes = [w.LPVOID]
oleaut32.SafeArrayDestroy.argtypes = [w.LPVOID]
oleaut32.SysFreeString.argtypes = [w.LPVOID]

HELP = """Chạm Ctrl phải để bật hoặc tắt chế độ chuột (vòng đỏ).

Mũi tên\tdi con trỏ (giữ R: nhanh hơn, F: chậm hơn)
Q  W  E\tchuột trái, giữa, phải (Q Q: click đúp, giữ: kéo)
A\tgắn nhãn các nút và liên kết, gõ nhãn để click
D\tgắn nhãn theo hình, khi A tìm thiếu
T\ttìm chữ trên màn hình, Enter để click
Tab\tlưới ô, gõ hai chữ của ô để tới đó
C\tchọn chữ kiểu Vim (H J K L: di, T: tìm, V: mốc đầu, Y: copy)
X\tchia màn hình làm 9 rồi thu hẹp dần
Space\tgiữ để hiện bản đồ thu nhỏ, thả là tới nơi
S\tsang màn hình kế bên
V  /  G\tnhớ vị trí này / tới vị trí đã nhớ
PgUp\tcuộn lên (PgDn: xuống)

Alt+1\tkính lúp (1 2 3: đổi cỡ, giữ Z: đứng yên)
Esc\tđóng chức năng đang mở (nhãn, lưới, tìm, chọn chữ, kính lúp...)
F12\tthoát hẳn, khi đang bật chế độ chuột"""

ICON = str(Path(__file__).with_name("noosmouse.ico"))
OPEN_LENS = 1  # hotkey id; the other hotkeys use their key code
WM_HOTKEY, WM_RELEASE, WM_START = 0x0312, 0x8001, 0x8002


class Keyboard(threading.Thread):
    """Owns the hotkeys, and swallows typing only while mouse mode is on."""

    def __init__(self, events):
        super().__init__(daemon=True)
        self.events = events
        self.hook = None
        self.held = set()
        self.lens_on = False
        self.in_use = lambda: False  # whether Esc has something to end
        self.passing = False  # typing has started, so swallow nothing more
        self.text_until = None  # after Q on text: when the wait for a second Q ends
        self.callback = HOOKPROC(self.on_key)  # keep a reference: Windows calls it

    def run(self):
        self.thread_id = kernel32.GetCurrentThreadId()
        alt_norepeat = 0x0001 | 0x4000
        if not user32.RegisterHotKey(None, OPEN_LENS, alt_norepeat, ord("1")):
            self.events.put("hotkey-taken")
            return
        self.events.put("ready")
        message = w.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == WM_HOTKEY and message.wParam == OPEN_LENS:
                self.set_lens(None if self.lens_on else 2)
                if self.lens_on and not self.hook:
                    self.resume()
            elif message.message == WM_HOTKEY:
                self.set_lens(LENSES.get(message.wParam))  # None for Esc
            elif message.message == WM_START and not self.hook:
                self.passing, self.text_until = False, None
                self.held = set()
                # Hooked per use so it runs ahead of input methods such as UniKey.
                self.hook = user32.SetWindowsHookExW(
                    13, self.callback, kernel32.GetModuleHandleW(None), 0)
                if self.hook:
                    self.events.put("open")
            elif message.message == WM_RELEASE:
                self.unhook()

    def set_lens(self, factor):
        # Its plain keys are taken from other apps only while the lens is on.
        for key in (*LENSES, ESC):
            if factor and not self.lens_on:
                user32.RegisterHotKey(None, key, 0x4000, key)
            elif not factor:
                user32.UnregisterHotKey(None, key)
        self.lens_on = bool(factor)
        self.events.put(("lens", factor))

    def unhook(self):
        if self.hook:
            user32.UnhookWindowsHookEx(self.hook)
            self.hook = None

    def release(self):
        user32.PostThreadMessageW(self.thread_id, WM_RELEASE, 0, 0)

    def resume(self):
        user32.PostThreadMessageW(self.thread_id, WM_START, 0, 0)

    def is_shortcut(self, vk):
        ctrl, *others = (user32.GetAsyncKeyState(key) & 0x8000
                         for key in (0x11, 0x12, 0x5B, 0x5C))
        return any(others) or ctrl and vk != ord("Q")

    def on_key(self, code, message, data):
        if code == 0:
            vk = ctypes.cast(data, ctypes.POINTER(w.DWORD))[0]
            if message in (0x0101, 0x0105):  # key up
                if vk in BUTTONS or vk in (MAP, HOLD_LENS):
                    self.events.put(("up", vk))
                if vk in self.held:  # the app never saw it go down; some cancel the click
                    self.held.discard(vk)
                    return 1
            elif vk == ESC and self.lens_on and self.in_use():
                self.events.put(ESC)  # and on to the hotkey, which ends the lens
            elif not self.passing and (vk not in PASS or vk == ESC and (
                    vk in self.held or self.in_use())) and not (
                    self.lens_on and vk in LENSES) and (
                    vk in self.held or not self.is_shortcut(vk)):
                if self.text_until:
                    if vk != ord("Q") or time.perf_counter() > self.text_until:
                        self.passing = True
                        self.release()
                        self.events.put("close")
                        return user32.CallNextHookEx(None, code, message, data)
                    self.text_until = None
                if vk not in self.held or vk in SCROLLS:
                    self.held.add(vk)
                    self.events.put(vk)
                    if vk == F12:  # never leave the keyboard captured if the UI fails
                        self.release()
                else:
                    self.events.put(("repeat", vk))
                return 1
        return user32.CallNextHookEx(None, code, message, data)


class Variant(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ushort), ("reserved", ctypes.c_ushort * 3),
                ("value", ctypes.c_void_p), ("more", ctypes.c_void_p)]

    @property
    def flag(self):
        return self.type == 11 and bool((self.value or 0) & 0xFFFF)


# Of UI Automation: button, checkbox, combo box, edit, link, menu item, radio button, tab,
# split button.
CONTROLS = {50000, 50002, 50003, 50004, 50005, 50011, 50013, 50019, 50031}
EDIT, ITEMS = 50004, {50007, 50024}  # list item, tree item
ENABLED, FOCUSABLE, FRAMEWORK = 30010, 30009, 30024
# Whether it can be invoked, toggled, selected, expanded.
ABILITIES = 30031, 30041, 30036, 30028


def com(this, index, *args):
    """Call method number `index` of a COM object; raises OSError if it fails."""
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, *map(type, args))(index, "method")(this, *args)


def com_get(this, index, *args, kind=ctypes.c_void_p):
    result = kind()
    com(this, index, *args, ctypes.pointer(result))
    return result


def process_of(window):
    process = w.DWORD()
    user32.GetWindowThreadProcessId(window, ctypes.byref(process))
    return process.value


def windows_in_view():
    """Every window that shows somewhere on the screen, those of the active program first."""
    x, y, width, height = map(user32.GetSystemMetrics, (76, 77, 78, 79))
    # Close enough together to hit even a small menu.
    found = {user32.GetAncestor(user32.WindowFromPoint(w.POINT(across, down)), 2)
             for across in range(x + 12, x + width, 24) for down in range(y + 12, y + height, 24)}
    active = process_of(user32.GetForegroundWindow())
    return sorted((window for window in found if window and not user32.IsHungAppWindow(window)),
                  key=lambda window: (process_of(window) != active, window))


def is_target(kind, able, focusable, framework):
    if kind == EDIT:
        return focusable  # else it is only the frame around the real one
    # Qt says of every panel that it can be pressed.
    return kind in CONTROLS or able and (kind in ITEMS or framework != "Qt")


def guid(text):
    found = ctypes.create_string_buffer(16)
    ctypes.OleDLL("ole32").CLSIDFromString("{" + text + "}", found)
    return found


@contextmanager
def ui_automation():
    """Gives UI Automation, and a com_get for objects, which are released at the end."""
    ole32 = ctypes.OleDLL("ole32")
    ole32.CoInitializeEx(None, 0)
    objects = []  # to release

    def get(*args):
        objects.append(com_get(*args))
        return objects[-1]

    try:
        automation = ctypes.c_void_p()
        ole32.CoCreateInstance(guid("ff48dba4-60ef-4201-aa87-54103eef594e"), None, 1,
                               guid("30cbe57d-d9d0-452a-ab13-7ac5ac4825ee"), ctypes.byref(automation))
        objects.append(automation)
        yield automation, get
    finally:
        for thing in reversed(objects):
            if thing:
                com(thing, 2)
        ole32.CoUninitialize()


def find_targets(window):
    """What can be clicked in a window: [(left, top, right, bottom, is a control)]."""
    with ui_automation() as (automation, get):
        cache = get(automation, 20)  # CreateCacheRequest
        # With the rectangle and control type, fetched all at once.
        for wanted in (30001, 30003, ENABLED, FOCUSABLE, FRAMEWORK, *ABILITIES):
            com(cache, 3, ctypes.c_int(wanted))
        on_screen = get(automation, 23, ctypes.c_int(30022), Variant(type=11))  # not off screen
        root = get(automation, 6, w.HWND(window))
        found = get(root, 8, ctypes.c_int(4), on_screen, cache)  # descendants
        targets = []
        for i in range(com_get(found, 3, kind=ctypes.c_int).value):
            element = com_get(found, 4, ctypes.c_int(i))
            try:
                rect = com_get(element, 75, kind=w.RECT)
                left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
                if not com_get(element, 60, kind=w.BOOL).value or min(
                        right - left, bottom - top) < 4:
                    continue
                kind = com_get(element, 53, kind=ctypes.c_int).value
                name = com_get(element, 12, ctypes.c_int(FRAMEWORK), kind=Variant)
                framework = ctypes.wstring_at(name.value) if (
                    name.type == 8 and name.value) else ""
                oleaut32.VariantClear(ctypes.byref(name))
                focusable, *abilities = (
                    com_get(element, 12, ctypes.c_int(wanted), kind=Variant).flag
                    for wanted in (FOCUSABLE, *ABILITIES))
                if not is_target(kind, any(abilities), focusable, framework):
                    continue
                control = kind in CONTROLS or kind in ITEMS
                middle = w.POINT((left + right) // 2, (top + bottom) // 2)
                if user32.GetAncestor(user32.WindowFromPoint(middle), 2) == window:
                    targets.append((left, top, right, bottom, control))
            except OSError:
                pass  # this one is gone already
            finally:
                com(element, 2)  # Release
        return targets


def boxes_of(text_range):
    """Where a text range of UI Automation shows: [(left, top, width, height)]."""
    array, last, data = com_get(text_range, 10), w.LONG(-1), ctypes.c_void_p()
    if not array:
        return []
    try:
        oleaut32.SafeArrayGetUBound(array, 1, ctypes.byref(last))
        if last.value < 3:
            return []
        oleaut32.SafeArrayAccessData(array, ctypes.byref(data))
        numbers = (ctypes.c_double * (last.value + 1)).from_address(data.value)[:]
        oleaut32.SafeArrayUnaccessData(array)
        return list(zip(*[iter(numbers)] * 4))
    finally:
        oleaut32.SafeArrayDestroy(array)


def select_text(start, end):
    """Select and return the text between two points, or None: see select_text_in."""
    window = user32.WindowFromPoint(w.POINT(*start))
    # Edge at times lays a window of its own over the page, so then ask the one that owns it.
    for root in dict.fromkeys(user32.GetAncestor(window, kind) for kind in (2, 3)):
        text = select_text_in(root, start, end)
        if text:
            return text
    return None


def select_text_in(window, start, end):
    """Select from the word at one point to the word at another; return the text, or None.

    The app gives it as it is, accents and all, and no mouse is needed. Not every app can.
    """
    with ui_automation() as (automation, get):
        cache = get(automation, 20)
        com(cache, 3, ctypes.c_int(30001))  # rectangle
        has_text = get(automation, 23, ctypes.c_int(30040), Variant(type=11, value=0xFFFF))
        found = get(get(automation, 6, w.HWND(window)), 8, ctypes.c_int(7), has_text, cache)
        around = []
        for i in range(com_get(found, 3, kind=ctypes.c_int).value):
            element = get(found, 4, ctypes.c_int(i))
            box = com_get(element, 75, kind=w.RECT)
            if all(box.left <= x < box.right and box.top <= y < box.bottom for x, y in (start, end)):
                around.append(((box.right - box.left) * (box.bottom - box.top), i, element))
        text_pattern = guid("32eba289-3583-42c9-9c59-3b6d9a1e9b6a")
        for _, _, element in sorted(around, key=lambda found: found[:2]):  # the innermost first
            try:
                pattern = get(element, 14, ctypes.c_int(10014), text_pattern)
                first, last = (get(pattern, 3, w.POINT(*point)) for point in (start, end))
                for part, (x, y) in ((first, start), (last, end)):
                    com(part, 6, ctypes.c_int(2))  # the whole word
                    if not any(left - 2 <= x <= left + width + 2 and top - 2 <= y <= top + height + 2
                               for left, top, width, height in boxes_of(part)):
                        raise OSError("the app took it for another place")
                com(first, 15, ctypes.c_int(1), last, ctypes.c_int(1))  # up to the end of the last
                string = com_get(first, 12, ctypes.c_int(-1))
                text = ctypes.wstring_at(string.value) if string else ""
                oleaut32.SysFreeString(string)
                # Without what stands for pictures, and the blanks a terminal fills lines with.
                text = "\n".join(line.rstrip() for line in text.replace("\ufffc", "").splitlines())
                if text.strip():
                    com(first, 16)  # Select
                    return text.strip()
            except (OSError, ValueError):
                pass  # try the one around it
    return None


def without_wrappers(targets):
    """Drop what only wraps, or sits exactly on, a smaller target."""
    kept = []
    for target in sorted(targets, key=lambda t: ((t[2] - t[0]) * (t[3] - t[1]), not t[4])):
        left, top, right, bottom, control = target
        x, y = (left + right) // 2, (top + bottom) // 2
        for a, b, c, d, _ in kept:
            inner_x, inner_y = (a + c) // 2, (b + d) // 2
            if max(abs(x - inner_x), abs(y - inner_y)) < 6 or (
                    not control and left <= inner_x < right and top <= inner_y < bottom):
                break
        else:
            kept.append(target)
    return kept


looking = threading.Lock()  # UI Automation fails when several threads start it at once


def look_in(window):
    try:
        with looking:
            return without_wrappers(find_targets(window))
    except OSError:
        return []  # the window is gone or does not answer


def capture(area, width, height):
    """What a part of the screen shows, resized, as blue, green, red, unused bytes."""
    left, top, right, bottom = area
    screen = user32.GetDC(None)
    memory = gdi32.CreateCompatibleDC(screen)
    bitmap = gdi32.CreateCompatibleBitmap(screen, width, height)
    before = gdi32.SelectObject(memory, bitmap)
    gdi32.SetStretchBltMode(memory, 4)  # average the pixels, so thin strokes stay visible
    gdi32.StretchBlt(memory, 0, 0, width, height, screen, left, top, right - left, bottom - top,
                     0x00CC0020)
    gdi32.SelectObject(memory, before)
    # BITMAPINFOHEADER: 32 bits a pixel, first row on top.
    header = (ctypes.c_uint32 * 10)(40, width, -height & 0xFFFFFFFF, 1 | 32 << 16)
    pixels = ctypes.create_string_buffer(width * height * 4)
    gdi32.GetDIBits(memory, bitmap, 0, height, pixels, header, 0)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(memory)
    user32.ReleaseDC(None, screen)
    return pixels.raw


CELL = 4  # pixels of the screen to one of the picture that find_drawn looks at


def find_drawn(pixels, columns, rows):
    """Boxes (left, top, right, bottom) in cells around what stands out from its surroundings."""
    # shortcut: goes by green alone, so two colors that are equally green look the same.
    green = pixels[1::4]
    contrast, gap = 12, 3
    parent, boxes = [], []

    def group(i):
        while parent[i] != i:
            i = parent[i]
        return i

    above = []
    for row in range(1, rows):
        line, upper = green[row * columns:(row + 1) * columns], green[(row - 1) * columns:row * columns]
        runs = []  # [first column, last column, group]
        for column, (here, before, over) in enumerate(zip(line[1:], line, upper[1:]), 1):
            if abs(here - before) > contrast or abs(here - over) > contrast:
                if runs and column - runs[-1][1] <= gap:
                    runs[-1][1] = column
                else:
                    runs.append([column, column, 0])
        start = 0
        for run in runs:
            first, last, _ = run
            run[2] = mine = len(parent)
            parent.append(mine)
            boxes.append([first, row, last, row])
            while start < len(above) and above[start][1] < first:
                start += 1
            for other in above[start:]:
                if other[0] > last:
                    break
                root, mine = group(other[2]), group(run[2])
                if root != mine:
                    parent[mine] = root
                    a, b = boxes[root], boxes[mine]
                    boxes[root] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
        above = runs
    return [tuple(box) for i, box in enumerate(boxes) if parent[i] == i]


def look_at(area):
    """What seems to be a separate thing on this part of the screen, as find_targets gives it."""
    left, top, right, bottom = area
    columns, rows = (right - left) // CELL, (bottom - top) // CELL
    targets = []
    for a, b, c, d in find_drawn(capture(area, columns, rows), columns, rows):
        across, down = c - a + 1, d - b + 1
        line = min(across, down) <= 2 and max(across, down) > 12
        if across * down >= 6 and not line and across * down < columns * rows / 4:
            targets.append((left + a * CELL, top + b * CELL,
                            left + (c + 1) * CELL, top + (d + 1) * CELL, False))
    return without_wrappers(targets)


def read_words(area):
    """The text on this part of the screen: [[(word, left, top, right, bottom)] of each line]."""
    left, top, right, bottom = area
    width, height = right - left, bottom - top
    objects = []

    def get(*args):
        objects.append(com_get(*args))
        return objects[-1]

    def factory(name, interface):
        string, made = ctypes.c_void_p(), ctypes.c_void_p()
        combase.WindowsCreateString(name, len(name), ctypes.byref(string))
        try:
            combase.RoGetActivationFactory(string, guid(interface), ctypes.byref(made))
        finally:
            combase.WindowsDeleteString(string)
        objects.append(made)
        return made

    def items(vector):
        return [get(vector, 6, ctypes.c_uint32(i))
                for i in range(com_get(vector, 7, kind=ctypes.c_uint32).value)]

    ctypes.OleDLL("ole32").CoInitializeEx(None, 0)
    try:
        engine = get(factory("Windows.Media.Ocr.OcrEngine",
                             "5bffa85a-3384-3540-9940-699120d428a8"), 10)  # the user's languages
        if not engine:
            return []  # Windows has no text recognition for them
        pixels = capture(area, width, height)
        data = get(factory("Windows.Security.Cryptography.CryptographicBuffer",
                           "320b7e22-3cb0-4cdf-8663-1d28910065eb"), 9,
                   ctypes.c_uint32(len(pixels)), ctypes.c_char_p(pixels))
        bitmap = get(factory("Windows.Graphics.Imaging.SoftwareBitmap",
                             "df0385db-672f-4a9d-806e-c2442f343e86"), 9, data,
                     ctypes.c_int(87), ctypes.c_int(width), ctypes.c_int(height))  # Bgra8
        reading = get(engine, 6, bitmap)
        progress = get(reading, 0, guid("00000036-0000-0000-c000-000000000046"))  # IAsyncInfo
        until = time.perf_counter() + 10
        while com_get(progress, 7, kind=ctypes.c_int).value == 0 and time.perf_counter() < until:
            time.sleep(.01)
        lines = []
        for line in items(get(get(reading, 8), 6)):  # its result, and the lines of that
            words = []
            for word in items(get(line, 6)):
                x, y, across, down = com_get(word, 6, kind=ctypes.c_float * 4)
                text = com_get(word, 7)
                words.append((combase.WindowsGetStringRawBuffer(text, None), int(left + x),
                              int(top + y), int(left + x + across), int(top + y + down)))
                combase.WindowsDeleteString(text)
            lines.append(words)
        return lines
    finally:
        for thing in reversed(objects):
            if thing:
                com(thing, 2)
        ctypes.WinDLL("ole32").CoUninitialize()


# Windows cannot read Vietnamese as such, and takes "nhóm" for "nh6m" and "lời" for "Idi".
LOOKALIKES = str.maketrans("6018L", "OOIBI")


def plain(text):
    """Only the letters and digits, in capitals and without accents: "Đã gửi" is "DAGUI"."""
    text = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    text = "".join(letter for letter in text.upper() if letter.isalnum())
    return text.translate(LOOKALIKES)


def wrong_letters(text, wanted):
    """How many letters to change, add or drop for the text to start with the wanted one."""
    row = list(range(len(wanted) + 1))
    least = row[-1]
    for i, letter in enumerate(text, 1):
        before, row = row, [i]
        for j, other in enumerate(wanted, 1):
            row.append(min(before[j - 1] + (letter != other), before[j] + 1, row[-1] + 1))
        least = min(least, row[-1])
    return least


def find_text(lines, wanted):
    """Where words start with the wanted text, which may run on: [(left, top, right, bottom)].

    If none do, those that come closest, as text on the screen is often misread.
    """
    wanted = plain(wanted)
    allowed = min(2, len(wanted) // 3)
    found = {}  # by number of wrong letters
    for words in lines:
        for i in range(len(words)):
            if not plain(words[i][0]):
                continue
            text, boxes, best = "", [], (allowed + 1, None)
            for word, *box in words[i:]:
                text += plain(word)
                boxes.append(box)
                wrong = wrong_letters(text, wanted)
                if wrong < best[0]:
                    lefts, tops, rights, bottoms = zip(*boxes)
                    best = wrong, (min(lefts), min(tops), max(rights), max(bottoms))
                if len(text) > len(wanted) + allowed:
                    break
            if best[1]:
                found.setdefault(best[0], []).append(best[1])
    return found[min(found)] if found else []


def split_columns(lines):
    """Part lines at wide gaps, as text in columns side by side is often read as one line."""
    parts = []
    for line in lines:
        for i, word in enumerate(line):
            if i == 0 or word[1] - line[i - 1][3] > 1.5 * (word[4] - word[2]):
                parts.append([])
            parts[-1].append(word)
    return parts


def line_beside(lines, at, down):
    """The number of the line below or above this word (line, word) in its column, or None."""
    _, left, top, right, bottom = lines[at[0]][at[1]]
    line = lines[at[0]]

    def gap(i):
        other = lines[i]
        below = (other[0][2] + other[0][4] - line[0][2] - line[0][4]) / 2
        aside = max(other[0][1] - right, left - other[-1][3], 0)
        return (below if down else -below), aside

    near = [i for i, other in enumerate(lines)
            if gap(i)[0] > (bottom - top) / 2 and other[0][1] < line[-1][3] and line[0][1] < other[-1][3]]
    return min(near, key=lambda i: sum(gap(i)), default=None)


def step(lines, at, way):
    """The word (line, word) to go to from this one."""
    i, j = at
    last = len(lines[i]) - 1
    if way in ("start", "end"):
        return i, 0 if way == "start" else last
    if way == "back" and j or way == "on" and j < last:
        return i, j + (1 if way == "on" else -1)
    other = line_beside(lines, at, way in ("on", "down"))
    if other is None:
        return at
    words = lines[other]
    if way in ("back", "on"):
        return other, 0 if way == "on" else len(words) - 1
    middle = lines[i][j][1] + lines[i][j][3]
    return other, min(range(len(words)), key=lambda k: abs(words[k][1] + words[k][3] - middle))


def nearest_word(lines, x, y):
    """The word (line, word) closest to this point, or None."""
    def distance(at):
        _, left, top, right, bottom = lines[at[0]][at[1]]
        return math.hypot(max(left - x, x - right, 0), max(top - y, y - bottom, 0))

    return min(((i, j) for i, line in enumerate(lines) for j in range(len(line))),
               key=distance, default=None)


def words_between(lines, one, other):
    """The boxes from one word (line, word) to another, both included, first to last."""
    def height(i):
        return lines[i][0][2] + lines[i][0][4]

    (i, j), (k, m) = sorted((one, other), key=lambda at: (height(at[0]), at))
    if i == k:
        return [word[1:] for word in lines[i][j:m + 1]]
    left = min(lines[i][0][1], lines[k][0][1])
    right = max(lines[i][-1][3], lines[k][-1][3])
    inner = sorted((n for n, line in enumerate(lines) if height(i) < height(n) < height(k)
                    and line[0][1] < right and left < line[-1][3]), key=height)
    words = [*lines[i][j:], *(word for n in inner for word in lines[n]), *lines[k][:m + 1]]
    return [word[1:] for word in words]


def ninth(area, letter):
    """The part of an area (left, top, right, bottom) that this letter stands for."""
    left, top, right, bottom = area
    row, column = divmod(NINTHS.index(letter), 3)
    across, down = right - left, bottom - top
    return (left + across * column / 3, top + down * row / 3,
            left + across * (column + 1) / 3, top + down * (row + 1) / 3)


def label_targets(windows):
    """Give each target a letter, or two if there are too many, the first windows' first."""
    # shortcut: at most 676 labels, the rest get none; three letters if a screen needs it.
    targets = [target for found in windows
               for target in sorted(found, key=lambda t: (t[1] // 20, t[0]))]
    count = len(LABEL_LETTERS)
    # Each letter that starts longer labels gives up its own, for `count` new ones.
    single = count - min(count, max(0, math.ceil((len(targets) - count) / (count - 1))))
    names = [*LABEL_LETTERS[:single], *(
        first + second for first in LABEL_LETTERS[single:] for second in LABEL_LETTERS)]
    return dict(zip(names, targets))


def busy_in(pixels, columns, rows, screen):
    """How to tell how much is drawn in a box of the screen, from a picture of 1 to CELL pixels."""
    green = pixels[1::4]
    x, y = screen[:2]

    def busy(left, top, right, bottom):
        # Only cells well inside, or the border of a button would count against a label beside it.
        first, last = max(-((x - left) // CELL) + 1, 1), min((right - x) // CELL, columns)
        return sum(abs(green[row * columns + i] - green[row * columns + i - 1]) > 12
                   or abs(green[row * columns + i] - green[(row - 1) * columns + i]) > 12
                   for row in range(max(-((y - top) // CELL) + 1, 1), min((bottom - y) // CELL, rows))
                   for i in range(first, last))

    return busy


def link_to(place, target):
    """The point just inside a target where the line from its label ends."""
    (a, b, c, d), (left, top, right, bottom) = place, target[:4]
    inset = min(6, (right - left) // 2, (bottom - top) // 2)
    return (min(max((a + c) // 2, left + inset), right - inset),
            min(max((b + d) // 2, top + inset), bottom - inset))


def place_labels(labels, screen, busy=lambda *box: 0):
    """Where to draw each label: {text: (left, top, right, bottom)}, next to what it is for.

    It goes where it hides least, as people must still see what they are about to click.
    """
    x, y, across, down = screen
    placed = {}

    def shared(a, b):
        return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))

    for text, (left, top, right, bottom, _) in labels.items():
        width, height = 10 * len(text) + 6, 21
        middle, center = (left + right - width) // 2, (top + bottom - height) // 2
        spots = [(0, middle, bottom), (.1, middle, top - height), (.2, left - width, center),
                 (.3, right, center), (2, left, bottom), (2, left, top - height),
                 (2, right - width, bottom), (2, right - width, top - height),
                 # At a corner it is hard to tell what it is for.
                 (5, left - width, top - height), (5, right, top - height), (5, left - width, bottom),
                 (5, right, bottom), (3, right - width, center), (3, left, center),
                 (3, right - width, top), (3, left, top), (3, right - width, bottom - height),
                 (3, left, bottom - height)]
        wide = right - left > 6 * width
        if wide and bottom - top < 6 * height:  # a row: in its first gap, close to what it says
            spots += [(-3 + 2 * (a - left) / (right - left), a, center) for a in range(left, right - width, CELL)]
        reach = left - width, top - height, right + width, bottom + height
        # What lies around this one, but not what it is a part of.
        others = [other for other in labels.values() if shared(reach, other) and not (
            other[0] <= left and other[1] <= top and other[2] >= right and other[3] >= bottom)]
        taken = [box for box in placed.values() if shared(reach, box)]
        best = None
        for cost, a, b in spots:
            a = min(max(a, x), x + across - width)
            b = min(max(b, y), y + down - height)
            box = a, b, a + width, b + height
            gap = 0 if cost >= 0 else 2 * CELL  # in a row, stay clear of its words
            cost += busy(a - gap, b - gap // 2, a + width + gap, b + height + gap // 2) + sum(shared(box, other) for other in others) / CELL ** 2 + (
                1000 * sum(shared(box, other) for other in taken))
            if not wide:
                cost += shared(box, (left, top, right, bottom)) / 2 / CELL ** 2
            if best is None or cost < best[0]:
                best = cost, box
        placed[text] = best[1]
    return placed


class CursorInfo(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("cursor", w.HANDLE), ("at", w.POINT)]


# Windows Terminal and the classic console keep the arrow pointer over text.
TERMINALS = {"CASCADIA_HOSTING_WINDOW_CLASS", "ConsoleWindowClass"}


def move_pointer(x, y):
    # Not SetCursorPos: the screenshot window ignores drags made with it.
    left, top, width, height = map(user32.GetSystemMetrics, (76, 77, 78, 79))
    move_absolute_all_monitors = 0x0001 | 0x8000 | 0x4000
    user32.mouse_event(move_absolute_all_monitors, int((x - left + .5) * 65536 / width),
                       int((y - top + .5) * 65536 / height), 0, 0)


def drag_and_copy(start, end):
    """Drag over the text between two points, and have the app copy it."""
    # shortcut: text that starts in a link or button cannot be dragged over, in most apps.
    left_down, left_up = BUTTONS[ord("Q")]
    move_pointer(*end)
    time.sleep(.08)  # for the app to change the pointer shape
    if over_text():  # drop an old selection, or else this would drag that text elsewhere
        user32.mouse_event(left_down, 0, 0, 0, 0)
        user32.mouse_event(left_up, 0, 0, 0, 0)
        time.sleep(.05)
    move_pointer(*start)
    time.sleep(.03)
    user32.mouse_event(left_down, 0, 0, 0, 0)
    for part in (.3, .7, 1):  # apps take a single jump for a click
        time.sleep(.03)
        move_pointer(*(round(a + (b - a) * part) for a, b in zip(start, end)))
    time.sleep(.03)
    user32.mouse_event(left_up, 0, 0, 0, 0)
    time.sleep(.08)
    # Ctrl+Insert, as in a terminal Ctrl+C would stop the program if nothing got selected.
    for key, flags in ((0x11, 0), (0x2D, 1), (0x2D, 3), (0x11, 2)):
        user32.keybd_event(key, 0, flags, 0)


def monitors():
    """Every monitor as (left, top, right, bottom)."""
    found = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)
    def add(monitor, dc, rect, data):
        rect = rect.contents
        found.append((rect.left, rect.top, rect.right, rect.bottom))
        return True

    user32.EnumDisplayMonitors(None, None, add, 0)
    return sorted(found)


def carry(x, y, source, target):
    """The point as far across and down one area as (x, y) is on another, corner to corner."""
    left, top, right, bottom = source
    to_left, to_top, to_right, to_bottom = target
    return (to_left + round((x - left) * (to_right - to_left - 1) / (right - left - 1)),
            to_top + round((y - top) * (to_bottom - to_top - 1) / (bottom - top - 1)))


def on_next_monitor(x, y, screens):
    """The point as far across and down the next monitor as (x, y) is on its own."""
    for i, screen in enumerate(screens):
        if screen[0] <= x < screen[2] and screen[1] <= y < screen[3]:
            return carry(x, y, screen, screens[(i + 1) % len(screens)])
    return x, y


def map_frame(x, y, area):
    """Where to put the map of an area, so that (x, y) on it stands for (x, y) itself."""
    left, top, right, bottom = area
    width, height = (right - left) // MAP_SCALE, (bottom - top) // MAP_SCALE
    across, down = carry(x, y, area, (0, 0, width, height))
    return x - across, y - down, x - across + width, y - down + height


def activate_under_pointer():
    window = user32.GetAncestor(user32.WindowFromPoint(w.POINT(*pointer())), 2)
    # Windows only lets a program switch windows right after it has sent input.
    for up in (0, 2):
        user32.keybd_event(UNUSED_KEY, 0, up, 0)
    user32.SetForegroundWindow(window)


def monitor_at(x, y):
    return next((area for area in monitors()
                 if area[0] <= x < area[2] and area[1] <= y < area[3]), monitors()[0])


def pointer():
    at = w.POINT()
    user32.GetCursorPos(ctypes.byref(at))
    return at.x, at.y


def over_text():
    # shortcut: goes by the pointer shape, so apps drawing their own I-beam are missed
    # (tapping right Ctrl gets you typing there); ask UI Automation if that gets in the way.
    info = CursorInfo(ctypes.sizeof(CursorInfo))
    user32.GetCursorInfo(ctypes.byref(info))
    if info.cursor == user32.LoadCursorW(None, 32513):  # IDC_IBEAM
        return True
    name = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(
        user32.GetAncestor(user32.WindowFromPoint(info.at), 2), name, len(name))
    return name.value in TERMINALS


class WindowClass(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("procedure", w.LPVOID), ("class_extra", ctypes.c_int),
                ("window_extra", ctypes.c_int), ("instance", w.HINSTANCE), ("icon", w.HANDLE),
                ("cursor", w.HANDLE), ("background", w.HANDLE), ("menu", w.LPCWSTR),
                ("name", w.LPCWSTR)]


class NotifyIcon(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("window", w.HWND), ("id", w.UINT), ("flags", w.UINT),
                ("message", w.UINT), ("icon", w.HANDLE), ("tip", w.WCHAR * 128),
                ("state", w.DWORD), ("state_mask", w.DWORD), ("info", w.WCHAR * 256),
                ("version", w.UINT), ("title", w.WCHAR * 64), ("info_flags", w.DWORD),
                ("guid", ctypes.c_byte * 16), ("info_icon", w.HANDLE)]


class Tray(threading.Thread):
    """The icon by the clock, and its menu."""
    CLICKED = 0x8003
    MENU = {1: ("help", "Hướng dẫn"), 2: ("quit", "Thoát noosmouse")}

    def __init__(self, events):
        super().__init__(daemon=True)
        self.events = events
        self.icon = None
        self.callback = WNDPROC(self.on_message)  # keep a reference: Windows calls it

    def run(self):
        # Explorer sends this when it restarts, having lost every icon.
        self.taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
        window_class = WindowClass(
            procedure=ctypes.cast(self.callback, w.LPVOID).value, name="noosmouseTray")
        user32.RegisterClassW(ctypes.byref(window_class))
        window = user32.CreateWindowExW(
            0, "noosmouseTray", None, 0, 0, 0, 0, 0, None, None, None, None)
        side = user32.GetSystemMetrics(49)
        picture = user32.LoadImageW(
            None, ICON, 1, side, side, 0x10)
        self.icon = NotifyIcon(
            size=ctypes.sizeof(NotifyIcon), window=window, id=1, flags=0x1 | 0x2 | 0x4 | 0x10,
            message=self.CLICKED, icon=picture, tip="noosmouse: chạm Ctrl phải để bật",
            title="noosmouse đang chạy", info_flags=0x10,  # no sound
            info="Chạm Ctrl phải để bật chế độ chuột. Bấm icon cạnh đồng hồ để xem hướng dẫn.")
        shell32.Shell_NotifyIconW(0, ctypes.byref(self.icon))
        self.icon.flags &= ~0x10  # announce it only once
        message = w.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.DispatchMessageW(ctypes.byref(message))

    def on_message(self, window, message, wide, long):
        if message == self.taskbar_created and self.icon:
            shell32.Shell_NotifyIconW(0, ctypes.byref(self.icon))
        elif message == self.CLICKED and long in (0x0202, 0x0205):  # either button let go
            menu = user32.CreatePopupMenu()
            for number, (_, text) in self.MENU.items():
                user32.AppendMenuW(menu, 0, number, text)
            user32.SetForegroundWindow(window)  # else a click elsewhere does not close it
            chosen = user32.TrackPopupMenu(menu, 0x0100, *pointer(), 0, window, None)
            user32.DestroyMenu(menu)
            if chosen:
                self.events.put(self.MENU[chosen][0])
        return user32.DefWindowProcW(window, message, wide, long)

    def remove(self):
        if self.icon:
            shell32.Shell_NotifyIconW(2, ctypes.byref(self.icon))


class Lens:
    """A square around the pointer that magnifies what is under it, live.

    It has its own thread, as each update waits for the monitor to refresh.
    """
    SIDE, BORDER = 400, 3

    def __init__(self):
        self.factor = None  # None while off
        self.still = None  # where to stay, instead of following the pointer
        self.below = -1  # stay just below this window, or (-1) on top of everything
        self.thread = None
        self.window_class = WindowClass(
            procedure=ctypes.cast(user32.DefWindowProcW, w.LPVOID).value,
            background=gdi32.CreateSolidBrush(0x303BFF), name="noosmouseLens")
        user32.RegisterClassW(ctypes.byref(self.window_class))

    def seen(self):
        """The part of the screen that shows while it stays still: (left, top, right, bottom)."""
        (x, y), half = self.still, self.SIDE // self.factor // 2
        return x - half, y - half, x + half, y + half

    def on_glass(self, x, y):
        """Where a point of the screen shows while it stays still."""
        middle_x, middle_y = self.still
        return middle_x + (x - middle_x) * self.factor, middle_y + (y - middle_y) * self.factor

    def show(self, factor):
        opening = factor and not self.factor
        self.factor = factor
        if opening:  # a thread still closing the last lens cannot be reused
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()

    def run(self):
        magnification.MagInitialize()
        # Topmost, layered and transparent to clicks, so the mouse works through it;
        # no activation, no taskbar button.
        window = user32.CreateWindowExW(
            0x8 | 0x80000 | 0x20 | 0x08000000 | 0x80, "noosmouseLens", None, 0x80000000,
            0, 0, 0, 0, None, None, None, None)
        user32.SetLayeredWindowAttributes(window, 0, 255, 2)
        glass = user32.CreateWindowExW(
            0, "Magnifier", None, 0x40000000 | 0x10000000, self.BORDER, self.BORDER,
            self.SIDE, self.SIDE, window, None, None, None)
        message = w.MSG()
        shown, hidden = None, False
        while (factor := self.factor) and self.thread is threading.current_thread():
            while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
                user32.DispatchMessageW(ctypes.byref(message))
            if factor != shown:
                magnification.MagSetWindowTransform(
                    glass, (ctypes.c_float * 9)(factor, 0, 0, 0, factor, 0, 0, 0, 1))
                shown = factor
            still = self.still
            if bool(still) != hidden:  # the overlay draws a pointer on the glass instead
                hidden = bool(still)
                magnification.MagShowSystemCursor(not hidden)
            x, y = still or pointer()
            half, outer = self.SIDE // 2 + self.BORDER, self.SIDE + 2 * self.BORDER
            user32.SetWindowPos(window, self.below, x - half, y - half, outer, outer,
                                0x0010 | 0x0040)  # do not activate, show
            seen = self.SIDE // factor // 2
            magnification.MagSetWindowSource(
                glass, w.RECT(x - seen, y - seen, x + seen, y + seen))
            user32.InvalidateRect(glass, None, True)
            time.sleep(.005)
        magnification.MagShowSystemCursor(True)
        user32.DestroyWindow(window)
        magnification.MagUninitialize()


class Overlay:
    CLEAR = "#010203"  # drawn as fully transparent

    def __init__(self):
        self.events = queue.Queue()
        self.picker = None
        self.glide_start = None
        self.toggle_since = None  # when the toggle key went down
        self.labels = None  # {text: target} while labels are on; empty while looking
        self.typed = ""  # of a label
        self.only_move = False  # whether picking a label leaves out the click
        self.areas = []  # while splitting in nine: the whole monitor, down to where we are
        self.spots = []  # remembered, until noosmouse quits
        self.map = None  # while its key is held: (monitor, where the map is, picture, start)
        self.wanted = None  # the text to find, or None
        self.chosen = 0  # which of the matches Enter clicks
        self.lines, self.matches = None, []  # what the screen says; empty while reading
        self.choosing = False  # whether text is being chosen, among self.lines
        self.notice = None  # what to say for a moment
        self.at = self.mark = None  # the word (line, word) it is at, and the one it began at
        self.buttons = set()  # keys of the mouse buttons now held down
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.iconbitmap(default=ICON)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True, "-transparentcolor", self.CLEAR)
        self.canvas = tk.Canvas(self.root, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.lens = Lens()
        self.tray = Tray(self.events)
        self.keyboard = Keyboard(self.events)
        self.keyboard.in_use = self.in_use
        self.keyboard.start()
        self.root.after(10, self.poll)

    def poll(self):
        self.root.after(10, self.poll)  # first, so an error below cannot stop it
        while not self.events.empty():
            event = self.events.get()
            if event == "hotkey-taken":
                messagebox.showerror(
                    "noosmouse", "Alt+1 đang được dùng (có thể noosmouse đã chạy rồi).")
                self.quit()
                return
            if event == "quit":
                self.quit()
                return
            if event == "ready":
                self.tray.start()
            elif event == "help":
                messagebox.showinfo("noosmouse", HELP)
            elif event == "open":
                self.open()
            elif event == "close":
                if self.picker:
                    self.close()
            elif isinstance(event, tuple) and event[0] == "lens":
                if self.lens.still:  # another part of the screen is about to show
                    self.lens.still = pointer() if event[1] else None
                self.lens.show(event[1])
                if self.picker:
                    self.draw()
            elif isinstance(event, tuple) and event[0] == "words":
                if self.lines is event[1] and (self.wanted is not None or self.choosing):
                    self.lines = event[2]
                    if self.choosing:
                        self.lines = split_columns(self.lines)
                        self.at = nearest_word(self.lines, *pointer())
                        self.choosing = self.at is not None
                        self.draw()
                    else:
                        self.match()
            elif isinstance(event, tuple) and event[0] == "text":
                self.copy(*event[1:])
            elif isinstance(event, tuple) and event[0] == "repeat":
                if self.choosing and event[1] in STEPS:
                    self.press(event[1])
            elif isinstance(event, tuple) and event[0] == "labels":
                self.show_labels(*event[1:])
            elif event == ("up", MAP):
                self.leave_map()
            elif event == ("up", HOLD_LENS):
                self.lens.still = None
                if self.picker:
                    self.draw()
            elif isinstance(event, tuple):
                if event[1] in self.buttons:
                    self.release_buttons({event[1]})
                    if event[1] == ord("Q") and not self.lens.still and over_text():
                        self.keyboard.text_until = time.perf_counter() + DOUBLE_SECONDS
                    if not self.lens.still:  # there, rounding to a pixel would show
                        self.picker.start_at(*pointer())
                    self.draw()
            elif self.picker:
                self.press(event)
        text_until = self.keyboard.text_until
        if self.picker and text_until and time.perf_counter() > text_until:
            self.close()
        if self.toggle_tapped():
            if self.picker:
                self.close()
            else:
                self.keyboard.resume()
        self.glide()

    def toggle_tapped(self):
        now = time.perf_counter()
        if not user32.GetAsyncKeyState(TOGGLE) & 0x8000:
            since, self.toggle_since = self.toggle_since, None
            return since is not None and now - since < TAP_SECONDS
        if any(user32.GetAsyncKeyState(vk) & 0x8000
               for vk in range(1, 255) if vk not in (0x11, TOGGLE)):
            self.toggle_since = -math.inf  # part of a shortcut or a Ctrl+click
        elif self.toggle_since is None:
            self.toggle_since = now
        return False

    def glide(self):
        if self.picker and self.picker.cells and pointer() != self.picker.center():
            self.picker.follow(*pointer())  # the real mouse was moved
            self.stay_on_map()
            if not self.labels:
                self.draw()
        arrows = [vk for vk in ARROWS if vk in self.keyboard.held]
        if not (arrows and self.picker and self.picker.cells) or (
                self.wanted is not None or self.choosing):
            self.glide_start = None
            return
        now = time.perf_counter()
        if self.glide_start is None:
            self.glide_start = self.glide_last = now
        elapsed = now - self.glide_last
        for vk, pace in PACES.items():
            if vk in self.keyboard.held:
                elapsed *= pace
        if self.map:
            elapsed *= MAP_PACE
        if self.lens.still:
            elapsed *= MAP_PACE / self.lens.factor
        self.picker.glide(arrows, now - self.glide_start, elapsed)
        self.glide_last = now
        self.stay_on_map()
        move_pointer(*self.picker.center())
        self.draw()

    def open_map(self, area):
        frame = left, top, right, bottom = map_frame(*pointer(), area)
        width, height = right - left, bottom - top
        pixels = capture(area, width, height)
        colors = bytearray(width * height * 3)
        for i in range(3):  # blue, green, red to red, green, blue
            colors[i::3] = pixels[2 - i::4]
        picture = tk.PhotoImage(master=self.root, data=b"P6 %d %d 255\n" % (width, height) + colors)
        self.map = area, frame, picture, pointer()
        self.draw()

    def stay_on_map(self):
        if self.map or self.lens.still:
            x, y = self.picker.center()
            left, top, right, bottom = self.map[1] if self.map else self.lens.seen()
            inside = min(max(x, left), right - 1), min(max(y, top), bottom - 1)
            if inside != (x, y):
                self.picker.follow(*inside)
                move_pointer(*inside)

    def leave_map(self):
        if not self.map:
            return
        area, frame, _, start = self.map
        self.map = None
        if self.picker.center() != start:  # else it would shift by a pixel or two
            move_pointer(*carry(*self.picker.center(), frame, area))
        self.picker.start_at(*pointer())
        self.draw()

    def open(self):
        # The whole virtual desktop, so every monitor is reachable.
        x, y, width, height = map(user32.GetSystemMetrics, (76, 77, 78, 79))
        self.picker = Picker((x, y, width, height))
        self.picker.start_at(*pointer())
        # Browsers only describe a page some time after being asked, so ask before A is pressed.
        threading.Thread(target=look_in, args=(user32.GetForegroundWindow(),), daemon=True).start()
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.draw()
        self.lens.below = window = user32.GetAncestor(self.root.winfo_id(), 2)
        # Before it shows, else Windows takes this for a full-screen app and turns on Do Not Disturb.
        user32.SetPropW(window, "NonRudeHWND", 1)
        self.root.deiconify()
        self.root.lift()
        self.root.update_idletasks()
        style = user32.GetWindowLongPtrW(window, -20)
        # No activation, no taskbar button, clicks pass through.
        user32.SetWindowLongPtrW(window, -20, style | 0x08000000 | 0x80 | 0x20)
        user32.SetWindowDisplayAffinity(window, 0x11)  # keep the ring out of screenshots

    def release_buttons(self, keys):
        for vk in self.buttons & keys:
            user32.mouse_event(BUTTONS[vk][1], 0, 0, 0, 0)
        self.buttons -= keys

    def look_for_labels(self, labels):
        """Runs on its own thread, as a slow app can take a while to answer."""
        most = {}
        # Browsers and the like only describe their content some time after being asked.
        for wait in (0, .4, 1):
            time.sleep(wait)
            # One by one: UI Automation fails when several threads start it at once.
            found = {window: look_in(window) for window in windows_in_view()}
            # Not for small changes: labels would jump.
            if any(len(targets) > most.get(window, 0) * 1.5 for window, targets in found.items()):
                most = {window: len(targets) for window, targets in found.items()}
                self.events.put(("labels", labels, list(found.values())))
        self.events.put(("labels", labels, None))

    def look_for_drawn(self, labels, area):
        self.events.put(("labels", labels, [look_at(area)]))
        self.events.put(("labels", labels, None))

    def look_for_words(self, lines, area):
        try:
            found = read_words(area)
        except OSError:
            found = []
        self.events.put(("words", lines, found))

    def match(self):
        self.chosen = 0
        self.matches = find_text(self.lines, plain(self.wanted)) if self.wanted and self.lines else []
        self.draw()

    def press_in_find(self, vk):
        """Return whether the key was meant for finding text."""
        letter = chr(vk)
        if vk == BACKSPACE and self.wanted:
            self.wanted = self.wanted[:-1]
        elif "A" <= letter <= "Z" or "0" <= letter <= "9":
            self.wanted += letter
        elif vk in ARROWS:
            if self.matches:
                self.chosen = (self.chosen + sum(ARROWS[vk])) % len(self.matches)
                self.draw()
            return True
        elif vk == ENTER:
            if self.matches:
                left, top, right, bottom = self.matches[self.chosen]
                self.wanted = None
                if self.choosing:
                    self.at = nearest_word(self.lines, left, (top + bottom) // 2)
                    self.draw()
                else:
                    self.click_at((left + right) // 2, (top + bottom) // 2)
                return True
        elif vk != 0x20:  # Space changes nothing, as spaces do not count
            self.wanted = None
            self.draw()
            return vk == BACKSPACE
        self.match()
        return True

    def press_in_text(self, vk):
        """Return whether the key was meant for choosing text."""
        if vk in STEPS:
            if self.at:
                self.at = step(self.lines, self.at, STEPS[vk])
        elif vk == MARK:
            self.mark = None if self.mark else self.at
        elif vk in (COPY, ENTER):
            if self.at:
                boxes = words_between(self.lines, self.mark or self.at, self.at)
                self.choosing = False
                (left, top, _, bottom), (_, high, right, low) = boxes[0], boxes[-1]
                threading.Thread(target=self.take_text, daemon=True, args=(
                    (left + 1, (top + bottom) // 2), (right - 1, (high + low) // 2))).start()
        elif vk == FIND:
            if self.at:
                self.wanted, self.matches = "", []
        else:
            self.choosing = False
            self.draw()
            return vk in (BACKSPACE, CHOOSE)
        self.draw()
        return True

    def take_text(self, start, end):
        """Runs on its own thread, as a slow app can take a while to answer."""
        for wait in (0, .1, .2):  # browsers now and then mistake the place
            time.sleep(wait)
            try:
                with looking:
                    text = select_text(start, end)
            except OSError:
                text = None
            if text:
                break
        self.events.put(("text", text, start, end))

    def copy(self, text, start, end):
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.say(f"Đã copy {len(text.split())} từ")
        elif self.picker:
            self.draw()
            self.root.update_idletasks()
            before = user32.GetClipboardSequenceNumber()
            drag_and_copy(start, end)
            self.picker.start_at(*pointer())
            self.root.after(200, lambda: self.say(
                "Đã copy" if user32.GetClipboardSequenceNumber() != before else "Không copy được"))

    def say(self, text):
        self.notice = text
        if self.picker:
            self.draw()
        if text:
            self.root.after(1200, lambda: self.notice is text and self.say(None))

    def press_in_areas(self, vk):
        """Return whether the key was meant for splitting the monitor in nine."""
        if vk == BACKSPACE:
            self.areas.pop()
        elif chr(vk) in NINTHS:
            self.areas.append(ninth(self.areas[-1], chr(vk)))
        else:
            self.areas = []
            self.draw()
            if vk == ENTER:
                self.click()
            return vk == ENTER
        if self.areas:
            left, top, right, bottom = self.areas[-1]
            move_pointer(int((left + right) / 2), int((top + bottom) / 2))
            self.picker.start_at(*pointer())
            if bottom - top < 12:
                self.areas = []  # too small to split
        self.draw()
        return True

    def remember(self):
        x, y = pointer()
        near = [spot for spot in self.spots if math.dist(spot, (x, y)) < 10]
        if near:
            self.spots = [spot for spot in self.spots if spot not in near]
        else:
            self.spots.append((x, y))
        self.draw()

    def click_at(self, x, y):
        move_pointer(x, y)
        self.picker.start_at(*pointer())
        self.draw()
        # Give the app time to change the pointer shape: over_text goes by it.
        self.root.after(80, self.click)

    def show_labels(self, labels, windows):
        if labels is not self.labels or self.typed:
            return  # closed meanwhile, or in use
        if windows:
            labels.clear()
            labels.update(label_targets(windows))
            x, y, width, height = screen = self.picker.screen
            columns, rows = width // CELL, height // CELL
            pixels = capture((x, y, x + width, y + height), columns, rows)  # leaves out the overlay
            self.places = place_labels(labels, screen, busy_in(pixels, columns, rows, screen))
            self.draw()
        elif not labels:
            self.labels = None  # nothing found

    def press_in_labels(self, vk):
        """Return whether the key was meant for the labels."""
        letter = chr(vk)
        if vk == BACKSPACE and self.typed:
            self.typed = self.typed[:-1]
        elif letter not in LABEL_LETTERS:
            self.labels, self.typed = None, ""
            self.draw()
            return vk == BACKSPACE
        elif any(text.startswith(self.typed + letter) for text in self.labels):
            self.typed += letter
            if self.typed in self.labels:
                left, top, right, bottom, _ = self.labels[self.typed]
                self.labels, self.typed = None, ""
                x, y = (left + right) // 2, (top + bottom) // 2
                if self.only_move:
                    move_pointer(x, y)
                    self.picker.start_at(*pointer())
                else:
                    self.click_at(x, y)
        self.draw()
        return True

    def click(self):
        if self.picker and self.picker.cells and not self.buttons:
            self.press(ord("Q"))
            self.events.put(("up", ord("Q")))

    def in_use(self):
        """Whether something is on that Esc ends. The keyboard thread asks this."""
        picker = self.picker
        return bool(picker and (not picker.cells or self.map or self.lens.still or self.areas or
                                self.choosing or self.labels is not None or self.wanted is not None))

    def end_all(self):
        self.labels, self.typed = None, ""
        self.areas, self.wanted, self.map, self.choosing = [], None, None, False
        self.lens.still = None

    def cancel(self):
        if self.map:
            move_pointer(*self.map[3])  # back to where it was
        self.end_all()
        self.picker.start_at(*pointer())
        self.draw()

    def press_command(self, vk):
        """Start what this key stands for; return whether it does."""
        area = monitor_at(*pointer())
        if vk in (SHOW_LABELS, SHOW_DRAWN):
            self.labels, self.only_move = {}, False
            look, args = (self.look_for_labels, ()) if vk == SHOW_LABELS else (
                self.look_for_drawn, (area,))
            threading.Thread(target=look, args=(self.labels, *args), daemon=True).start()
        elif vk == SHOW_SPOTS:
            if self.spots:
                self.labels, self.only_move = {}, True
                self.show_labels(self.labels, [
                    [(x - 9, y - 9, x + 9, y + 9, True) for x, y in self.spots]])
        elif vk == REMEMBER:
            self.remember()
        elif vk == MAP:
            self.open_map(area)
        elif vk == HOLD_LENS and self.lens.factor:
            self.lens.still = pointer()
            self.draw()
        elif vk == THIRDS:
            self.areas = [area]
            self.draw()
        elif vk == CHOOSE and not self.buttons:
            window = w.RECT()
            user32.GetWindowRect(w.HWND(user32.GetAncestor(
                user32.WindowFromPoint(w.POINT(*pointer())), 2)), ctypes.byref(window))
            area = (max(area[0], window.left), max(area[1], window.top),
                    min(area[2], window.right), min(area[3], window.bottom))
            self.choosing, self.at, self.mark, self.lines = True, None, None, []
            threading.Thread(target=self.look_for_words, args=(self.lines, area),
                             daemon=True).start()
            self.draw()
        elif vk == FIND:
            self.wanted, self.lines, self.matches = "", [], []
            threading.Thread(target=self.look_for_words, args=(self.lines, area),
                             daemon=True).start()
            self.draw()
        else:
            return False
        return True

    def press(self, vk):
        if vk == ESC:
            self.cancel()
            return
        if (self.map or self.lens.still) and vk != F12:
            if vk not in BUTTONS:
                return
            self.leave_map()
        if self.labels is not None and self.press_in_labels(vk):
            return
        if self.wanted is not None and self.press_in_find(vk):
            return
        if self.choosing and self.press_in_text(vk):
            return
        if self.areas and self.press_in_areas(vk):
            return
        if self.picker.cells and self.press_command(vk):
            return
        if vk in BUTTONS and self.picker.cells:
            self.buttons.add(vk)
            user32.mouse_event(BUTTONS[vk][0], 0, 0, 0, 0)
            return
        if vk in SCROLLS:
            if self.picker.cells:  # the pointer is on the target
                wheel, amount = SCROLLS[vk]
                user32.mouse_event(wheel, 0, 0, amount, 0)
            return
        picker = self.picker
        if vk == GRID:
            if picker.cells:
                picker.cells, picker.column = [], None
            else:
                picker.start_at(*pointer())
            self.draw()
            return
        if vk == NEXT_MONITOR and picker.cells:
            move_pointer(*on_next_monitor(*pointer(), monitors()))
            if not self.buttons:  # switching windows would break off a drag
                activate_under_pointer()
            picker.start_at(*pointer())
            self.draw()
            return
        action = picker.press(vk)
        if action is None:
            if self.picker.cells:
                move_pointer(*self.picker.center())
            self.draw()
            return
        self.quit()

    def quit(self):
        self.close()
        self.tray.remove()
        self.lens.show(None)
        if self.lens.thread:
            self.lens.thread.join(1)  # it shows the system pointer again as it ends
        self.root.destroy()

    def close(self):
        self.picker = None
        self.end_all()
        self.lens.below = -1
        self.release_buttons(set(BUTTONS))  # never leave one stuck down
        self.keyboard.release()
        self.root.withdraw()

    def draw(self):
        picker, canvas = self.picker, self.canvas
        left, top = picker.screen[:2]
        self.root.lift()  # the screenshot window opens on top of the ring and grid
        canvas.delete("all")
        if picker.cells:
            self.root.attributes("-alpha", 1)
            canvas.configure(bg=self.CLEAR)
            if self.labels:
                fill, ink, border = LABEL_COLORS
                shown = [(text, place) for text, place in self.places.items()
                         if text.startswith(self.typed)]
                for text, (a, b, c, d) in shown:  # first, to be below every label
                    x, y = link_to((a, b, c, d), self.labels[text])
                    canvas.create_line((a + c) // 2 - left, (b + d) // 2 - top, x - left, y - top,
                                       fill=fill, width=3)
                for text, (a, b, c, d) in shown:
                    canvas.create_rectangle(a - left, b - top, c - left, d - top,
                                            fill=fill, outline=border)
                    canvas.create_text(a - left + 4, b - top + 10, text=text, anchor="w",
                                       fill=ink, font=("Consolas", -18, "bold"))
                return
            if self.areas:
                self.draw_ninths(left, top)
            if self.wanted is not None:
                self.draw_matches(left, top)
            if self.choosing:
                self.draw_chosen(left, top)
            if self.notice:
                self.tag_on_top(self.notice, left, top)
            for x, y in self.spots:
                canvas.create_oval(x - left - 4, y - top - 4, x - left + 4, y - top + 4,
                                   outline=LABEL_COLORS[2], fill=LABEL_COLORS[0])
            x, y = picker.center()
            if self.map:
                area, (a, b, c, d), picture, _ = self.map
                canvas.create_image(a - left, b - top, image=picture, anchor="nw")
                canvas.create_rectangle(a - left - 1, b - top - 1, c - left, d - top,
                                        outline="#ff3b30", width=2)
                x, y = carry(x, y, (a, b, c, d), area)  # the ring shows where this leads
            if self.lens.still:
                # The exact place and not the pixel, so it moves smoothly.
                x, y, width, height = picker.cells[-1]
                x, y = self.lens.on_glass(x + width / 2, y + height / 2)
                canvas.create_polygon([value for a, b in ARROW for value in (
                    x - left + a, y - top + b)], fill="white", outline="black")
            x, y = x - left, y - top
            canvas.create_oval(x - 18, y - 18, x + 18, y + 18, outline="#ff3b30", width=3)
            return
        self.root.attributes("-alpha", .6)
        canvas.configure(bg="black")
        columns = range(len(LETTERS)) if picker.column is None else [picker.column]
        for column in columns:
            for row, letter in enumerate(LETTERS):
                x, y, width, height = picker.cell(column, row)
                x, y = x - left, y - top
                canvas.create_rectangle(x, y, x + width, y + height, outline="#666666")
                self.label(x + width / 2, y + height / 2, LETTERS[column] + letter,
                           min(height * .5, width * .4))

    def draw_ninths(self, left, top):
        for letter in NINTHS:
            a, b, c, d = ninth(self.areas[-1], letter)
            self.canvas.create_rectangle(a - left, b - top, c - left, d - top, outline="#ff3b30")
            if d - b >= 14:
                self.tag(a - left + 2, b - top + 2, letter)

    def draw_matches(self, left, top):
        for i, (a, b, c, d) in enumerate(self.matches):
            self.canvas.create_rectangle(a - left - 2, b - top - 2, c - left + 2, d - top + 2,
                                         outline="#ff3b30", width=2)
            if i == self.chosen:
                self.tag(a - left - 18, b - top - 2, "↵")
        x, y, right, _ = monitor_at(*pointer())
        self.tag((x + right) // 2 - left - 60, y - top + 8, f"Tìm: {self.wanted}_")

    def draw_chosen(self, left, top):
        if self.at:
            for a, b, c, d in words_between(self.lines, self.mark or self.at, self.at):
                self.canvas.create_rectangle(a - left - 2, b - top - 2, c - left + 2, d - top + 2,
                                             outline=LABEL_COLORS[0], width=2)
            _, a, b, c, d = self.lines[self.at[0]][self.at[1]]
            self.canvas.create_rectangle(a - left - 2, b - top - 2, c - left + 2, d - top + 2,
                                         outline="#ff3b30", width=3)
        if self.wanted is None:  # else what is being typed shows there
            self.tag_on_top("T: tìm   V: mốc đầu   Y: copy   Esc: thôi" if self.at else "Đang đọc chữ...",
                            left, top)

    def tag_on_top(self, text, left, top):
        x, y, right, _ = monitor_at(*pointer())
        self.tag((x + right) // 2 - left - 5 * len(text), y - top + 8, text)

    def tag(self, x, y, text):
        drawn = self.canvas.create_text(x + 3, y, text=text, anchor="nw", fill=LABEL_COLORS[1],
                                        font=("Consolas", -16, "bold"))
        a, b, c, d = self.canvas.bbox(drawn)
        self.canvas.tag_lower(self.canvas.create_rectangle(
            a - 3, b, c + 3, d, fill=LABEL_COLORS[0], outline=LABEL_COLORS[2]), drawn)

    def label(self, x, y, text, pixels):
        self.canvas.create_text(x, y, text=text, fill="white",
                                font=("Consolas", -max(9, int(pixels)), "bold"))


if __name__ == "__main__":
    user32.SetProcessDpiAwarenessContext(-4)  # real pixels on every monitor
    Overlay().root.mainloop()
