const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const script = fs.readFileSync(require.resolve('../static/share_link.js'), 'utf8');
const publicUrl = 'https://hotdogfighting.com/regional/events/battle-at-the-hive-5';

function loadControl(clipboard, role) {
    const button = {hidden: true, addEventListener(type, fn) { this[type] = fn; }};
    const input = {hidden: true, focus() { this.focused = true; }, select() { this.selected = true; }};
    const permalink = {href: publicUrl};
    const status = {};
    const elements = {a: permalink, button, input, "[role='status']": status, "[data-share-role]": role};
    const events = [];
    const control = {querySelector: selector => elements[selector], dispatchEvent: event => events.push(event)};
    vm.runInNewContext(script, {CustomEvent, URL, crypto: {randomUUID: () => '01234567-89ab-4cde-8123-456789abcdef'},
        document: {querySelectorAll: () => [control]}, navigator: {clipboard}});
    return {button, input, status, permalink, events};
}

test('public coverage copies carry a share role and the same anonymous ID as the share event', async () => {
    let copied;
    const {button, events} = loadControl({writeText: async url => { copied = url; }}, {value: 'fighter'});
    await button.click();
    const tagged = new URL(copied);
    const [event] = events;
    assert.equal(tagged.origin + tagged.pathname, publicUrl);
    assert.equal(tagged.searchParams.get('utm_campaign'), 'regional_share');
    assert.equal(tagged.searchParams.get('utm_content'), 'fighter');
    assert.equal(tagged.searchParams.get('utm_id'), event.detail.shareId);
    assert.equal(event.detail.shareRole, 'fighter');
});

test('copy uses the server-rendered public permalink', async () => {
    let copied;
    const {button, input, status, events} = loadControl({writeText: async url => { copied = url; }});
    await button.click();
    assert.equal(copied, publicUrl);
    assert.equal(input.hidden, true);
    assert.equal(status.textContent, 'Link copied.');
    assert.deepEqual(events.map(e => [e.type, e.bubbles, e.detail.result]), [['hotdog:regional-share', true, 'copied']]);
});

test('without clipboard access the same public URL is visible and selected', async () => {
    for (const clipboard of [undefined, {writeText: async () => { throw Error('Permission denied'); }}]) {
        const {button, input, status, events} = loadControl(clipboard);
        await button.click();
        assert.equal(input.hidden, false);
        assert.equal(input.value, publicUrl);
        assert.equal(input.focused, true);
        assert.equal(input.selected, true);
        assert.match(status.textContent, /Copy command/);
        assert.deepEqual(events.map(e => e.detail.result), ['fallback']);
    }
});
