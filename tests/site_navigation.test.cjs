const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const script = fs.readFileSync(require.resolve('../static/site_navigation.js'), 'utf8');
const origin = 'http://localhost:8021';
const event = origin + '/regional/events/mma-ssp-mma-l1919#discussion';
const boxing = origin + '/#boxing-news';

// Model a browser without the Navigation API across two document loads.
function openPage(href, storage) {
    const location = new URL(href);
    location.replace = href => { location.href = href; };
    const home = {pathname: '/', setAttribute() {}, removeAttribute() {}};
    const back = {href: href === event ? origin + '/regional/mma' : origin + '/'};
    const nav = {querySelector: key => key === '[data-back]' ? back : home, querySelectorAll: () => []};
    const window = {history: {state: null, replaceState(value) { this.state = value; }}, addEventListener() {}};
    const document = {querySelector: () => nav, addEventListener(type, callback) { this[type] = callback; }};
    const sessionStorage = {
        getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value),
        removeItem: key => storage.delete(key),
    };
    vm.runInNewContext(script, {document, window, sessionStorage, location, URL});
    return {back, document, location};
}

test('Back from the Boxing feed returns to the originating event board and anchor', () => {
    const storage = new Map();
    const source = openPage(event, storage);
    const link = {href: boxing, hasAttribute: () => false};
    source.document.click({button: 0, target: {closest: () => link}});
    const destination = openPage(boxing, storage);
    assert.equal(destination.back.href, event);
    destination.back.onclick({button: 0, preventDefault() {}});
    assert.equal(destination.location.href, event);
    assert.equal(storage.size, 0);
});

test('A fresh shared event URL and untrusted return entries use the local parent', () => {
    for (const from of [null, 'https://outside.example/', origin + '/interview-desk']) {
        const storage = new Map();
        if (from) storage.set('hotdog-nav-intent', JSON.stringify({from, to: event, time: Date.now()}));
        assert.equal(openPage(event, storage).back.href, origin + '/regional/mma');
    }
});
