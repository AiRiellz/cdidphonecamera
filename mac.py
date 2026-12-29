"""Fake mouse and keyboard, and finding the game window, on macOS. Same functions as windows.py."""
import time

import mss.darwin
import objc
import Quartz as Q

TITLE_BAR = 28           # height of a normal window's title bar
KEYCODES = {"q": 12, "w": 13, "e": 14, "a": 0, "s": 1, "d": 2, "z": 6, "c": 8,
            "arrow_up": 126, "arrow_down": 125, "shift": 56}
SHIFT_FLAGS = Q.kCGEventFlagMaskShift | 0x2      # 0x2 = the left one
VIEW_OPTIONS = mss.darwin.IMAGE_OPTIONS          # one pixel per point, fast
PHOTO_OPTIONS = VIEW_OPTIONS & ~mss.darwin.kCGWindowImageNominalResolution   # full Retina

right_held = shift_held = False
front = None             # name, left, top, width, height of the window in front
front_time = 0.0


def setup():
    """Ask for the two permissions macOS needs. They belong to the app running this (Terminal)."""
    missing = []
    if not Q.CGPreflightPostEventAccess():
        Q.CGRequestPostEventAccess()
        missing.append("Accessibility")
    if not Q.CGPreflightScreenCaptureAccess():
        Q.CGRequestScreenCaptureAccess()
        missing.append("Screen Recording")
    if missing:
        print("macOS is blocking this:", " and ".join(missing))
        print("Open System Settings > Privacy & Security, switch on Terminal under each one,")
        print("then quit Terminal (Cmd+Q) and start this again.")


# ---------------- game window ----------------
def find_front_window():
    options = Q.kCGWindowListOptionOnScreenOnly | Q.kCGWindowListExcludeDesktopElements
    with objc.autorelease_pool():
        # sorted front to back; layer 0 = normal windows, not the menu bar, Dock or overlays
        for w in Q.CGWindowListCopyWindowInfo(options, Q.kCGNullWindowID) or ():
            box = w[Q.kCGWindowBounds]
            width, height = int(box["Width"]), int(box["Height"])
            if (w[Q.kCGWindowLayer] == 0 and w.get(Q.kCGWindowAlpha, 1) > 0
                    and min(width, height) >= 50):
                return (str(w.get(Q.kCGWindowOwnerName, "")),
                        int(box["X"]), int(box["Y"]), width, height)
    return None


def front_window():
    """Looking it up is slow and this is asked for every phone message, so keep it for a moment."""
    global front, front_time
    if time.monotonic() - front_time > 0.1:
        front = find_front_window()
        front_time = time.monotonic()
    return front


def front_title():
    """The app's name: macOS has no window title for Roblox."""
    window = front_window()
    return window[0] if window else ""


def is_fullscreen(left, top, width, height):
    """Does it reach the left, right and bottom edge of a screen? (A notch can be above it.)"""
    _, displays, count = Q.CGGetActiveDisplayList(16, None, None)
    for display in displays[:count]:
        b = Q.CGDisplayBounds(display)
        if (left == int(b.origin.x) and width == int(b.size.width)
                and top + height == int(b.origin.y + b.size.height)):
            return True
    return False


def window_area():
    """Left, top, width, height of the window in front, without its title bar."""
    window = front_window()
    if window is None:
        return 0, 0, 0, 0
    _, left, top, width, height = window
    if not is_fullscreen(left, top, width, height):
        top, height = top + TITLE_BAR, height - TITLE_BAR
    return left, top, width, height


def grab_photo(screen, box):
    mss.darwin.IMAGE_OPTIONS = PHOTO_OPTIONS
    try:
        return screen.grab(box)
    finally:
        mss.darwin.IMAGE_OPTIONS = VIEW_OPTIONS


# ---------------- fake mouse and keyboard ----------------
def post(event):
    Q.CGEventPost(Q.kCGHIDEventTap, event)


def post_mouse(kind, x, y, dx=0, dy=0):
    event = Q.CGEventCreateMouseEvent(None, kind, (x, y), Q.kCGMouseButtonRight)
    Q.CGEventSetIntegerValueField(event, Q.kCGMouseEventDeltaX, dx)
    Q.CGEventSetIntegerValueField(event, Q.kCGMouseEventDeltaY, dy)
    post(event)


def cursor():
    return Q.CGEventGetLocation(Q.CGEventCreate(None))


def move_mouse(dx, dy):
    # the game reads the distance (dx, dy); the position just has to stay inside its window
    left, top, width, height = window_area()
    at = cursor()
    x = max(left + 1, min(at.x + dx, left + width - 2))
    y = max(top + 1, min(at.y + dy, top + height - 2))
    post_mouse(Q.kCGEventRightMouseDragged if right_held else Q.kCGEventMouseMoved, x, y, dx, dy)


def right_button(down):
    global right_held
    if down:                     # the click must land inside the game
        left, top, width, height = window_area()
        x, y = left + width // 2, top + height // 2
        post_mouse(Q.kCGEventMouseMoved, x, y)
    else:
        at = cursor()
        x, y = at.x, at.y
    post_mouse(Q.kCGEventRightMouseDown if down else Q.kCGEventRightMouseUp, x, y)
    right_held = down


def scroll(notches):
    post(Q.CGEventCreateScrollWheelEvent(None, Q.kCGScrollEventUnitLine, 1, notches))


def key(name, down):
    global shift_held
    if name == "shift":
        shift_held = down
    event = Q.CGEventCreateKeyboardEvent(None, KEYCODES[name], down)
    # macOS does not work this out itself: every key press says if shift is held
    flags = Q.CGEventGetFlags(event) & ~SHIFT_FLAGS
    Q.CGEventSetFlags(event, flags | (SHIFT_FLAGS if shift_held else 0))
    post(event)
