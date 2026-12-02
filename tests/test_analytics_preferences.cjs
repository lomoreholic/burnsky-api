const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {test} = require('node:test');
const source = fs.readFileSync(require('node:path').join(__dirname, '../static/analytics_preferences.js'), 'utf8');
const key = 'burnsky.analytics-consent.v1';

function harness({choice, measurementId = 'G-4KLPHLD5EQ', unavailable = false, expired = false} = {}) {
    const store = new Map();
    if (choice) store.set(key, JSON.stringify({version: 1, choice, expiresAt: Date.now() + (expired ? -1000 : 60000)}));
    const elements = new Map();
    for (const id of ['analyticsPreferences', 'openAnalyticsPreferences', 'analyticsPreferenceStatus',
                      'closeAnalyticsPreferences', 'acceptAnalytics', 'rejectAnalytics']) {
        elements.set(id, {hidden: true, textContent: '', listeners: {},
            addEventListener(name, fn) {this.listeners[name] = fn;}, focus() {this.focused = true;}});
    }
    const scripts = [];
    const events = {};
    const cookies = [];
    let reloads = 0;
    const document = {
        querySelector: () => ({dataset: {measurementId}}),
        getElementById: (id) => elements.get(id),
        createElement: () => ({}), head: {appendChild: (node) => scripts.push(node)},
        get cookie() {return '_ga=old; _ga_TEST=old; favorite=keep';},
        set cookie(value) {cookies.push(value);},
    };
    const window = {addEventListener: (name, fn) => {events[name] = fn;}};
    const localStorage = {
        getItem: (name) => {if (unavailable) throw new Error('blocked'); return store.get(name) || null;},
        setItem: (name, value) => {if (unavailable) throw new Error('blocked'); store.set(name, value);},
    };
    vm.runInNewContext(source, {document, window, localStorage, location: {hostname: 'burnsky-api.onrender.com', reload: () => reloads++}});
    return {store, elements, scripts, events, window, cookies,
        click: (id) => elements.get(id).listeners.click(), get reloads() {return reloads;}};
}

test('first visit makes no Analytics request until accepting', () => {
    const env = harness();
    assert.equal(env.scripts.length, 0);
    assert.equal(env.elements.get('analyticsPreferences').hidden, false);
    env.click('acceptAnalytics');
    assert.equal(env.scripts.length, 1);
    assert.match(env.scripts[0].src, /^https:\/\/www.googletagmanager.com\/gtag\/js\?id=G-4KLPHLD5EQ$/);
    assert.equal(JSON.parse(env.store.get(key)).choice, 'accepted');
    env.click('acceptAnalytics');
    assert.equal(env.scripts.length, 1);
});

test('rejection persists and leaves core navigation available', () => {
    const env = harness();
    env.click('rejectAnalytics');
    assert.equal(env.scripts.length, 0);
    assert.equal(env.elements.get('analyticsPreferences').hidden, true);
    assert.equal(JSON.parse(env.store.get(key)).choice, 'rejected');
    env.click('openAnalyticsPreferences');
    assert.equal(env.elements.get('analyticsPreferences').hidden, false);
    assert.equal(env.elements.get('rejectAnalytics').focused, true);
});

test('saved acceptance loads only on previously enabled pages', () => {
    assert.equal(harness({choice: 'accepted'}).scripts.length, 1);
    assert.equal(harness({choice: 'accepted', measurementId: ''}).scripts.length, 0);
    assert.equal(harness({choice: 'rejected'}).scripts.length, 0);
});

test('expired or unavailable preference storage defaults to no tracking', () => {
    assert.equal(harness({choice: 'accepted', expired: true}).scripts.length, 0);
    const env = harness({unavailable: true});
    assert.equal(env.scripts.length, 0);
    env.click('acceptAnalytics');
    assert.equal(env.scripts.length, 1);
});

test('withdrawal disables Analytics, clears GA cookies, and reloads', () => {
    const env = harness({choice: 'accepted'});
    env.click('rejectAnalytics');
    assert.equal(env.window['ga-disable-G-4KLPHLD5EQ'], true);
    assert.equal(env.reloads, 1);
    assert.ok(env.cookies.some(cookie => cookie.startsWith('_ga=; Max-Age=0')));
    assert.ok(!env.cookies.some(cookie => cookie.startsWith('favorite=')));
});

test('another tab withdrawing or clearing storage stops tracking', () => {
    const env = harness({choice: 'accepted'});
    env.store.clear();
    env.events.storage({key: null});
    assert.equal(env.window['ga-disable-G-4KLPHLD5EQ'], true);
    assert.equal(env.reloads, 1);
});

test('restoring a page checks consent again', () => {
    const env = harness({choice: 'accepted'});
    env.store.clear();
    env.events.pageshow();
    assert.equal(env.window['ga-disable-G-4KLPHLD5EQ'], true);
    assert.equal(env.reloads, 1);
});
