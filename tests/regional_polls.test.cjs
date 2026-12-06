const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const script = fs.readFileSync(require.resolve('../static/regional_polls.js'), 'utf8');

// Model the server-rendered ballot and the browser's scroll adjustment on content replacement.
function visit(view) {
    const requests = [];
    const document = {addEventListener(type, fn) { this[type] = fn; }};
    const lineup = {
        scrollTop: 380, scrollLeft: 5,
        scrollTo({top, left}) { this.scrollTop = top; this.scrollLeft = left; },
    };
    const window = {scrollX: 3, scrollY: 940, scrollTo({left, top}) { this.scrollX = left; this.scrollY = top; }};
    const feedback = {textContent: ''};
    const poll = {id: 'poll-match', closest: () => view === 'event' ? lineup : null,
        focus() { document.activeElement = poll; }};
    const form = {
        action: 'https://hotdogfighting.com/regional/events/card/picks/match',
        closest: selector => selector === '.bout-poll' ? poll : null,
        contains: target => choices.includes(target),
        attributes: new Map(),
        setAttribute(name, value) { this.attributes.set(name, value); },
        getAttribute(name) { return this.attributes.get(name) ?? null; },
        removeAttribute(name) { this.attributes.delete(name); },
    };
    const choices = ['red', 'blue'].map(value => ({name: 'choice', value, form,
        focus(options) { document.activeElement = this; this.preventScroll = options.preventScroll; }}));
    const newChoices = choices.map(choice => ({...choice}));
    const nextContent = {querySelectorAll: () => newChoices};
    let replacements = 0;
    const content = {
        replaceWith(next) {
            assert.equal(next, nextContent);
            replacements++;
            window.scrollX = window.scrollY = lineup.scrollTop = lineup.scrollLeft = 0;
            if (form.contains(document.activeElement)) document.activeElement = null;
        },
    };
    poll.querySelector = selector => ({'.pick-feedback': feedback, '.pick-ballot-content': content}[selector]);
    const parsed = {id: poll.id, querySelector: () => nextContent};
    class DOMParser {
        parseFromString(html) { return {querySelector: () => html === '<ballot>' ? parsed : null}; }
    }
    class FormData extends URLSearchParams {
        constructor() { super({csrf: 'page-token', view}); }
    }
    const fetch = (url, options) => new Promise((resolve, reject) => requests.push({
        url, options, respond(data, status = 200) { resolve({ok: status === 200, status, json: async () => data}); },
        reject,
    }));
    Object.assign(window, {fetch, FormData, DOMParser, AbortController, setTimeout, clearTimeout});
    vm.runInNewContext(script, {document, window, fetch, FormData, DOMParser, URLSearchParams, AbortController});
    function submit(index) {
        const submitter = choices[index];
        document.activeElement = submitter;
        const event = {target: form, submitter, preventDefault() { this.prevented = true; }};
        const done = document.submit(event);
        assert.equal(event.prevented, true);
        return done;
    }
    return {requests, document, window, lineup, feedback, choices, newChoices, submit, replacements: () => replacements};
}

for (const view of ['event', 'poll']) {
    test(view + ' ballot updates in place and preserves the reader’s current position and focus', async () => {
        const page = visit(view);
        const saved = page.submit(1);
        const [request] = page.requests;
        assert.equal(request.options.method.toUpperCase(), 'POST');
        assert.equal(request.options.headers.Accept, 'application/json');
        assert.equal(request.options.body.get('choice'), 'blue');
        assert.equal(request.options.body.get('view'), view);
        assert.equal(request.options.body.get('csrf'), 'page-token');
        // A delayed response should retain where the reader is now.
        page.window.scrollY = 1200;
        page.lineup.scrollTop = 570;
        request.respond({html: '<ballot>', message: 'Pick saved.'});
        await saved;
        assert.equal(page.replacements(), 1);
        assert.equal(page.window.scrollY, 1200);
        assert.equal(page.window.scrollX, 3);
        if (view === 'event') {
            assert.equal(page.lineup.scrollTop, 570);
            assert.equal(page.lineup.scrollLeft, 5);
        }
        assert.equal(page.document.activeElement, page.newChoices[1]);
        assert.equal(page.newChoices[1].preventScroll, true);
        assert.match(page.feedback.textContent, /saved/i);
    });
}

test('extra taps stay local while saving and a failed request leaves the pick available to retry', async () => {
    const page = visit('event');
    const first = page.submit(0);
    await page.submit(1);
    assert.equal(page.requests.length, 1);
    page.requests[0].reject(new Error('Connection lost'));
    await first;
    assert.equal(page.replacements(), 0);
    assert.match(page.feedback.textContent, /couldn|unable|connection|retry|again/i);
    const retry = page.submit(1);
    assert.equal(page.requests.length, 2);
    page.requests[1].respond({message: 'Please try later.'}, 503);
    await retry;
    assert.equal(page.replacements(), 0);
    assert.equal(page.feedback.textContent, 'Please try later.');
});

test('a vote completing in the background leaves focus on the reader’s next control', async () => {
    const page = visit('event');
    const saved = page.submit(0);
    const nextControl = {};
    page.document.activeElement = nextControl;
    page.requests[0].respond({html: '<ballot>'});
    await saved;
    assert.equal(page.replacements(), 1);
    assert.equal(page.document.activeElement, nextControl);
});
