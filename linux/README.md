# noosmouse for Linux (GNOME)

The keys of [noosmouse for Windows](../README.md), except the one that turns it on, as a GNOME Shell extension. Works on Wayland, needs no root, does not store what you type and does not connect to the network.

![Labels on the buttons of Files and of GNOME itself](../docs/images/linux-labels.png)

Real screenshot, GNOME 50.

## Install

Needs GNOME 50 (Ubuntu 26.04).

```
./linux/install.sh
```

Log out and in again, then run `gnome-extensions enable noosmouse@noosforge`. To remove it: `./linux/install.sh --remove`.

## Keys

Press **F9** to turn mouse mode on or off, or `Super+Alt+M` if F9 is hard to reach on your keyboard. A red ring shows that it is on.

The Windows version uses Right Ctrl instead. While the extension is enabled, F9 on its own does not reach your apps; F9 with Ctrl, Alt, Shift or Super still does.

| Key | What it does |
|---|---|
| Arrows | Move the pointer, also across monitors. Hold `R` to go faster, `F` to go slower |
| `Q` `W` `E` | Left, middle, right button. `Q` `Q` double-clicks, hold to drag |
| `A` | Label buttons and links; type a label to click it |
| `Tab` | Show the grid; type the two letters of a cell to go there |
| `X` | Split the screen in nine and keep narrowing down; `Enter` clicks |
| `S` | Go to the next monitor |
| `V` / `G` | Remember this spot / go to a remembered spot |
| `PageUp` `PageDown` `Home` `End` | Scroll up, down, left, right |
| `Esc` | End labels, grid or nine parts. With nothing on, it goes to the app as usual |

After you click a text field with a label, mouse mode ends so that you can type.

## Not there yet

`D` (label by picture), `T` (find text), `C` (choose text), `Space` (map) and `Alt+1` (magnifier) are only in the Windows version. GNOME has its own magnifier: `Super+Alt+8`.

## Limits

- GNOME only. Other desktops do not let a program do this on Wayland in the same way.
- `A` shows what apps tell the accessibility service (AT-SPI). The first `A` turns the GNOME setting `toolkit-accessibility` on; it is turned off again when the extension stops. Some apps, mostly those built on Chromium, may need a restart after that, or tell nothing.
- GTK 4 apps report some places a few pixels too far up and left, so a label can point beside the middle of its button. The clicks we tried landed, but a very small target may be missed: use the arrows there.
- While mouse mode is on, letters do not reach the app. Shortcuts with Ctrl, Alt or Super do, and so does a letter with Shift.

## How it works

| File | What it does |
|---|---|
| [extension.js](noosmouse@noosforge/extension.js) | Keys, pointer, drawing |
| [logic.js](noosmouse@noosforge/logic.js) | Grid, labels and movement, ported from `noosmouse.py` |
| [targets.py](noosmouse@noosforge/targets.py) | Asks the apps what can be clicked, apart from GNOME Shell so that a slow app cannot freeze the desktop |

Tests: `node linux/test.mjs`
