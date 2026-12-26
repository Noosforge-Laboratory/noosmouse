"""Run: python test_nooskeyclone.py"""
import ctypes
import math
import queue
from types import SimpleNamespace

import nooskeyclone
from nooskeyclone import (BACKSPACE, ENTER, ESC, GRID, Keyboard, Lens, Overlay, Picker, carry, find_drawn, find_text,
                          is_target, label_targets, map_frame, ninth, on_next_monitor,
                          place_labels, plain, without_wrappers)

# A monitor to the left of the main one has negative coordinates.
p = Picker((-2600, 0, 2600, 1300))
p.press(ord("B"))
p.press(ord("C"))
assert p.cells[-1] == (-2500, 100, 100, 50)
assert p.center() == (-2450, 125)

for key in (0x20, ord("F"), ord("H")):  # unassigned
    assert p.press(key) is None and p.center() == (-2450, 125)

p.press(BACKSPACE)
assert p.column is None and not p.cells

LEFT, UP, RIGHT, DOWN = range(0x25, 0x29)


def glide(arrows, held, elapsed=.1):
    p = Picker((-2600, 0, 2600, 1300))
    p.press(ord("N"))
    p.press(ord("N"))
    x, y = p.center()
    p.glide(arrows, held, elapsed)
    return p.center()[0] - x, p.center()[1] - y


assert glide([RIGHT], 0) == glide([RIGHT], 1.5) == (35, 0)  # steady at first
assert glide([RIGHT], 2.5) == (110, 0) and glide([RIGHT], 3.5) == (185, 0)  # then even gain
assert glide([LEFT, RIGHT], 0) == (0, 0)
dx, dy = glide([RIGHT, DOWN], 0, 1)
assert abs(dx - dy) <= 1 and abs(math.hypot(dx, dy) - 350) < 2  # diagonal is not faster
assert glide([LEFT, UP], 0, 99) == (-1350, -675)  # stops at the screen edge
assert glide([RIGHT, DOWN], 0, 99) == (1249, 624)

p = Picker((-2600, 0, 2600, 1300))
for point in ((-2600, 0), (-7, 3), (-1, 1299)):  # the pointer must not creep
    p.start_at(*point)
    assert p.center() == point
    p.follow(*point)
    assert p.center() == point

screens = [(-1280, 100, 0, 820), (0, 0, 1920, 1080)]  # different sizes and heights
assert on_next_monitor(-640, 460, screens) == (960, 540)
assert on_next_monitor(960, 540, screens) == (-640, 460)
assert on_next_monitor(1919, 1079, screens) == (-1, 819)  # corners stay on screen
assert on_next_monitor(5, 6, [(0, 0, 1920, 1080)]) == (5, 6)  # only one monitor

keyboard = Keyboard(queue.Queue())
keyboard.is_shortcut = lambda vk: False  # whatever is really held down now


def swallowed(vk, message=0x0100):
    key = ctypes.c_uint32(vk)
    return keyboard.on_key(0, message, ctypes.addressof(key)) == 1


assert swallowed(ord("H")) and swallowed(GRID)
assert not swallowed(0xA0)  # or Shift+Win+S would not open the screenshot window
assert not swallowed(ESC)  # Esc belongs to the app in use
assert [keyboard.events.get() for _ in range(2)] == [ord("H"), GRID]
assert keyboard.events.empty()  # so Esc does not end mouse mode either
assert swallowed(0xA1)  # right Shift, easy to hit by mistake
assert swallowed(ord("2"))
assert swallowed(ord("2"), 0x0101) and not swallowed(ord("2"), 0x0101)  # its own key-up only
keyboard.lens_on = True
assert not swallowed(ord("1"))  # left for the lens

button, link = (10, 10, 50, 30, True), (200, 10, 260, 30, True)
row, twin = (0, 0, 300, 40, False), (11, 11, 51, 31, False)  # around both; on the button
assert sorted(without_wrappers([row, twin, link, button])) == [button, link]
item = (0, 0, 300, 41, True)  # a real control keeps its label even around others
assert item in without_wrappers([item, button])
assert label_targets([[link, button]]) == {"F": button, "J": link}  # in reading order
assert label_targets([[link], [button]]) == {"F": link, "J": button}  # first window first
for amount in (0, 1, 26, 27, 51, 52, 500, 676):
    names = list(label_targets([[(x, 0, x + 9, 9, True) for x in range(amount)]]))
    assert len(names) == amount  # each target has one, and none is the start of another
    assert not any(a != b and b.startswith(a) for a in names for b in names)
assert sum(len(text) == 1 for text in label_targets([[button] * 30])) == 25

BUTTON, EDIT, ITEM, GROUP = 50000, 50004, 50007, 50026
assert is_target(BUTTON, False, False, "") and is_target(GROUP, True, False, "Chrome")
assert not is_target(GROUP, True, False, "Qt")  # a mere panel
assert is_target(ITEM, True, False, "Qt") and not is_target(ITEM, False, False, "Chrome")
assert is_target(EDIT, True, True, "Qt") and not is_target(EDIT, True, False, "Qt")
many = label_targets([[(x, 0, x + 9, 9, True) for x in range(700)]])
crowded = place_labels(label_targets(
    [[(x, y, x + 18, y + 16, True) for x in range(-100, 100, 40) for y in range(0, 200, 25)]]),
    (-100, 0, 400, 300))
boxes = list(crowded.values())
assert not any(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
               for i, a in enumerate(boxes) for b in boxes[:i])
assert all(-100 <= a[0] and a[2] <= 300 and 0 <= a[1] and a[3] <= 300 for a in boxes)
assert place_labels({"F": button}, (0, 0, 99, 99)) == {"F": (10, 10, 26, 31)}  # its corner
assert len(many) == 676 and {len(text) for text in many} == {2}

assert plain("Đã gửi, nh6m!") == "DAGUINHOM"
line = [("Trả", 0, 0, 30, 10), ("Idi", 35, 1, 50, 11), ("tin", 55, 0, 70, 10)]
assert find_text([line], "TRA") == [(0, 0, 30, 10)]
assert find_text([line], "TRAL") == [(0, 0, 50, 11)]  # one letter misread, over two words
assert find_text([line], "TRALOI") == [(0, 0, 50, 11)]  # as Windows reads "Trả lời"
extra = [("Luru", 0, 0, 30, 10), ("thay", 35, 0, 60, 10)]  # "Lưu thay", with a letter too many
assert find_text([extra], "LUU") == [(0, 0, 30, 10)]
assert find_text([extra], "LUUTHAY") == [(0, 0, 60, 10)]
assert find_text([line], "TX") == [] and find_text([line], "TINNHAN") == []

columns, rows = 40, 20
picture = bytearray(b"\xff" * columns * rows * 4)
for left, top in ((3, 3), (6, 3), (25, 12)):  # the first two are close enough to be one
    for x in range(left, left + 2):
        for y in range(top, top + 2):
            picture[(y * columns + x) * 4 + 1] = 0
first, second = sorted(find_drawn(bytes(picture), columns, rows))
assert first == (3, 3, 8, 5) and second == (25, 12, 27, 14)
assert find_drawn(b"\xff" * columns * rows * 4, columns, rows) == []

assert ninth((-900, 0, 0, 600), "Q") == (-900, 0, -600, 200)
assert ninth((-900, 0, 0, 600), "C") == (-300, 400, 0, 600)

area = (-1920, 0, 0, 1080)
for point in ((-1920, 0), (-1, 1079), (-1000, 300), (-1920, 1079)):
    frame = map_frame(*point, area)
    assert -1920 <= frame[0] and frame[2] <= 0 and 0 <= frame[1] and frame[3] <= 1080
    assert frame[2] - frame[0] == 480 and frame[3] - frame[1] == 270
    assert math.dist(carry(*point, frame, area), point) < 4  # it stands for itself
    assert carry(frame[0], frame[1], frame, area) == (-1920, 0)  # every corner is in reach
    assert carry(frame[2] - 1, frame[3] - 1, frame, area) == (-1, 1079)
assert swallowed(0x20) and swallowed(0x20, 0x0101)
assert [keyboard.events.get() for _ in range(keyboard.events.qsize())][-2:] == [0x20, ("up", 0x20)]

clicks = []
finding = SimpleNamespace(wanted="", chosen=0, draw=lambda: None, matches=[(0, 0, 10, 10), (50, 50, 60, 60)],
                          match=lambda: None, click_at=lambda x, y: clicks.append((x, y)))
for key in b"T1":  # digits are part of the text
    assert Overlay.press_in_find(finding, key)
assert finding.wanted == "T1" and not clicks
assert Overlay.press_in_find(finding, ENTER) and clicks == [(5, 5)]  # the first match
for arrow, chosen in ((RIGHT, 1), (DOWN, 0), (LEFT, 1), (UP, 0), (UP, 1)):  # goes around
    finding.wanted = "T"
    assert Overlay.press_in_find(finding, arrow) and finding.chosen == chosen
assert Overlay.press_in_find(finding, ENTER) and clicks[-1] == (55, 55)

for factor in nooskeyclone.LENSES.values():
    lens = SimpleNamespace(factor=factor, SIDE=Lens.SIDE, still=(700, 400))
    left, top, right, bottom = Lens.seen(lens)
    # What it shows fills the glass, which has its middle at the still point.
    assert Lens.on_glass(lens, left, top) == (500, 200)
    assert Lens.on_glass(lens, right, bottom) == (900, 600)
print("ok")
