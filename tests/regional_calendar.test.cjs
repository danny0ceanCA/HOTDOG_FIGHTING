const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const script = fs.readFileSync(require.resolve('../static/regional_calendar.js'), 'utf8');

function visit(path) {
    const location = new URL(path, 'https://hotdogfighting.com');
    const elements = {'calendar-breadcrumb-sport': {textContent: ''}};
    const events = [];
    const listeners = {};
    const stateLinks = ['', '?state=nv'].map(search => new URL('/regional/mma' + search, location));
    const links = ['mma', 'boxing'].map(sport => {
        const heading = {scrollIntoView() { this.scrolled = true; }};
        elements[sport + '-upcoming'] = heading;
        const id = 'amateur-' + sport;
        elements[id] = {contains: target => target === heading};
        return {
            dataset: {calendarSport: sport}, textContent: sport === 'mma' ? 'MMA' : 'Boxing', pathname: '/regional/' + sport,
            href: location.origin + '/regional/' + sport + location.search,
            getAttribute: () => id,
            setAttribute(name, value) { this[name] = value; },
            removeAttribute(name) { delete this[name]; },
            addEventListener(type, handler) { this[type] = handler; },
            dispatchEvent(event) { events.push(event); },
        };
    });
    vm.runInNewContext(script, {
        location, history: {replaceState: (_, title, url) => { location.href = new URL(url, location).href; }},
        document: {querySelectorAll: selector => selector === '[data-calendar-state]' ? stateLinks : links,
                   getElementById: id => elements[id]},
        CustomEvent,
        window: {addEventListener(type, handler) { listeners[type] = handler; }},
    });
    return {location, links, stateLinks, elements, events, listeners};
}

test('choosing Boxing updates the shared address and reopens the same calendar', () => {
    const original = visit('/regional/mma#mma-upcoming');
    original.links[1].click({button: 0, preventDefault() {}});
    assert.equal(original.location.pathname + original.location.hash, '/regional/boxing');
    assert.equal(original.elements['calendar-breadcrumb-sport'].textContent, 'Boxing');
    const reader = visit(original.location.href);
    assert.equal(reader.elements['amateur-boxing'].hidden, false);
    assert.equal(reader.links[1]['aria-current'], 'page');
});

test('previously shared mixed sport links reveal their actual target', () => {
    const reader = visit('/regional/mma#boxing-upcoming');
    assert.equal(reader.location.pathname, '/regional/boxing');
    assert.equal(reader.elements['amateur-boxing'].hidden, false);
    assert.equal(reader.elements['boxing-upcoming'].scrolled, true);
    assert.equal(reader.elements['calendar-breadcrumb-sport'].textContent, 'Boxing');
    assert.equal(reader.events.length, 0);
});

test('changing sport keeps Nevada selected and updates the state links', () => {
    const reader = visit('/regional/mma?state=nv');
    reader.links[1].click({button: 0, preventDefault() {}});
    assert.equal(reader.location.pathname + reader.location.search, '/regional/boxing?state=nv');
    assert.deepEqual(reader.stateLinks.map(link => link.pathname + link.search), [
        '/regional/boxing', '/regional/boxing?state=nv',
    ]);
});

test('sport changes report once and distinguish a choice from browser history', () => {
    const reader = visit('/regional/mma');
    const click = {button: 0, preventDefault() {}};
    reader.links[1].click(click);
    reader.links[1].click(click);
    reader.listeners.pageshow();
    reader.location.pathname = '/regional/mma';
    reader.listeners.popstate();
    assert.equal(reader.elements['calendar-breadcrumb-sport'].textContent, 'MMA');
    assert.deepEqual(reader.events.map(e => [e.type, e.bubbles, e.detail.sport, e.detail.method]), [
        ['hotdog:regional-sport', true, 'boxing', 'click'],
        ['hotdog:regional-sport', true, 'mma', 'history']
    ]);
});
