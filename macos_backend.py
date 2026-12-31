"""macOS input and Roblox window backend.

macOS may ask for Accessibility and Screen Recording permissions the first
time this module controls input or captures the display.
"""

from AppKit import NSWorkspace
from Quartz import (
    CGWindowListCopyWindowInfo,
    kCGWindowListOptionOnScreenOnly,
    kCGWindowListExcludeDesktopElements,
    kCGNullWindowID,
)
from pynput.keyboard import Controller as KeyboardController, Key
from pynput.mouse import Controller as MouseController, Button

WINDOW_TITLE = "Roblox"

MOVE = 0x0001
RIGHT_DOWN = 0x0008
RIGHT_UP = 0x0010
WHEEL = 0x0800

keyboard = KeyboardController()
mouse_controller = MouseController()

KEYS = {
    "q": "q",
    "w": "w",
    "e": "e",
    "a": "a",
    "s": "s",
    "d": "d",
    "z": "z",
    "c": "c",
    "arrow_up": Key.up,
    "arrow_down": Key.down,
    "shift": Key.shift,
}


def key(name, down):
    value = KEYS[name]
    if down:
        keyboard.press(value)
    else:
        keyboard.release(value)


def mouse(flags, dx=0, dy=0, data=0):
    if flags == MOVE:
        mouse_controller.move(dx, dy)
    elif flags == RIGHT_DOWN:
        mouse_controller.press(Button.right)
    elif flags == RIGHT_UP:
        mouse_controller.release(Button.right)
    elif flags == WHEEL:
        notches = int(data / 120)
        if notches:
            mouse_controller.scroll(0, notches)


def roblox_focused():
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    if app is None:
        return False
    name = app.localizedName() or ""
    return WINDOW_TITLE.lower() in name.lower()


def window_area():
    """Return the Roblox window bounds in macOS screen coordinates."""
    windows = CGWindowListCopyWindowInfo(
        kCGWindowListOptionOnScreenOnly
        | kCGWindowListExcludeDesktopElements,
        kCGNullWindowID,
    )

    for window in windows:
        owner = window.get("kCGWindowOwnerName", "")
        layer = window.get("kCGWindowLayer", -1)
        bounds = window.get("kCGWindowBounds", {})

        if WINDOW_TITLE.lower() not in owner.lower() or layer != 0:
            continue
        if not bounds:
            continue

        return (
            int(bounds.get("X", 0)),
            int(bounds.get("Y", 0)),
            int(bounds.get("Width", 0)),
            int(bounds.get("Height", 0)),
        )

    return 0, 0, 0, 0


def game_area():
    if not roblox_focused():
        return None
    area = window_area()
    return area if min(area[2:]) >= 10 else None


def center_cursor():
    left, top, width, height = window_area()
    mouse_controller.position = (
        left + width // 2,
        top + height // 2,
    )


def set_process_dpi_aware():
    # macOS manages display scaling itself.
    pass
