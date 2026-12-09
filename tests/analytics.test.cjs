const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const source = fs.readFileSync(require('node:path').join(__dirname, '../static/analytics.js'), 'utf8');

function browser({query = '', stored = false, cookie = '', blocked = false, main = null, stateNames = {},
                  referrer = '', windowOverrides = {}} = {}) {
  const values = new Map(stored ? [['hotdog_analytics_opt_out', '1']] : []);
  const listeners = {}, scripts = [], timers = [], navigations = [];
  const status = {hidden: true, textContent: ''};
  let cookieText = cookie;
  const document = {
    head: {appendChild: script => scripts.push(script)},
    createElement: () => ({}),
    addEventListener(name, fn) {
      const previous = listeners[name];
      listeners[name] = previous ? event => {previous(event); fn(event);} : fn;
    },
    removeEventListener(name, fn) {if (listeners[name] === fn) delete listeners[name];},
    querySelector: selector => selector === 'meta[name="hf-regional-states"]'
      ? {content: JSON.stringify(stateNames)} : main,
    referrer,
    getElementById: () => status,
    get cookie() {return cookieText;},
    set cookie(value) {cookieText = value.includes('Max-Age=0') ? '' : value.split(';')[0];}
  };
  const window = {
    location: {href: 'https://hotdogfighting.com/' + query, assign: url => navigations.push(url)},
    history: {replaceState: (_, __, url) => {window.cleanedUrl = url;}},
    setTimeout: fn => timers.push(fn), ...windowOverrides
  };
  const localStorage = {
    getItem(key) {if (blocked) throw Error('blocked'); return values.get(key) || null;},
    setItem(key, value) {if (blocked) throw Error('blocked'); values.set(key, value);},
    removeItem(key) {if (blocked) throw Error('blocked'); values.delete(key);}
  };
  vm.runInNewContext(source, {window, document, localStorage, URL});
  listeners.DOMContentLoaded();
  return {window, document, values, listeners, scripts, timers, navigations, status};
}

test('exclusion link prevents even the initial GA load and persists across visits', () => {
  const b = browser({query: '?analytics=off&utm_source=test'});
  assert.equal(b.scripts.length, 0);
  assert.equal(b.window['ga-disable-G-4BSML4TG35'], true);
  assert.equal(b.values.get('hotdog_analytics_opt_out'), '1');
  assert.equal(b.window.cleanedUrl, '/?utm_source=test');
  assert.match(b.status.textContent, /excluded/);
  assert.equal(browser({stored: true}).scripts.length, 0);
  assert.equal(browser({cookie: 'hotdog_analytics_opt_out=1'}).scripts.length, 0);
});

test('cookie fallback works when local storage is blocked and opt-in reverses exclusion', () => {
  const b = browser({query: '?analytics=off', blocked: true});
  assert.equal(b.scripts.length, 0);
  assert.match(b.document.cookie, /hotdog_analytics_opt_out=1/);
  const enabled = browser({query: '?analytics=on', stored: true, cookie: 'hotdog_analytics_opt_out=1'});
  assert.equal(enabled.scripts.length, 1);
  assert.equal(enabled.values.size, 0);
  assert.equal(enabled.document.cookie, '');
});

function articleEvent(overrides = {}) {
  return {type: 'click', button: 0, target: {closest: () => ({
    href: 'https://publisher.example/news/fight', textContent: ' Fight headline ',
    dataset: {articleCategory: 'MMA'}, target: ''
  })}, preventDefault() {this.prevented = true;}, ...overrides};
}

test('article event includes title, section and destination and navigation always completes once', () => {
  const b = browser();
  const e = articleEvent();
  b.listeners.click(e);
  const call = Array.from(b.window.dataLayer.at(-1));
  assert.equal(call[0], 'event');
  assert.equal(call[1], 'article_click');
  assert.equal(call[2].article_title, 'Fight headline');
  assert.equal(call[2].article_category, 'MMA');
  assert.equal(call[2].link_url, 'https://publisher.example/news/fight');
  assert.equal(call[2].link_domain, 'publisher.example');
  assert.equal(e.prevented, true);
  call[2].event_callback(); b.timers[0]();
  assert.equal(b.navigations.length, 1);
  const blocked = browser(); blocked.listeners.click(articleEvent()); blocked.timers[0]();
  assert.equal(blocked.navigations.length, 1);
});

test('modified and middle clicks preserve browser behavior; unrelated clicks are ignored', () => {
  const b = browser();
  const e = articleEvent({ctrlKey: true}); b.listeners.click(e);
  assert.equal(e.prevented, undefined);
  const middle = articleEvent({type: 'auxclick', button: 1}); b.listeners.auxclick(middle);
  assert.equal(middle.prevented, undefined);
  assert.equal(b.timers.length, 0);
  const count = b.window.dataLayer.length;
  b.listeners.click(articleEvent({target: {closest: () => null}}));
  b.listeners.auxclick(articleEvent({type: 'auxclick', button: 2}));
  assert.equal(b.window.dataLayer.length, count);
});

function regional(dataset, elements = {}, options = {}) {
  const main = {dataset, querySelector: selector => elements[selector] ?? null};
  const b = browser({query: 'regional/events/example?private=secret#discussion', main, ...options});
  b.events = name => Array.from(b.window.dataLayer || [])
    .filter(call => call[0] === 'event' && call[1] === name).map(call => call[2]);
  return b;
}

test('Regional views normalize metadata and exclude opt-outs and unknown pages', () => {
  const id = '0123456789abcdef01234567';
  const data = {regionalPage: 'interview', sport: 'boxing', eventSlug: 'boxing-123', storySlug: id};
  const b = regional(data, {}, {
    query: 'amateur/events/boxing-123/interviews/athlete-name-' + id + '?confirmation=secret#discussion',
    referrer: 'https://hotdogfighting.com/interview-invite/private-token/9?owner=private'
  });
  const config = b.window.dataLayer.find(call => call[0] === 'config')[2];
  assert.equal(config.page_referrer, 'https://hotdogfighting.com/');
  assert.equal(config.page_location, 'https://hotdogfighting.com/regional/events/boxing-123/interviews/id/' + id);
  assert.deepEqual(b.events('regional_view').map(e => [e.regional_page, e.regional_sport, e.story_slug]), [
    ['interview', 'boxing', id]
  ]);
  assert.doesNotMatch(JSON.stringify(b.window.dataLayer), /private|athlete-name|confirmation|secret|#discussion/);
  assert.equal(regional(data, {}, {stored: true}).scripts.length, 0);
  assert.equal(regional({...data, storySlug: 'private-token'}).scripts.length, 0);
  assert.equal(browser({query: 'regional/missing-page'}).scripts.length, 0);
  const longSlug = 'mma-' + 'california-'.repeat(12) + '26';
  const longCard = regional({regionalPage: 'event', sport: 'mma', eventSlug: longSlug});
  const [view] = longCard.events('regional_view');
  assert.equal(view.event_slug.length, 100);
  assert.ok(view.page_location.endsWith('/' + longSlug));
});

test('restored calendar sport and each actual switch are measured once', () => {
  const b = regional({regionalPage: 'calendar', sport: 'mma'}, {
    '[data-calendar-sport][aria-current="page"]': {dataset: {calendarSport: 'boxing'}}
  });
  function select(sport, method) {b.listeners['hotdog:regional-sport']({detail: {sport, method}});}
  select('boxing', 'click');
  select('mma', 'click');
  select('mma', 'history');
  select('boxing', 'history');
  select('unrecognized', 'history');
  assert.deepEqual(b.events('regional_view').map(e => [e.regional_sport, e.view_method]),
    [['boxing', 'load'], ['mma', 'click'], ['boxing', 'history']]);
  assert.deepEqual(b.events('regional_sport_switch').map(e => e.previous_sport), ['boxing', 'mma']);
  assert.deepEqual(b.events('page_view'), []);
  assert.ok(b.window.dataLayer.filter(call => call[2]?.update).every(call => call[2].send_page_view === false));
});

test('Regional share and outreach arrivals keep campaign fields without sending arbitrary URL data', () => {
  const data = {regionalPage: 'event', sport: 'mma', eventSlug: 'example'};
  const id = '01234567-89ab-4cde-8123-456789abcdef';
  const share = regional(data, {}, {
    query: 'regional/events/example?utm_campaign=regional_share&utm_source=hotdog_share&utm_medium=shared_link&utm_content=promoter&utm_id=' + id + '&private=secret',
    referrer: 'https://l.instagram.com/private?target=secret'
  });
  const [, , config] = share.window.dataLayer.find(call => call[0] === 'config');
  const [arrival] = share.events('regional_share_visit');
  assert.equal(config.page_location, 'https://hotdogfighting.com/regional/events/example');
  assert.equal(config.campaign_source, 'l.instagram.com');
  assert.equal(config.campaign_content, 'promoter');
  assert.equal(config.campaign_id, id);
  assert.equal(arrival.share_id, id);
  assert.equal(arrival.share_referrer, 'l.instagram.com');
  assert.doesNotMatch(JSON.stringify(share.window.dataLayer), /secret|private/);

  const outreach = regional({regionalPage: 'calendar', sport: 'mma'}, {}, {
    query: 'regional/mma?utm_campaign=regional_outreach&utm_source=regional_outreach&utm_medium=dm&utm_content=fighter'
  });
  assert.equal(outreach.window.dataLayer.find(call => call[0] === 'config')[2].campaign_name, 'regional_outreach');
  assert.equal(outreach.events('regional_share_visit')[0].share_role, 'fighter');
  const unrecognized = regional(data, {}, {query: 'regional/events/example?utm_campaign=unrecognized'});
  assert.equal(unrecognized.events('regional_share_visit').length, 0);
});

test('the public state registry drives map click and state page attribution', () => {
  const stateNames = {ca: 'California', nj: 'New Jersey', co: 'Colorado'};
  for (const state of ['nj', 'co', 'ca']) {
    const calendar = regional({regionalPage: 'calendar', sport: 'mma', regionalState: state}, {}, {stateNames});
    const [view] = calendar.events('regional_view');
    assert.equal(view.regional_state, state);
    assert.equal(view.page_location, 'https://hotdogfighting.com/regional/mma' + (state === 'ca' ? '' : '?state=' + state));
  }
  const map = regional({regionalPage: 'map', sport: 'regional'}, {}, {stateNames});
  const link = {dataset: {regionalAction: 'open_state', pick: 'nj'},
    closest: selector => selector === 'a[data-regional-action]' ? link : null};
  map.listeners.click({type: 'click', button: 0, target: link});
  assert.equal(map.events('regional_open_state')[0].target_state, 'nj');
  assert.equal(map.events('regional_view')[0].regional_state, undefined);
});

test('link, share and comment actions emit only bounded metadata and preserve native navigation', () => {
  const form = {addEventListener(type, fn, options) {this[type] = fn; this[type + 'Options'] = options;}};
  const b = regional({regionalPage: 'event', sport: 'mma', eventSlug: 'hive-5'}, {
    '.discussion-form': form, '[data-comment-result]': {dataset: {commentResult: 'posted'}}
  });
  const card = {dataset: {eventSlug: 'hive-5', storySlug: 'first-time-fan', regionalSection: 'coverage'}};
  const link = {
    dataset: {regionalAction: 'open_article'}, href: 'https://publisher.example/?leak=secret', textContent: 'private text',
    closest: selector => ({
      'a[data-regional-action]': link, '[data-event-slug]': card, '[data-story-slug]': card,
      '[data-regional-section]': card, '[data-share-path]': link
    }[selector])
  };
  b.listeners.auxclick({type: 'auxclick', button: 2, target: link});
  b.listeners.auxclick({type: 'auxclick', button: 1, target: link});
  assert.deepEqual(b.events('regional_open_article').map(e => [e.target_story_slug, e.regional_section]),
    [['first-time-fan', 'coverage']]);
  link.dataset.regionalAction = 'unknown';
  b.listeners.click({type: 'click', button: 0, target: link});
  assert.equal(b.events('regional_unknown').length, 0);
  for (const result of ['copied', 'fallback', 'secret']) {
    b.listeners['hotdog:regional-share']({target: link, detail: {result}});
  }
  assert.deepEqual(b.events('regional_share').map(e => e.share_result), ['copied', 'fallback']);
  form.input({target: {value: 'private text'}});
  assert.equal(form.inputOptions.once, true);
  form.submit({target: {value: 'private text'}});
  assert.equal(b.events('regional_comment_start').length, 1);
  assert.equal(b.events('regional_comment_submit').length, 1);
  assert.equal(b.events('regional_comment_result')[0].comment_result, 'posted');
  assert.doesNotMatch(JSON.stringify(b.window.dataLayer), /private text|secret|publisher/);
  const unknownResult = regional({regionalPage: 'event', sport: 'mma', eventSlug: 'hive-5'},
    {'[data-comment-result]': {dataset: {commentResult: 'secret'}}});
  assert.equal(unknownResult.events('regional_comment_result').length, 0);
});

test('reading and lineup depth are scoped to content, and board visibility is recorded once', () => {
  const bounds = {top: 700, height: 1000, bottom: 1700};
  const prose = {getBoundingClientRect: () => bounds};
  const lineup = {scrollTop: 0, scrollHeight: 600, clientHeight: 300,
    addEventListener(type, callback) {this[type] = callback;}};
  const board = {};
  let observed;
  class Observer {
    constructor(fn) {observed = this; this.update = fn;}
    observe(target) {assert.equal(target, board);}
    disconnect() {this.disconnected = true;}
  }
  const b = regional({regionalPage: 'article', sport: 'mma', eventSlug: 'hive', storySlug: 'preview'}, {
    '.story-prose': prose, '.lineup-scroll': lineup, '#discussion': board
  }, {windowOverrides: {innerHeight: 600, requestAnimationFrame: fn => fn(), IntersectionObserver: Observer,
    addEventListener(type, fn) {this[type] = fn;}}});
  assert.equal(b.events('regional_read_depth').length, 0);
  Object.assign(bounds, {top: -1001, bottom: -1});
  b.window.scroll();
  assert.equal(b.events('regional_read_depth').length, 0);
  Object.assign(bounds, {top: 50, bottom: 1050});
  b.window.scroll();
  Object.assign(bounds, {top: -400, bottom: 600});
  b.window.scroll(); b.window.scroll();
  assert.deepEqual(b.events('regional_read_depth').map(e => e.percent_scrolled), [50, 90]);
  lineup.scrollTop = 290; lineup.scroll(); lineup.scroll();
  assert.deepEqual(b.events('regional_lineup_scroll').map(e => e.percent_scrolled), [50, 90]);
  b.document.hidden = true;
  const intersecting = [{isIntersecting: true, intersectionRect: {height: 35}}];
  observed.update(intersecting);
  assert.equal(b.events('regional_board_view').length, 0);
  b.document.hidden = false;
  b.listeners.visibilitychange();
  observed.update(intersecting);
  assert.equal(b.events('regional_board_view').length, 1);
  assert.equal(observed.disconnected, true);
});
