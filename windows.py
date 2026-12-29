"""Fake mouse and keyboard, and finding the game window, on Windows. Same functions as mac.py."""
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
ULONG_PTR = ctypes.c_size_t

MOVE, RIGHT_DOWN, RIGHT_UP, WHEEL = 0x0001, 0x0008, 0x0010, 0x0800
SCANCODES = {"q": 0x10, "w": 0x11, "e": 0x12, "a": 0x1E, "s": 0x1F, "d": 0x20, "z": 0x2C,
             "c": 0x2E, "arrow_up": 0x48, "arrow_down": 0x50, "shift": 0x2A}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class _UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _UNION)]


def send(inp):
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def mouse(flags, dx=0, dy=0, data=0):
    send(INPUT(0, _UNION(mi=MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0))))


def key(name, down):
    flags = 0x0008 | (0 if down else 0x0002)
    if name.startswith("arrow_"):
        flags |= 0x0001        # arrow keys are "extended" keys
    send(INPUT(1, _UNION(ki=KEYBDINPUT(0, SCANCODES[name], flags, 0, 0))))


def move_mouse(dx, dy):
    mouse(MOVE, dx, dy)


def right_button(down):
    if down:                     # the click must land inside the game
        left, top, width, height = window_area()
        user32.SetCursorPos(left + width // 2, top + height // 2)
    mouse(RIGHT_DOWN if down else RIGHT_UP)


def scroll(notches):
    mouse(WHEEL, data=120 * notches)


# ---------------- game window ----------------
def setup():
    user32.SetProcessDPIAware()


def front_title():
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(user32.GetForegroundWindow(), buf, 256)
    return buf.value


def window_area():
    """Left, top, width, height of the window in front, without its title bar."""
    hwnd = user32.GetForegroundWindow()
    rect, origin = wintypes.RECT(), wintypes.POINT(0, 0)
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    user32.ClientToScreen(hwnd, ctypes.byref(origin))
    return origin.x, origin.y, rect.right, rect.bottom


def grab_photo(screen, box):
    return screen.grab(box)
