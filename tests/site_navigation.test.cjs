const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const script = fs.readFileSync(require.resolve('../static/site_navigation.js'), 'utf8');
const origin = 'http://localhost:8021';
const event = origin + '/regional/events/mma-ssp-mma-l1919#discussion';
const boxing = origin + '/#boxing-news';

// Model a browser without the Navigation API across two document loads.
function openPage(href, storage, mobile = false) {
    const location = new URL(href);
    location.replace = href => { location.href = href; };
    const home = {pathname: '/', setAttribute() {}, removeAttribute() {}};
    const back = ['/', '/regional'].includes(location.pathname) ? null
        : {href: href === event ? origin + '/regional/mma' : origin + '/'};
    const nav = {getBoundingClientRect: () => ({top: 127}), querySelector: key => key === '[data-back]' ? back : home};
    const history = {state: null, replaceState(value) { this.state = value; }};
    const window = {history, scrollY: 0, scrollBy({top}) { this.scrollY += top; }, matchMedia: () => ({matches: mobile}),
        addEventListener(type, callback) { this[type] = callback; }};
    const document = {body: {dataset: {}}, querySelector: () => nav,
        addEventListener(type, callback) { this[type] = callback; }};
    const sessionStorage = {
        getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value),
        removeItem: key => storage.delete(key),
    };
    vm.runInNewContext(script, {document, window, sessionStorage, location, URL});
    return {back, document, location, window, nav};
}

test('arriving at the homepage from an event consumes the navigation intent without a Back control', () => {
    const storage = new Map();
    const source = openPage(event, storage);
    const link = {href: boxing, hasAttribute: () => false};
    source.document.click({button: 0, target: {closest: () => link}});
    const destination = openPage(boxing, storage);
    assert.equal(destination.back, null);
    assert.equal(destination.location.href, boxing);
    assert.equal(storage.size, 0);
});

test('links to the Boxing section retain native fragment navigation on phones and desktop', () => {
    for (const [href, mobile, ctrlKey] of [[origin + '/', false, false], [origin + '/', true, false], [origin + '/', true, true], [event, true, false]]) {
        const page = openPage(href, new Map(), mobile);
        const link = {href: boxing, hasAttribute: () => false};
        const click = {button: 0, ctrlKey, target: {closest: () => link},
            preventDefault() { this.defaultPrevented = true; }};
        page.document.click(click);
        assert.equal(click.defaultPrevented, undefined);
        assert.equal(page.location.href, href);
    }
});

test('Regional preserves the phone menu position and its clean URL on first arrival only', () => {
    for (const [mobile, scroll, top, expectedScroll] of [
        [true, 560, 0, 127], [true, 60, 67, 60], [true, 0, 127, 0], [false, 560, 0, 0]
    ]) {
        const storage = new Map();
        const page = openPage(boxing, storage, mobile);
        const href = origin + '/regional';
        const link = {href, hasAttribute: name => name === 'data-regional-home'};
        page.nav.getBoundingClientRect = () => ({top});
        page.window.scrollY = scroll;
        page.document.click({button: 0, target: {closest: () => link}});
        const arrival = openPage(href, storage, mobile);
        assert.equal(arrival.back, null);
        assert.equal(arrival.window.scrollY, expectedScroll);
        arrival.window.pageshow();
        assert.equal(arrival.window.scrollY, expectedScroll);
        assert.equal(openPage(href, storage, mobile).window.scrollY, 0);
    }
});

test('A fresh shared event URL and untrusted return entries use the local parent', () => {
    for (const from of [null, 'https://outside.example/', origin + '/interview-desk']) {
        const storage = new Map();
        if (from) storage.set('hotdog-nav-intent', JSON.stringify({from, to: event, time: Date.now()}));
        assert.equal(openPage(event, storage).back.href, origin + '/regional/mma');
    }
});

test('section jumps keep the state map as the event Back destination', () => {
    const map = origin + '/regional?sport=mma#ca';
    const first = event.split('#')[0] + '#first-story';
    const storage = new Map();
    storage.set('hotdog-nav-intent', JSON.stringify({from: map, to: first, time: Date.now()}));
    const page = openPage(first, storage);
    const entries = [map, first].map(url => ({url}));
    page.window.navigation = {entries: () => entries, currentEntry: {index: 1}};
    for (const hash of ['#bout-card-heading', '#discussion']) {
        const href = first.split('#')[0] + hash;
        page.document.click({button: 0, target: {closest: () => ({href, hasAttribute: () => false})}});
        assert.equal(storage.size, 0);
        page.location.href = href;
        page.window.history.state = null;
        entries.push({url: href});
        page.window.navigation.currentEntry.index++;
        page.window.hashchange();
        assert.equal(page.back.href, map);
    }
    let distance;
    page.window.history.go = delta => {distance = delta;};
    page.back.onclick({button: 0, preventDefault() {}});
    assert.equal(distance, -3);
});

test('a section jump never sends Back past a private or cross-origin visit', () => {
    for (const source of [origin + '/interview-desk', 'https://elsewhere.example/']) {
        const page = openPage(event, new Map());
        const urls = [boxing, source, event.split('#')[0], event];
        page.window.navigation = {entries: () => urls.map(url => ({url})), currentEntry: {index: 3}};
        page.window.hashchange();
        assert.equal(page.back.href, origin + '/regional/mma');
    }
});
