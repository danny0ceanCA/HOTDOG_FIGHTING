const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const {webcrypto} = require('node:crypto');
const script = fs.readFileSync(require.resolve('../static/comment_draft.js'), 'utf8');

function tab() {
    const data = new Map();
    return {
        getItem: key => data.get(key) ?? null,
        setItem: (key, value) => data.set(key, value),
        removeItem: key => data.delete(key),
    };
}

const story = '/regional/events/sample/stories/report';
const card = '/regional/events/sample';
function load(storage, {path = story, id = 'first', ack, revision, error, name = '', body = '', query = ''} = {}) {
    const fields = {display_name: {value: name}, body: {value: body}, csrf: {value: 'signed-' + id}, draft_revision: {}};
    const listeners = {};
    const form = {elements: fields, dataset: {formId: id}, addEventListener: (type, fn) => { listeners[type] = fn; }};
    const board = {dataset: {draftPath: path, acknowledgedForm: ack, acknowledgedRevision: revision},
        querySelector: selector => selector === 'form' ? form : error};
    const history = {state: {hotdogBack: '/regional'}, replaceState(state, title, url) { this.replaced = {state, url}; }};
    vm.runInNewContext(script, {document: {getElementById: () => board}, sessionStorage: storage, crypto: webcrypto, URL,
        window: {history, location: {href: 'https://example.org' + path + query}, addEventListener: (type, fn) => { listeners[type] = fn; }}});
    return {fields, history, submit: listeners.submit, back: () => listeners.pageshow({persisted: true}),
        type(name, body) { fields.display_name.value = name; fields.body.value = body; listeners.input(); }};
}

test('paging and refresh restore a draft only on its original public thread in the same tab', () => {
    const storage = tab();
    load(storage).type('Ana', 'What a card!');
    assert.equal(load(storage, {path: card}).fields.body.value, '');
    assert.equal(load(storage, {path: card + '/interviews/person'}).fields.body.value, '');
    assert.equal(load(tab()).fields.body.value, '');
    const next = load(storage, {id: 'next'});
    assert.equal(next.fields.display_name.value, 'Ana');
    assert.equal(next.fields.body.value, 'What a card!');
    assert.equal(next.fields.csrf.value, 'signed-next');
    next.type('', '');
    assert.equal(load(storage).fields.body.value, '');
});

test('a lost acknowledgement and reload retain the original submission identity until receipt', () => {
    const storage = tab();
    const original = load(storage);
    original.type('Ana', 'One post');
    original.submit();
    const retry = load(storage, {id: 'after-reload'});
    assert.equal(retry.fields.csrf.value, 'signed-first');
    retry.type('Ana', 'One post');
    retry.type('Ana', 'One post!');
    retry.type('Ana', 'One post');
    assert.equal(retry.fields.csrf.value, 'signed-first');
    retry.submit();
    const revision = retry.fields.draft_revision.value;
    assert.equal(load(storage, {id: 'fresh', ack: 'unrelated'}).fields.body.value, 'One post');
    assert.equal(load(storage, {id: 'fresh', ack: 'first', revision}).fields.body.value, '');
    original.back();
    assert.equal(original.fields.body.value, '');
});

test('a delayed receipt cannot clear a newer edit and error forms keep their own text and retry token', () => {
    const storage = tab();
    const original = load(storage);
    original.type('Ana', 'Earlier comment');
    original.submit();
    const revision = original.fields.draft_revision.value;
    const reload = load(storage, {id: 'new'});
    reload.type('Ana', 'New draft');
    assert.equal(reload.fields.csrf.value, 'signed-first');
    const receipt = load(storage, {id: 'receipt', ack: 'first', revision});
    assert.equal(receipt.fields.body.value, 'New draft');
    assert.equal(receipt.fields.csrf.value, 'signed-receipt');
    const rejected = load(storage, {error: true, id: 'refreshed', name: 'Ann', body: 'Server-returned text'});
    assert.equal(rejected.fields.body.value, 'Server-returned text');
    assert.equal(rejected.fields.csrf.value, 'signed-refreshed');
    const afterNavigation = load(storage, {id: 'other'});
    assert.equal(afterNavigation.fields.csrf.value, 'signed-refreshed');
    assert.equal(afterNavigation.fields.body.value, 'Server-returned text');
});

test('a receipt for an older POST with the same form identity leaves the newer attempted text intact', () => {
    const storage = tab();
    const form = load(storage);
    form.type('Ana', 'Older');
    form.submit();
    const revision = form.fields.draft_revision.value;
    form.type('Ana', 'Newer');
    form.submit();
    const receipt = load(storage, {id: 'new', ack: 'first', revision,
        query: '?comments_page=2&comment_receipt=receipt_id#discussion'});
    assert.equal(receipt.fields.body.value, 'Newer');
    assert.equal(receipt.fields.csrf.value, 'signed-first');
    assert.equal(receipt.history.replaced.url.href, 'https://example.org' + story + '?comments_page=2#discussion');
    assert.equal(receipt.history.replaced.state, receipt.history.state);
});

test('edits made during a slow rejected POST survive alongside the returned retry token', () => {
    const storage = tab();
    const original = load(storage);
    original.type('Ana', 'Submitted');
    original.submit();
    original.type('Ana', 'Updated while waiting');
    const rejected = load(storage, {error: true, id: 'retry', name: 'Ana', body: 'Submitted'});
    assert.equal(rejected.fields.body.value, 'Updated while waiting');
    assert.equal(rejected.fields.csrf.value, 'signed-retry');
});
