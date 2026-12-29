// noosmouse for GNOME: move and click the mouse from the keyboard, with the keys of the Windows version.
//
// The keys are taken as shell shortcuts and not with a modal grab, because a modal grab would also keep the clicks
// from the apps. A shortcut with TRIGGER_RELEASE tells both when its key goes down and when it comes up again.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as L from './logic.js';

const TOGGLE = 'Control_R', SHORTCUT = '<Super><Alt>m', TAP_MS = 400, TICK_MS = 12;
const BUTTONS = {q: Clutter.BUTTON_PRIMARY, w: Clutter.BUTTON_MIDDLE, e: Clutter.BUTTON_SECONDARY};
const PACES = {r: 3, f: .25}; // held with the arrows
const SCROLLS = {Page_Up: 'UP', Page_Down: 'DOWN', Home: 'LEFT', End: 'RIGHT'};
const PINK = [.82, 0, .42], RED = [1, .23, .19];
const KEYS = [...'abcdefghijklmnopqrstuvwxyz0123456789', 'minus', 'equal', 'bracketleft', 'bracketright', 'backslash', 'semicolon', 'apostrophe',
    'grave', 'comma', 'period', 'slash', 'space', 'Tab', 'Return', 'BackSpace', '<Control>q', ...Object.keys(L.ARROWS), ...Object.keys(SCROLLS)];
const now = () => GLib.get_monotonic_time() / 1000; // ms

export default class Noosmouse extends Extension {
    enable() {
        const seat = Clutter.get_default_backend().get_default_seat();
        this.mouse = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        this.ids = new Map(); this.held = new Map(); this.buttons = new Set(); this.spots = []; this.timers = new Set(); this.on = false;
        this.reset();
        this.sheet = new St.DrawingArea({reactive: false, visible: false});
        this.sheet.connect('repaint', () => this.paint());
        this.ring = new St.Widget({reactive: false, visible: false, width: 36, height: 36, style: 'border: 3px solid #ff3b30; border-radius: 18px;'});
        for (const actor of [this.sheet, this.ring]) Main.layoutManager.addTopChrome(actor);
        this.signals = [
            [global.display, global.display.connect('accelerator-activated', (_, id) => this.ids.has(id) && this.down(this.ids.get(id)))],
            [global.display, global.display.connect('accelerator-deactivated', (_, id) => this.ids.has(id) && this.up(this.ids.get(id)))],
            [global.display, global.display.connect('grab-op-begin', () => this.listenInDrag())],
            [Main.layoutManager, Main.layoutManager.connect('monitors-changed', () => this.close())],
        ];
        this.grab(TOGGLE); this.grab(SHORTCUT); // not every keyboard has a Right Ctrl
    }

    disable() {
        this.close();
        this.ungrab([...this.ids.values()]);
        for (const [object, id] of this.signals) object.disconnect(id);
        for (const id of this.timers) GLib.source_remove(id);
        this.helper?.force_exit();
        this.opened?.set_boolean('toolkit-accessibility', false); this.opened = null;
        this.sheet.destroy(); this.ring.destroy();
        this.signals = this.timers = this.helper = this.sheet = this.ring = this.mouse = this.labels = null;
    }

    // ---- keys
    grab(key) {
        const flags = Meta.KeyBindingFlags, id = global.display.grab_accelerator(key, flags.TRIGGER_RELEASE | (key in SCROLLS ? 0 : flags.IGNORE_AUTOREPEAT));
        if (id === Meta.KeyBindingAction.NONE) { console.warn(`noosmouse: ${key} is taken`); return; }
        this.ids.set(id, key);
        Main.wm.allowKeybinding(Meta.external_binding_name_for_action(id), Shell.ActionMode.ALL);
    }
    ungrab(keys) {
        for (const [id, key] of [...this.ids]) if (keys.includes(key)) { global.display.ungrab_accelerator(id); this.ids.delete(id); }
    }
    /** Esc belongs to the app unless there is something of ours for it to end. */
    watchEsc() {
        const want = this.on && (this.grid || this.labels || this.areas.length > 0), have = [...this.ids.values()].includes('Escape');
        if (want && !have) this.grab('Escape'); else if (!want && have) this.ungrab(['Escape']);
    }
    after(ms, call) {
        const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => { const again = call() === true; if (!again) this.timers?.delete(id); return again; });
        this.timers.add(id); return id;
    }

    down(key) {
        if (key === TOGGLE) { this.watchTap(); return; }
        if (key === SHORTCUT) { this.on ? this.close() : this.open(); return; }
        if (!this.on) return;
        if (key === '<Control>q') key = 'q';
        if (!(key in SCROLLS)) this.held.set(key, {since: now(), mods: this.mods()});
        this.press(key);
    }
    up(key) {
        if (key === '<Control>q') key = 'q';
        this.held.delete(key);
        if (this.buttons.has(key)) this.release(key);
    }
    /** While a window is dragged or resized GNOME keeps every key to itself, even their coming up: listen there too. */
    listenInDrag() {
        const names = new Map([...KEYS, TOGGLE].filter(key => !key.startsWith('<')).map(key => [Clutter[`KEY_${key}`], key]));
        global.stage.get_grab_actor()?.connect('captured-event', (_, event) => {
            const type = event.type(), key = [Clutter.EventType.KEY_PRESS, Clutter.EventType.KEY_RELEASE].includes(type) && names.get(Clutter.keyval_to_lower?.(event.get_key_symbol()) ?? event.get_key_symbol());
            if (!this.on || !key) return Clutter.EVENT_PROPAGATE; // Esc goes on to GNOME, which puts the window back
            if (type === Clutter.EventType.KEY_RELEASE) this.up(key); else if (!this.held.has(key)) this.down(key);
            return Clutter.EVENT_STOP; // or the arrows would move the window a second time
        });
    }
    mods() { return global.get_pointer()[2] & (Clutter.ModifierType.SHIFT_MASK | Clutter.ModifierType.CONTROL_MASK | Clutter.ModifierType.MOD1_MASK | Clutter.ModifierType.MOD4_MASK); }

    /** Right Ctrl alone turns the mode on or off; with another key or a click in between it is only a Ctrl.
     *  The mouse may move meanwhile: a hand on it is never quite still. */
    watchTap() {
        if (this.tapping) return;
        const idle = global.backend.get_core_idle_monitor(), start = now(), tracker = global.backend.get_cursor_tracker();
        const place = () => { const [at] = tracker.get_pointer(); return `${at.x} ${at.y}`; };
        let last = 30, at = place(); this.tapping = true;
        this.after(8, () => {
            const time = now() - start;
            if (!(global.get_pointer()[2] & Clutter.ModifierType.CONTROL_MASK)) { this.tapping = false; if (time < TAP_MS) this.on ? this.close() : this.open(); return false; }
            const input = time - idle.get_idletime(), here = place(), moved = here !== at, other = input > last + 2 && !moved; at = here; last = Math.max(last, input);
            if (time > TAP_MS || other || global.get_pointer()[2] & 0x1f00) { this.after(TAP_MS, () => { this.tapping = false; }); return false; } // something else happened
            return true;
        });
    }

    // ---- the pointer
    screens() { return Main.layoutManager.monitors.map(m => [m.x, m.y, m.x + m.width, m.y + m.height]); }
    screen() { const all = this.screens(); return all.find(s => L.inside(s, ...this.at)) ?? all[0]; }
    move(x, y) {
        this.at = [x, y]; this.moved = now();
        this.mouse.notify_absolute_motion(GLib.get_monotonic_time(), Math.floor(x), Math.floor(y));
        this.ring.set_position(Math.floor(x) - 18, Math.floor(y) - 18);
    }
    hold(key) { this.buttons.add(key); this.mouse.notify_button(GLib.get_monotonic_time(), BUTTONS[key], Clutter.ButtonState.PRESSED); }
    release(key) { this.buttons.delete(key); this.mouse.notify_button(GLib.get_monotonic_time(), BUTTONS[key], Clutter.ButtonState.RELEASED); }
    /** Move there first: the app must see the pointer before the click. */
    clickAt(x, y, leave) {
        this.move(x, y);
        this.after(80, () => { if (!this.on || this.buttons.size) return; this.hold('q'); this.after(40, () => { if (this.buttons.has('q')) this.release('q'); if (leave) this.close(); }); });
    }
    tick() {
        if (!this.on) return false;
        const time = now(), mods = this.mods();
        // A key that comes up while another Shift or Ctrl is down goes unnoticed: let go of it rather than have it stick.
        for (const [key, {mods: had}] of this.held) if (mods !== had) this.up(key);
        const arrows = Object.keys(L.ARROWS).filter(k => this.held.has(k));
        if (arrows.length && !this.grid) {
            this.gliding ??= {start: time, last: time};
            let elapsed = (time - this.gliding.last) / 1000;
            for (const [key, pace] of Object.entries(PACES)) if (this.held.has(key)) elapsed *= pace;
            const [x, y] = L.glide(this.at, arrows, (time - this.gliding.start) / 1000, elapsed, this.screen()), all = this.screens();
            // Over the edge to the monitor next to it, if there is one.
            const [dx, dy] = arrows.reduce(([a, b], k) => [a + L.ARROWS[k][0], b + L.ARROWS[k][1]], [0, 0]);
            const over = elapsed && x === this.at[0] && y === this.at[1] && all.some(s => L.inside(s, x + 2 * dx, y + 2 * dy));
            this.gliding.last = time; this.move(over ? x + 2 * dx : x, over ? y + 2 * dy : y);
        } else {
            this.gliding = null;
            const [x, y] = global.get_pointer();
            if (x !== Math.floor(this.at[0]) || y !== Math.floor(this.at[1])) {
                // GNOME's barriers, such as those of the hot corner, stop a jump half way: go on to where it was meant to end.
                if (time - this.moved < 60) this.mouse.notify_absolute_motion(GLib.get_monotonic_time(), Math.floor(this.at[0]), Math.floor(this.at[1]));
                else if (time - this.moved > 100) { this.at = [x, y]; this.ring.set_position(x - 18, y - 18); } // the real mouse was moved
            }
        }
        return true;
    }

    // ---- the mode
    reset() { this.grid = false; this.column = null; this.labels = null; this.typed = ''; this.areas = []; this.onlyMove = false; }
    open() {
        this.on = true; this.reset(); this.at = global.get_pointer().slice(0, 2); this.moved = 0;
        KEYS.forEach(key => this.grab(key));
        this.sheet.set_position(0, 0); this.sheet.set_size(global.stage.width, global.stage.height);
        this.ring.set_position(this.at[0] - 18, this.at[1] - 18); this.ring.show();
        this.startHelper(); this.after(TICK_MS, () => this.tick());
    }
    close() {
        if (!this.on) return;
        this.on = false; this.reset();
        for (const key of [...this.buttons]) this.release(key); // never leave one stuck down
        this.held.clear(); this.gliding = null;
        this.ungrab([...this.ids.values()].filter(key => key !== TOGGLE && key !== SHORTCUT));
        this.sheet.hide(); this.ring.hide();
    }
    draw() {
        this.ring.visible = this.on && !this.grid && !this.labels?.size;
        this.sheet.visible = this.on && (this.grid || !!this.labels || this.areas.length > 0 || this.spots.length > 0);
        this.sheet.queue_repaint(); this.watchEsc();
    }

    press(key) {
        if (key === 'Escape') { this.reset(); this.draw(); return; }
        const letter = key.length === 1 ? key.toUpperCase() : '';
        if (this.labels && this.pressInLabels(key, letter)) return;
        if (this.areas.length && this.pressInAreas(key, letter)) return;
        if (key === 'Tab') { const grid = !this.grid; this.reset(); this.grid = grid; this.draw(); return; }
        if (this.grid) { this.pressInGrid(key, letter); return; }
        if (key in BUTTONS) this.hold(key);
        else if (key in SCROLLS) this.mouse.notify_discrete_scroll(GLib.get_monotonic_time(), Clutter.ScrollDirection[SCROLLS[key]], Clutter.ScrollSource.WHEEL);
        else if (key === 'a') this.lookForLabels();
        else if (key === 'x') { this.areas = [this.screen()]; this.draw(); }
        else if (key === 's') this.nextMonitor();
        else if (key === 'v') this.remember();
        else if (key === 'g' && this.spots.length) { this.labels = new Map(); this.onlyMove = true; this.showLabels(this.labels, [this.spots.map(([x, y]) => ({box: [x - 9, y - 9, x + 9, y + 9], control: true}))]); }
    }
    pressInGrid(key, letter) {
        const i = letter ? L.LETTERS.indexOf(letter) : -1;
        if (key === 'BackSpace') this.column = null;
        else if (i >= 0 && this.column === null) this.column = i;
        else if (i >= 0) { const at = L.middle(L.cell(this.screen(), this.column, i)); this.reset(); this.move(...at); }
        this.draw();
    }
    pressInAreas(key, letter) {
        if (key === 'BackSpace') this.areas.pop();
        else if (letter && L.NINTHS.includes(letter)) this.areas.push(L.ninth(this.areas.at(-1), letter));
        else { this.areas = []; this.draw(); if (key === 'Return') this.clickAt(...this.at); return key === 'Return'; }
        const area = this.areas.at(-1);
        if (area) { this.move(...L.middle(area)); if (area[3] - area[1] < 12) this.areas = []; } // too small to split
        this.draw(); return true;
    }
    pressInLabels(key, letter) {
        if (key === 'BackSpace' && this.typed) this.typed = this.typed.slice(0, -1);
        else if (!letter || !L.LABEL_LETTERS.includes(letter)) { this.labels = null; this.typed = ''; this.draw(); return key === 'BackSpace'; }
        else if ([...this.labels.keys()].some(text => text.startsWith(this.typed + letter))) {
            this.typed += letter; const target = this.labels.get(this.typed);
            if (target) { const at = L.middle(target.box); this.labels = null; this.typed = ''; this.onlyMove ? this.move(...at) : this.clickAt(...at, target.edit); this.onlyMove = false; } // in a field you go on to type
        }
        this.draw(); return true;
    }
    nextMonitor() {
        this.move(...L.onNextMonitor(...this.at.map(Math.floor), this.screens()));
        if (!this.buttons.size) this.windows().find(w => L.inside(w.box, ...this.at))?.window.activate(global.get_current_time()); // switching would break off a drag
    }
    remember() {
        const near = this.spots.filter(([x, y]) => Math.hypot(x - this.at[0], y - this.at[1]) < 10);
        this.spots = near.length ? this.spots.filter(s => !near.includes(s)) : [...this.spots, this.at.map(Math.floor)];
        this.draw();
    }

    // ---- labels
    /** Every window that can be seen, the topmost first. */
    windows() {
        const all = global.get_window_actors().filter(a => a.visible && a.mapped).map(a => a.meta_window).filter(w => !w.minimized && w.get_window_type() !== Meta.WindowType.DESKTOP);
        return global.display.sort_windows_by_stacking(all).reverse().map(window => { const r = window.get_frame_rect(); return {window, rect: r, box: [r.x, r.y, r.x + r.width, r.y + r.height]}; });
    }
    /** The buttons of GNOME Shell itself: top bar, dock, menus, overview. */
    shellTargets() {
        const found = [], walk = actor => {
            if (!actor.mapped || !actor.visible || actor === global.window_group || actor === this.sheet || actor === this.ring) return;
            if (actor.reactive && (actor instanceof St.Button || actor.can_focus)) {
                const [x, y] = actor.get_transformed_position(), [w, h] = actor.get_transformed_size();
                if (w >= 4 && h >= 4 && L.inside([0, 0, global.stage.width, global.stage.height], x + w / 2, y + h / 2)) found.push({box: [x, y, x + w, y + h].map(Math.round), control: true, edit: actor instanceof St.Entry});
            }
            actor.get_children().forEach(walk);
        };
        walk(Main.layoutManager.uiGroup);
        return L.withoutWrappers(found);
    }
    startHelper() {
        if (this.helper) return;
        const helper = this.helper = Gio.Subprocess.new(['python3', '-I', `${this.path}/targets.py`], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE);
        this.answers = new Gio.DataInputStream({base_stream: helper.get_stdout_pipe()}); this.asked = Promise.resolve();
        helper.wait_async(null, () => { if (this.helper === helper) this.helper = null; });
    }
    /** One question at a time: the answers come in the same order. */
    ask(windows) {
        this.startHelper(); const {helper, answers} = this;
        this.asked = this.asked.catch(() => {}).then(() => new Promise((done, failed) => {
            const line = JSON.stringify(windows.map(({window, rect}) => ({id: String(window.get_id()), pid: window.get_pid(), title: window.title, width: rect.width, height: rect.height})));
            helper.get_stdin_pipe().write_all(new TextEncoder().encode(`${line}\n`), null); // far smaller than the pipe holds
            answers.read_line_async(GLib.PRIORITY_DEFAULT, null, (stream, result) => {
                try { const [text] = stream.read_line_finish_utf8(result); if (text === null) throw new Error('the helper ended'); done(JSON.parse(text)); } catch (e) { failed(e); }
            });
        }));
        return this.asked;
    }
    /** Apps only say what can be clicked while this setting is on. disable() puts it back. */
    openApps() {
        const settings = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        if (!settings.get_boolean('toolkit-accessibility')) { settings.set_boolean('toolkit-accessibility', true); this.opened = settings; }
    }
    async targets() {
        const windows = this.windows(), answer = await this.ask(windows), found = [this.shellTargets()];
        for (const [i, {window, rect, box}] of windows.entries()) {
            const looked = answer[window.get_id()]; if (!looked) continue;
            // Some apps count from the edge of the shadow around the window, others from the window.
            const buffer = window.get_buffer_rect(), [w] = looked.size, from = Math.abs(w - rect.width) <= Math.abs(w - buffer.width) ? rect : buffer;
            const placed = looked.targets.map(([l, t, r, b, control, edit]) => ({box: [l + from.x, t + from.y, r + from.x, b + from.y], control, edit}));
            found.push(L.withoutWrappers(placed.filter(t => { const at = L.middle(t.box); return L.inside(box, ...at) && !windows.slice(0, i).some(above => L.inside(above.box, ...at)) && this.screens().some(s => L.inside(s, ...at)); })));
        }
        return found.length > 1 ? [...found.slice(1), found[0]] : found; // the shell's own last
    }
    async lookForLabels() {
        this.openApps();
        const labels = this.labels = new Map(); this.onlyMove = false; this.draw(); let most = 0;
        // Browsers and the like only describe their content some time after being asked.
        for (const wait of [0, 400, 1000]) {
            if (wait) await new Promise(done => this.after(wait, done));
            if (this.labels !== labels) return;
            let found; try { found = await this.targets(); } catch (e) { console.warn(`noosmouse: ${e.message}`); found = [this.shellTargets()]; }
            if (this.labels !== labels || this.typed) return; // closed meanwhile, or in use
            const count = found.flat().length;
            if (count > most * 1.5) { most = count; this.showLabels(labels, found); } // not for small changes: labels would jump
        }
        if (!labels.size) { this.labels = null; this.draw(); }
    }
    showLabels(labels, windows) {
        labels.clear(); for (const [text, target] of L.labelTargets(windows)) labels.set(text, target);
        this.places = L.placeLabels(labels, [0, 0, global.stage.width, global.stage.height]); this.draw();
    }

    // ---- drawing
    paint() {
        const cr = this.sheet.get_context(); cr.selectFontFace('monospace', 0, 1);
        const tag = (text, [l, t, r, b]) => {
            cr.setSourceRGB(...PINK); cr.rectangle(l + .5, t + .5, r - l - 1, b - t - 1); cr.fillPreserve(); cr.setSourceRGB(1, 1, 1); cr.setLineWidth(1); cr.stroke();
            cr.setFontSize(17); cr.moveTo(l + 4, t + 16); cr.showText(text);
        };
        if (this.grid) {
            const screen = this.screen(), size = Math.max(9, Math.min((screen[3] - screen[1]) / 52, (screen[2] - screen[0]) / 65)); cr.setLineWidth(1); cr.setFontSize(size);
            cr.setSourceRGBA(0, 0, 0, .6); cr.rectangle(screen[0], screen[1], screen[2] - screen[0], screen[3] - screen[1]); cr.fill();
            for (const [column, first] of [...L.LETTERS].entries()) {
                if (this.column !== null && this.column !== column) continue;
                for (const [row, second] of [...L.LETTERS].entries()) {
                    const [l, t, r, b] = L.cell(screen, column, row); cr.setSourceRGBA(1, 1, 1, .25); cr.rectangle(l + .5, t + .5, r - l, b - t); cr.stroke();
                    cr.setSourceRGB(1, 1, 1); cr.moveTo((l + r) / 2 - size * .6, (t + b) / 2 + size * .35); cr.showText(first + second);
                }
            }
        } else if (this.labels?.size) {
            const shown = [...this.places].filter(([text]) => text.startsWith(this.typed)); cr.setSourceRGB(...PINK); cr.setLineWidth(3);
            for (const [text, box] of shown) { const [x, y] = L.linkTo(box, this.labels.get(text).box); cr.moveTo((box[0] + box[2]) / 2, (box[1] + box[3]) / 2); cr.lineTo(x, y); cr.stroke(); } // first, to be below every label
            for (const [text, box] of shown) tag(text, box);
        } else {
            if (this.areas.length) for (const letter of L.NINTHS) {
                const [l, t, r, b] = L.ninth(this.areas.at(-1), letter); cr.setSourceRGB(...RED); cr.setLineWidth(1); cr.rectangle(l + .5, t + .5, r - l, b - t); cr.stroke();
                if (b - t >= 24) tag(letter, [l + 2, t + 2, l + 20, t + 23]);
            }
            for (const [x, y] of this.spots) { cr.arc(x, y, 4, 0, 2 * Math.PI); cr.setSourceRGB(...PINK); cr.fillPreserve(); cr.setSourceRGB(1, 1, 1); cr.setLineWidth(1); cr.stroke(); }
        }
        cr.$dispose();
    }
}
