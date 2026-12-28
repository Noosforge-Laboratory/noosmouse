<img src="noosmouse.ico" width="96" alt="">

# noosmouse

Control the mouse entirely from the keyboard, on Windows 10 (2004 or later) and Windows 11, 64-bit.

## Download and run

1. Get **`noosmouse.exe`** from the [Releases](../../releases/latest) page. There is nothing to install, and Python is not needed.
2. Double-click it. If Windows says "Windows protected your PC" (the app is not code-signed yet), choose **More info**, then **Run anyway**.
3. Tap **Right Ctrl**. A red ring around the pointer means mouse mode is on; tap again to turn it off.

For help or to quit, click the noosmouse icon by the clock (it may be behind the `^` arrow). The app's own help and messages are in Vietnamese.

To start it with Windows: press `Win+R`, enter `shell:startup`, and put a shortcut to `noosmouse.exe` in the folder that opens.

## Keys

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

While choosing text with `C`:

| Key | What it does |
|---|---|
| `H` `J` `K` `L`, `W` `B`, arrows | Move by word and line |
| `0` / `4` | Start / end of the line |
| `T` | Go to the text you type; arrows for another match, `Enter` to stay there |
| `V` | Mark where the selection begins |
| `Y` or `Enter` | Select and copy (just the one word without `V`) |
| `Esc` | Leave without copying |

The text comes from the app itself, exactly as written. For apps that do not offer it, noosmouse drags over the text with the mouse instead.

The app needs `Alt+1`. If another app is using it, noosmouse says so and does not start.

noosmouse does not store what you type and does not connect to the network.

## Build it yourself

Needs Python 3.13. This runs the tests, makes `dist\noosmouse.exe`, then installs and starts it on your PC:

```
powershell -ExecutionPolicy Bypass -File build.ps1
```
