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
    const back = {href: href === event ? origin + '/regional/mma' : origin + '/'};
    const topics = ['mma', 'boxing'].map(topic => ({
        href: origin + '/#' + topic + '-news', pathname: '/', search: '', dataset: {topic},
        hasAttribute: () => false,
        setAttribute(name, value) { this[name] = value; },
        removeAttribute(name) { delete this[name]; }
    }));
    const nav = {getBoundingClientRect: () => ({top: 127}), querySelector: key => key === '[data-back]' ? back : home,
        querySelectorAll: () => topics, contains: node => topics.includes(node)};
    const history = {state: null, pushes: 0,
        replaceState(value) { this.state = value; },
        pushState(value, _, href) { this.state = value; this.pushes++; location.href = href; },
        back() { this.returned = true; }};
    const window = {history, scrollY: 0, scrollBy({top}) { this.scrollY += top; }, matchMedia: () => ({matches: mobile}),
        addEventListener(type, callback) { this[type] = callback; }};
    const document = {body: {dataset: {}}, querySelector: () => nav,
        addEventListener(type, callback) { this[type] = callback; }};
    const sessionStorage = {
        getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value),
        removeItem: key => storage.delete(key),
    };
    vm.runInNewContext(script, {document, window, sessionStorage, location, URL});
    return {back, document, location, topics, window, history, nav};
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

test('phone sport links switch feeds without a fragment jump and restore the panel on history traversal', () => {
    const initialUrl = origin + '/?utm_source=shared';
    const page = openPage(initialUrl, new Map(), true);
    const click = {button: 0, target: {closest: () => page.topics[1]},
        preventDefault() { this.defaultPrevented = true; }};
    page.document.click(click);
    assert.equal(click.defaultPrevented, true);
    assert.equal(page.document.body.dataset.homeSport, 'boxing');
    assert.equal(page.location.href, boxing);
    assert.equal(page.topics[1]['aria-current'], 'location');
    page.document.click({...click, defaultPrevented: false});
    assert.equal(page.history.pushes, 1);
    page.back.onclick({button: 0, preventDefault() {}});
    assert.equal(page.history.returned, true);
    page.location.href = initialUrl;
    page.history.state = null;
    page.window.popstate();
    assert.equal(page.document.body.dataset.homeSport, 'mma');
    assert.equal(page.topics[1]['aria-current'], undefined);
});

test('desktop, modified and cross-document sport links retain native navigation', () => {
    for (const [href, mobile, ctrlKey] of [[origin + '/', false, false], [origin + '/', true, true], [event, true, false]]) {
        const page = openPage(href, new Map(), mobile);
        page.document.click({button: 0, ctrlKey, target: {closest: () => page.topics[1]}});
        assert.equal(page.history.pushes, 0);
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
        assert.equal(arrival.back.href, boxing);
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
