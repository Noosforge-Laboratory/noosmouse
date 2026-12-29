<a id="top"></a>

<div align="center">

<img src="noosmouse.ico" width="96" alt="noosmouse">

<h1>noosmouse</h1>

<p><b>Control the mouse entirely from the keyboard</b></p>

<p>For Windows 10 (2004 or later) and Windows 11, 64-bit.<br>It does not store what you type and does not connect to the network.</p>

<p>
<img src="https://img.shields.io/badge/Windows-10_and_11-0078D4?style=flat-square" alt="Windows 10 and 11">
<img src="https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.13">
<img src="https://img.shields.io/badge/PyInstaller-one_exe-30302f?style=flat-square" alt="PyInstaller one exe">
<img src="https://img.shields.io/badge/network-none-2EAD33?style=flat-square" alt="network none">
</p>

<p>
<a href="#install"><b>Download</b></a> · <a href="#usage"><b>Keys</b></a> · <a href="#architecture"><b>Architecture</b></a> · <a href="#build-it-yourself"><b>Build it</b></a> · <a href="README.vi.md"><b>Tiếng Việt</b></a>
</p>

</div>

---

> **Status:** v1.2.0. The app is not code-signed yet, and its own help and messages are in Vietnamese.

> **Author:** [@BlackMatter-egne](https://github.com/BlackMatter-egne)

![Labels on every button and link: type the letters to click](docs/images/labels.png)

| Grid | Nine parts |
|---|---|
| ![A grid with two letters in every cell](docs/images/grid.png) | ![The screen split in nine](docs/images/nine-parts.png) |

Real screenshots of noosmouse running on Windows.

## Features

| Part | What it does |
|---|---|
| **Pointer** | Move with the arrows, faster or slower, across monitors |
| **Labels** | Put a short label on every button and link; type it to click |
| **Find text** | Search for words anywhere on the screen and click them |
| **Choose text** | Select and copy by keyboard, with keys as in Vim |
| **Grid, nine parts, map** | Three ways to jump to any place on the screen |
| **Remembered spots** | Save a place and go back to it |
| **Magnifier** | 2, 4 or 8 times |

## Architecture

```mermaid
flowchart LR
  keys["Keyboard"] --> hook["Keyboard hook"] --> modes["Mouse mode"]
  uia["Windows UI Automation"] -- "buttons, links, text" --> modes
  ocr["Windows OCR"] -- "words" --> modes
  screen["Screen picture"] -- "drawn shapes" --> modes
  modes --> overlay["Labels, grid, map, magnifier"]
  modes --> mouse["Pointer, clicks, clipboard"]
```

| Layer | Implementation |
|---|---|
| App | One Python file, standard library only |
| Windows access | `ctypes` calls to the Windows API, no extra packages |
| Overlay | Tkinter |
| Reading the screen | UI Automation first, Windows OCR for `T`, picture analysis for `D` |
| Package | PyInstaller, one `noosmouse.exe` |

## Install

> **On Linux (GNOME)?** There is a first version with the main keys: see [linux/README.md](linux/README.md). What follows is for Windows.

1. Get **`noosmouse.exe`** from the [Releases](../../releases) page. If no version is listed there yet, [build it yourself](#build-it-yourself). There is nothing to install, and Python is not needed.
2. Double-click it. If Windows says "Windows protected your PC" (the app is not code-signed yet), choose **More info**, then **Run anyway**.
3. Tap **Right Ctrl**. A red ring around the pointer means mouse mode is on; tap again to turn it off.

For help or to quit, click the noosmouse icon by the clock (it may be behind the `^` arrow). The app's own help and messages are in Vietnamese.

To start it with Windows: press `Win+R`, enter `shell:startup`, and put a shortcut to `noosmouse.exe` in the folder that opens.

### Build it yourself

Needs Python 3.13. This runs the tests, makes `dist\noosmouse.exe`, then installs and starts it on your PC:

```
powershell -ExecutionPolicy Bypass -File build.ps1
```

## Usage

| Key | What it does |
|---|---|
| Arrows | Move the pointer. Hold `R` to go faster, `F` to go slower |
| `Q` `W` `E` | Left, middle, right button. `Q` `Q` double-clicks, hold to drag |
| `A` | Label buttons and links; type a label to click it. Labels sit next to what they are for, so it stays readable |
| `D` | Label by picture, when `A` finds too little |
| `T` | Find text on the screen; arrows to choose a match, `Enter` to click it |
| `C` | Choose text as in Vim, in the window under the pointer (see below) |
| `Tab` | Show the grid; type the two letters of a cell to go there |
| `X` | Split the screen in nine and keep narrowing down |
| `Space` | Hold to show a small map; let go to be at that place |
| `S` | Go to the next monitor |
| `V` / `G` | Remember this spot / go to a remembered spot |
| `PageUp` `PageDown` `Home` `End` | Scroll up, down, left, right |
| `Alt+1` | Open the magnifier. `1` `2` `3` change its power, hold `Z` to keep it still |
| `Esc` | End whatever is on: labels, grid, finding or choosing text, map, magnifier. With nothing on, it goes to the app as usual |
| `F12` | Quit, while mouse mode is on |

### While choosing text with `C`

| Key | What it does |
|---|---|
| `H` `J` `K` `L`, `W` `B`, arrows | Move by word and line |
| `0` / `4` | Start / end of the line |
| `T` | Go to the text you type; arrows for another match, `Enter` to stay there |
| `V` | Mark where the selection begins |
| `Y` or `Enter` | Select and copy (just the one word without `V`) |
| `Esc` | Leave without copying |

## Limits

- This version is for 64-bit Windows. The [Linux version](linux/README.md) has fewer functions.
- The app needs `Alt+1`. If another app is using it, noosmouse says so and does not start.
- The text comes from the app itself, exactly as written. For apps that do not offer it, noosmouse drags over the text with the mouse instead.
- `T` and `D` read a picture of the screen, so they can miss or misread things.

## Documentation

| Document | Content |
|---|---|
| Help inside the app | Click the noosmouse icon by the clock (in Vietnamese) |
| [build.ps1](build.ps1) | Test, build, install and start |
| [test_noosmouse.py](test_noosmouse.py) | The tests |

## Contributing

Read the [contributing guide](https://github.com/Noosforge-Laboratory/.github/blob/main/CONTRIBUTING.md).

Run `python test_noosmouse.py` on Windows before you open a pull request.

## Security

noosmouse does not store what you type and does not connect to the network.

Please do not open a public issue for a security problem. Read the [security policy](https://github.com/Noosforge-Laboratory/.github/blob/main/SECURITY.md).

## License

The author has not chosen a license yet. Until a `LICENSE` file is added, all rights stay with the author.

---

<p align="center"><sub>Built by <b><a href="https://github.com/Noosforge-Laboratory">Noosforge</a></b> · <a href="#top">Back to top ↑</a></sub></p>
