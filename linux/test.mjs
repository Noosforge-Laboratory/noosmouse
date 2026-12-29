// node linux/test.mjs
import assert from 'node:assert/strict'; import test from 'node:test';
import * as L from './noosmouse@noosforge/logic.js';
const S = [0, 0, 1920, 1080], T = (l, t, r, b, control = true) => ({box: [l, t, r, b], control});
test('grid: corners and middle', () => { assert.deepEqual(L.cell(S, 0, 0).slice(0, 2), [0, 0]); assert.deepEqual(L.cell(S, 25, 25).slice(2).map(Math.round), [1920, 1080]); });
test('glide: diagonal is as fast as straight, speeds up, stays on the screen', () => {
    const d = (a, held) => { const [x, y] = L.glide([900, 500], a, held, .1, S); return Math.hypot(x - 900, y - 500); };
    assert.ok(Math.abs(d(['Right'], 0) - d(['Right', 'Down'], 0)) < 1e-9); assert.ok(d(['Right'], 3) > d(['Right'], 1)); assert.equal(d(['Left', 'Right'], 0), 0);
    assert.deepEqual(L.glide([1919, 5], ['Right', 'Up'], 9, 5, S), [1919, 0]); });
test('ninth: the nine parts cover the area', () => { assert.deepEqual(L.ninth([0, 0, 900, 900], 'S'), [300, 300, 600, 600]); assert.deepEqual(L.ninth([0, 0, 900, 900], 'C'), [600, 600, 900, 900]); });
test('next monitor: corner to corner, and round', () => { const two = [[0, 0, 1920, 1080], [1920, 0, 3200, 800]];
    assert.deepEqual(L.onNextMonitor(1919, 1079, two), [3199, 799]); assert.deepEqual(L.onNextMonitor(1920, 0, two), [0, 0]); assert.deepEqual(L.onNextMonitor(5, 6, [S]), [5, 6]); });
test('labels: one letter while they last, then two, never one that starts another', () => {
    for (const n of [3, 26, 27, 80, 676, 900]) { const names = [...L.labelTargets([Array.from({length: n}, (_, i) => T(i, 0, i + 9, 9))]).keys()];
        assert.equal(names.length, Math.min(n, 676)); assert.equal(new Set(names).size, names.length); assert.ok(!names.some(a => names.some(b => a !== b && b.startsWith(a)))); if (n <= 26) assert.ok(names.every(a => a.length === 1)); } });
test('wrappers: the smaller target wins, a control in a control stays', () => {
    assert.equal(L.withoutWrappers([T(0, 0, 100, 100, false), T(10, 10, 30, 30)]).length, 1); assert.equal(L.withoutWrappers([T(0, 0, 100, 100), T(10, 10, 30, 30)]).length, 2); assert.equal(L.withoutWrappers([T(0, 0, 50, 50), T(1, 1, 49, 49)]).length, 1); });
test('placing: on the screen and not on each other', () => {
    const labels = L.labelTargets([Array.from({length: 60}, (_, i) => T((i % 10) * 90, Math.floor(i / 10) * 60, (i % 10) * 90 + 70, Math.floor(i / 10) * 60 + 24))]), p = [...L.placeLabels(labels, S).values()];
    for (const [i, a] of p.entries()) { assert.ok(a[0] >= 0 && a[1] >= 0 && a[2] <= 1920 && a[3] <= 1080); for (const b of p.slice(i + 1)) assert.ok(a[2] <= b[0] || b[2] <= a[0] || a[3] <= b[1] || b[3] <= a[1]); } });
