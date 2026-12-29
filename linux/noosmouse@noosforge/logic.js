// The parts of noosmouse that need no desktop, ported from noosmouse.py. test.mjs runs them with Node.
export const LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', NINTHS = 'QWEASDZXC'; // laid out as on the keyboard
export const LABEL_LETTERS = 'FJDKSLAGHRUEIWOQPTYVMCNBXZ'; // easiest to reach first
export const ARROWS = {Left: [-1, 0], Up: [0, -1], Right: [1, 0], Down: [0, 1]};
const SPEED = 7, ACCELERATION = 15, STEADY_SECONDS = 1.5; // in grid cell heights
const clamp = (v, low, high) => Math.min(Math.max(v, low), high);
export const inside = ([l, t, r, b], x, y) => l <= x && x < r && t <= y && y < b;

/** The cell of the grid over a screen [left, top, right, bottom]. */
export function cell([l, t, r, b], column, row) {
    const w = (r - l) / LETTERS.length, h = (b - t) / LETTERS.length;
    return [l + column * w, t + row * h, l + (column + 1) * w, t + (row + 1) * h];
}
export const middle = ([l, t, r, b]) => [Math.floor((l + r) / 2), Math.floor((t + b) / 2)];

/** Where the pointer gets to in `elapsed` seconds, the arrows having been down for `held` seconds. */
export function glide([x, y], arrows, held, elapsed, screen) {
    const [dx, dy] = arrows.reduce(([a, b], k) => [a + ARROWS[k][0], b + ARROWS[k][1]], [0, 0]);
    const height = (screen[3] - screen[1]) / LETTERS.length, speed = SPEED + ACCELERATION * Math.max(0, held - STEADY_SECONDS);
    const step = speed * height * elapsed / (Math.hypot(dx, dy) || 1);
    return [clamp(x + dx * step, screen[0], screen[2] - 1), clamp(y + dy * step, screen[1], screen[3] - 1)];
}

/** The part of an area that this letter stands for. */
export function ninth([l, t, r, b], letter) {
    const i = NINTHS.indexOf(letter), row = Math.floor(i / 3), column = i % 3, w = (r - l) / 3, h = (b - t) / 3;
    return [l + w * column, t + h * row, l + w * (column + 1), t + h * (row + 1)];
}

/** The point as far across and down one area as (x, y) is on another, corner to corner. */
export function carry(x, y, [l, t, r, b], [L, T, R, B]) {
    return [L + Math.round((x - l) * (R - L - 1) / (r - l - 1)), T + Math.round((y - t) * (B - T - 1) / (b - t - 1))];
}
export function onNextMonitor(x, y, screens) {
    const i = screens.findIndex(s => inside(s, x, y));
    return i < 0 ? [x, y] : carry(x, y, screens[i], screens[(i + 1) % screens.length]);
}

/** Drop what only wraps, or sits exactly on, a smaller target. A target is {box, control, edit}. */
export function withoutWrappers(targets) {
    const size = ({box: [l, t, r, b]}) => (r - l) * (b - t), kept = [];
    for (const target of [...targets].sort((a, b) => size(a) - size(b) || Number(b.control) - Number(a.control))) {
        const [x, y] = middle(target.box);
        if (!kept.some(k => { const [a, b] = middle(k.box); return Math.max(Math.abs(x - a), Math.abs(y - b)) < 6 || (!target.control && inside(target.box, a, b)); }))
            kept.push(target);
    }
    return kept;
}

/** Give each target a letter, or two if there are too many, the first windows' first: Map of text to target. */
export function labelTargets(windows) {
    const row = t => Math.floor(t.box[1] / 20), targets = windows.flatMap(found => [...found].sort((a, b) => row(a) - row(b) || a.box[0] - b.box[0]));
    const count = LABEL_LETTERS.length, all = [...LABEL_LETTERS];
    // Each letter that starts longer labels gives up its own, for `count` new ones.
    const single = count - Math.min(count, Math.max(0, Math.ceil((targets.length - count) / (count - 1))));
    const names = [...all.slice(0, single), ...all.slice(single).flatMap(a => all.map(b => a + b))];
    return new Map(targets.slice(0, names.length).map((t, i) => [names[i], t]));
}

/** Where to draw each label: next to what it is for, where it hides least. */
export function placeLabels(labels, screen) {
    const shared = (a, b) => Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
    const placed = new Map(), boxes = [...labels.values()].map(t => t.box);
    for (const [text, {box}] of labels) {
        const [l, t, r, b] = box, w = 11 * text.length + 7, h = 21, mid = Math.floor((l + r - w) / 2), center = Math.floor((t + b - h) / 2);
        const spots = [[0, mid, b], [.1, mid, t - h], [.2, l - w, center], [.3, r, center], [2, l, b], [2, l, t - h], [2, r - w, b], [2, r - w, t - h],
            [5, l - w, t - h], [5, r, t - h], [5, l - w, b], [5, r, b], [3, r - w, center], [3, l, center], [3, r - w, t], [3, l, t], [3, r - w, b - h], [3, l, b - h]];
        const reach = [l - w, t - h, r + w, b + h], others = boxes.filter(o => shared(reach, o) && !(o[0] <= l && o[1] <= t && o[2] >= r && o[3] >= b));
        const taken = [...placed.values()].filter(p => shared(reach, p)), wide = r - l > 6 * w; let best = null;
        for (let [cost, x, y] of spots) {
            x = clamp(x, screen[0], screen[2] - w); y = clamp(y, screen[1], screen[3] - h); const at = [x, y, x + w, y + h];
            cost += others.reduce((n, o) => n + shared(at, o), 0) / 64 + 1000 * taken.reduce((n, o) => n + shared(at, o), 0) + (wide ? 0 : shared(at, box) / 128);
            if (!best || cost < best[0]) best = [cost, at];
        }
        placed.set(text, best[1]);
    }
    return placed;
}

/** The point just inside a target where the line from its label ends. */
export function linkTo([a, b, c, d], [l, t, r, B]) {
    const inset = Math.min(6, Math.floor((r - l) / 2), Math.floor((B - t) / 2));
    return [clamp((a + c) / 2, l + inset, r - inset), clamp((b + d) / 2, t + inset, B - inset)];
}
