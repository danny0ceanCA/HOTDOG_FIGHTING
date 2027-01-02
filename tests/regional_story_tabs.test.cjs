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
        contains() { return false; }, getScreenCTM() { return null; },
        scrollIntoView() {}, dispatchEvent() {},
        getBoundingClientRect() { return {top: 100, bottom: 100}; }
    };
}

function visit(active = 'articles', events = [], phone = false) {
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
        'regional-state': element({sport: 'mma', regionalState: 'ca'}),
        'regional-state-data': {textContent: JSON.stringify({
            name: 'California', mapFrom: '2099-01-01', stories, events, pastEvents: []
        })},
        events: element({regionalSection: 'upcoming'}), stories: storiesBlock
    };
    const views = ['map','city','poster'].map(viewOption => element({viewOption}));
    ids['fight-views'] = element();
    ids['fight-views'].querySelectorAll = () => views;
    const sports = ['mma', 'boxing'].map(filter => element({filter}));
    const document = element();
    document.createElement = () => element();
    document.querySelectorAll = key => key === '[data-filter]' ? sports : [];
    document.getElementById = key => ids[key] ??= element();
    document.fonts = {};
    vm.runInNewContext(script, {
        document, window: element(), history: {replaceState() {}}, URL, CustomEvent: class {},
        location: {href: 'http://localhost/regional/states/ca'}, scrollY: 0, innerHeight: 120,
        matchMedia: query => ({matches: phone && query.includes('max-width')})
    });
    return {
        ids, views, sports,
        articles, interviews, search: part('input'), next,
        list: part('.digest-list'), empty: part('.digest-empty'), pager: part('.pager'),
        events: ids.events,
        links: () => part('.digest-list').children.map(row => row.children[0].children[1].children[0]),
        actions: () => part('.digest-list').children[0].children[0].children.at(-1).children
    };
}

test('date tickets, schedules and posters distinguish repeat cards and exclude past events', () => {
    const card = {sport:'mma', title:'Fight Club OC', city:'Costa Mesa', venue:'Hangar', x:12, y:19, bouts:''};
    const records = ['2098-12-28','2099-01-01','2099-02-11'].map(day => ({
        ...card, day, end:day, link:'/events/'+day
    }));
    records.push({...card, day:'2099-02-12', end:'2099-02-13', sport:'boxing', link:'/boxing'});
    const {ids, views, sports} = visit('articles', records, true);
    const [map, city, poster] = views;
    const tickets = ids.phoneEvent.children;
    assert.equal(tickets.length, 2);
    assert.ok(tickets.every(ticket => !ticket.hidden));
    assert.equal(tickets[1].querySelector('time').dateTime, '2099-02-11');
    assert.equal(tickets[1].querySelector('.headline').href, '/events/2099-02-11');
    city.onclick();
    assert.deepEqual(ids.cityBill.children.at(-1).children.map(row => row.href),
        ['/events/2099-01-01','/events/2099-02-11']);
    poster.onclick();
    const lead = ids.statePoster.querySelector('.poster-lead');
    ids.posterChoices.children[1].onclick();
    assert.equal(lead.querySelector('a').href, '/events/2099-02-11');
    sports[1].onclick();
    assert.equal(lead.querySelector('a').href, '/boxing');
    assert.equal(ids.posterChoices.children.length, 1);
    map.onclick();
    assert.match(ids.phoneEvent.children[0].querySelector('time').textContent, /12.*13/);
});

test('unmapped events remain available in city and poster views without fake pins', () => {
    const {ids, views} = visit('articles', [{
        day:'2099-01-11', end:'2099-01-11', link:'/card', sport:'mma', bouts:'', title:'Venue pending'
    }]);
    assert.equal(ids.mapEmpty.hidden, false);
    views[1].onclick();
    assert.equal(ids.cityBill.children.at(-1).children[0].href, '/card');
    views[2].onclick();
    assert.equal(ids.statePoster.querySelector('.poster-lead').querySelector('a').href, '/card');
    assert.equal(ids.points.children.length, 0);
});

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

test('coverage paging, tabs and search reset list scrolling and keep the empty pager in place', () => {
    const {events, interviews, list, next, search, empty, pager} = visit();
    const emptyPager = (node) => {
        assert.ok(!node.hidden);
        assert.equal(node.querySelector('span').textContent, '0 results');
        assert.ok(node.querySelector('[data-step="-1"]').disabled);
        assert.ok(node.querySelector('[data-step="1"]').disabled);
    };
    emptyPager(events.querySelector('.pager'));
    list.scrollTop = 45;
    next.click();
    assert.equal(list.scrollTop, 0);
    list.scrollTop = 60;
    interviews.click();
    assert.equal(list.scrollTop, 0);
    list.scrollTop = 42;
    search.value = 'missing';
    search.input();
    assert.equal(list.scrollTop, 0);
    assert.ok(list.hidden && !empty.hidden);
    emptyPager(pager);
    search.value = 'Gomez';
    search.input();
    assert.ok(!list.hidden && empty.hidden);
    assert.equal(pager.querySelector('span').textContent, '1–1 of 1');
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
