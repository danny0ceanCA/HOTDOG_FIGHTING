const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const script = fs.readFileSync(require.resolve('../static/regional-map/state.js'), 'utf8');

function element(dataset = {}) {
    const parts = {};
    return {
        dataset, value: '', children: [], classList: {toggle() {}},
        append(...nodes) { this.children.push(...nodes); },
        replaceChildren(...nodes) { this.children = nodes; },
        addEventListener(key, fn) { this[key] = fn; },
        setAttribute(key, value) { this[key] = value; },
        querySelector(key) { return parts[key] ??= element(); },
        querySelectorAll(key) { return parts[key] || []; },
        insertAdjacentHTML() {}, focus() {}, getBBox() { return {}; },
        getBoundingClientRect() { return {top: 100, bottom: 100}; }
    };
}

function visit(active = 'articles') {
    const stories = [
        {title: 'Red corner', sport: 'mma', interview: true, video: true, link: '/card#matchup'},
        {title: 'Preview', sport: 'mma', interview: false},
        {title: 'Guest', sport: 'mma', interview: true, guest: 'Gómez', link: '/regional/interviews/guest'},
        ...Array.from({length: 5}, (_, i) => ({
            title: 'Interview ' + i, sport: 'mma', interview: true, eventPath: '/card'
        })),
        {title: 'Boxing', sport: 'boxing', interview: true}
    ];
    const articles = element({coverage: 'articles'}), interviews = element({coverage: 'interviews'});
    const storiesBlock = element();
    const next = element({step: '1'});
    const part = storiesBlock.querySelector.bind(storiesBlock);
    storiesBlock.querySelectorAll = key => ({
        '[data-coverage]': [articles, interviews], '[data-step]': [next]
    })[key];
    storiesBlock.querySelector = key => key === '[data-coverage][aria-pressed=true]'
        ? (active === 'interviews' ? interviews : articles) : part(key);
    const ids = {
        'regional-state': element({sport: 'mma'}),
        'regional-state-data': {textContent: JSON.stringify({stories, events: [], pastEvents: []})},
        events: element({regionalSection: 'upcoming'}), stories: storiesBlock
    };
    const document = element();
    document.createElement = () => element();
    document.getElementById = key => ids[key] ??= element();
    document.fonts = {};
    vm.runInNewContext(script, {document, window: element(), matchMedia: () => ({}), history: {}});
    return {
        articles, interviews, search: part('input'), next,
        links: () => part('.digest-list').children.map(row => row.children[0].children[1].children[0]),
        actions: () => part('.digest-list').children[0].children[0].children.at(-1).children
    };
}

test('state coverage includes written interviews in both tabs and video only in Interviews', () => {
    const {articles, interviews, links, actions} = visit('interviews');
    assert.equal(articles.querySelector('span').textContent, 7);
    assert.equal(interviews.querySelector('span').textContent, 7);
    assert.equal(links()[0].href, '/card#matchup');
    assert.equal(actions()[0].textContent, 'Watch interview');
    assert.ok(links().every(link => link.dataset.regionalAction === 'open_interview'));
    articles.click();
    assert.deepEqual(links().map(link => link.textContent), ['Preview', 'Guest', 'Interview 0', 'Interview 1']);
});

test('article pagination and interview guest search survive tab switches independently', () => {
    const {articles, interviews, search, next, links, actions} = visit();
    next.click();
    assert.equal(links()[0].textContent, 'Interview 2');
    interviews.click();
    search.value = 'Gomez';
    search.input();
    assert.deepEqual(links().map(link => link.href), ['/regional/interviews/guest']);
    assert.deepEqual(actions().map(link => link.textContent), ['Read interview']);
    articles.click();
    assert.equal(search.value, '');
    assert.equal(links()[0].textContent, 'Interview 2');
    interviews.click();
    assert.equal(search.value, 'Gomez');
    assert.equal(links().length, 1);
});
