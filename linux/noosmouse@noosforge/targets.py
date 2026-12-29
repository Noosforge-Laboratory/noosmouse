"""Tells the extension what can be clicked in the windows it names, by asking the apps through AT-SPI.

One line of JSON in, [{"id", "pid", "title", "width", "height"}, ...], one line out, {id: {"size": [w, h],
"targets": [[left, top, right, bottom, control, edit], ...]}}. Places are counted from the window's own corner,
because on Wayland an app does not know where its window is. It runs apart from GNOME Shell, so that an app which
is slow to answer cannot freeze the desktop.
"""
import json
import sys
import time

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib  # noqa: E402

R, S = Atspi.Role, Atspi.StateType
CONTROLS = {getattr(R, name) for name in (
    "BUTTON PUSH_BUTTON TOGGLE_BUTTON CHECK_BOX RADIO_BUTTON COMBO_BOX LINK MENU MENU_ITEM CHECK_MENU_ITEM RADIO_MENU_ITEM "
    "PAGE_TAB SPIN_BUTTON SLIDER PUSH_BUTTON_MENU SWITCH").split() if hasattr(R, name)}
EDITS = {R.ENTRY, R.PASSWORD_TEXT, R.TEXT, R.SPIN_BUTTON}
ITEMS = {R.LIST_ITEM, R.TREE_ITEM, R.ICON, R.TABLE_CELL}
SECONDS, NODES = 1.5, 6000  # for all windows, for one window


def box(node):
    e = node.get_extents(Atspi.CoordType.WINDOW)
    return e.x, e.y, e.x + e.width, e.y + e.height


def frame_of(window):
    """The accessible frame of a window: of the same process if there is one, then by title and size."""
    best = None
    desktop = Atspi.get_desktop(0)
    for i in range(desktop.get_child_count()):
        try:
            app = desktop.get_child_at_index(i)
            same = app.get_process_id() == window["pid"]
            for j in range(app.get_child_count()):
                frame = app.get_child_at_index(j)
                left, top, right, bottom = box(frame)
                title = bool(window["title"]) and frame.get_name() == window["title"]
                if not (same or title) or right - left < 2 or not frame.get_state_set().contains(S.SHOWING):
                    continue
                off = abs(right - left - window["width"]) + abs(bottom - top - window["height"])
                rank = same, title, -off
                if best is None or rank > best[0]:
                    best = rank, frame
        except (GLib.Error, AttributeError):  # it ended or does not answer
            continue
    return best and best[1]


def look_in(window, end):
    frame = frame_of(window)
    if not frame:
        return None
    x, y, right, bottom = box(frame)
    found, todo, seen = [], [(frame, (x, y, right, bottom))], 0
    while todo and seen < NODES and time.monotonic() < end:
        node, view = todo.pop()
        seen += 1
        try:
            role, states = node.get_role(), node.get_state_set()
            if node is not frame and not states.contains(S.SHOWING):
                continue
            place = box(node)
            a, b, c, d = max(place[0], view[0]), max(place[1], view[1]), min(place[2], view[2]), min(place[3], view[3])
            shown = c - a >= 4 and d - b >= 4
            if not shown and place[2] > place[0] and place[3] > place[1]:
                continue  # scrolled out of view, with all that is in it
            edit = role in EDITS and states.contains(S.EDITABLE)
            control = role in CONTROLS or edit
            if shown and node is not frame and (control or role in ITEMS) and states.contains(S.SENSITIVE):
                found.append([a - x, b - y, c - x, d - y, control, edit])
            clip = (a, b, c, d) if shown and role in (R.SCROLL_PANE, R.VIEWPORT, R.DOCUMENT_WEB) else view
            for i in range(min(node.get_child_count(), 500)):
                child = node.get_child_at_index(i)
                if child:
                    todo.append((child, clip))
        except (GLib.Error, AttributeError):
            continue
    return {"size": [right - x, bottom - y], "targets": found}


def main():
    Atspi.init()
    Atspi.set_timeout(400, 800)
    for line in sys.stdin:
        windows, end, answer = json.loads(line), time.monotonic() + SECONDS, {}
        for window in windows:
            try:
                looked = look_in(window, end)
            except GLib.Error:
                looked = None
            if looked:
                answer[window["id"]] = looked
        print(json.dumps(answer), flush=True)


if __name__ == "__main__":
    main()
