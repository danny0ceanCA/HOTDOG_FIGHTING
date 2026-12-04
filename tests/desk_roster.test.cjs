const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const script = fs.readFileSync(require.resolve('../static/desk_roster.js'), 'utf8');

function element(children = {}) {
    return {
        dataset: {}, hidden: false, checked: false, value: '', classList: {toggle() {}},
        querySelector(selector) { return children[selector]; },
        addEventListener(type, fn) { this[type] = fn; },
        scrollIntoView() { this.scrolled = true; }, focus() { this.focused = true; }
    };
}

function load(hash = '') {
    const search = element(), filter = element(), counter = element(), emptyText = element();
    const submit = element(), selection = element(), selectAll = element(), clear = element();
    const form = element({'[type="submit"]': submit, '#selection-count': selection});
    form.dataset.available = '2';
    filter.options = ['all', 'drafts', 'briefs', 'needs-invite'].map(value => ({value}));
    filter.value = 'all';
    const rows = ['available', 'expired', 'draft', 'available'].map((status, i) => {
        const choice = status === 'draft' ? null : element();
        const row = element({'[name="fighters"]': choice, '.dr-profile': element()});
        row.id = 'fighter-' + i;
        row.dataset = {name: ['Mia', 'Kai', 'Ari', 'Jon'][i], opponent: i === 3 ? 'Kim' : 'Lee',
            status, hasBrief: i % 2 ? 'no' : 'yes'};
        return row;
    });
    const roster = element({
        '#bulk-invites': form, '#roster-search': search, '#roster-filter': filter, '#roster-count': counter,
        '#select-all': selectAll, '[data-clear-selection]': clear, '[data-no-matches]': element({p: emptyText}),
        '[data-reset-filter]': element(), '#copy-status': element(), '[data-roster-filters]': element()
    });
    roster.querySelectorAll = selector => selector === '[data-fighter-row]' ? rows : [];
    const window = element();
    window.location = new URL('http://localhost/interview-desk?event=card' + hash);
    window.history = {replaceState(_, __, url) { window.location = url; }};
    vm.runInNewContext(script, {window, document: {querySelector: () => roster, addEventListener() {}}, URL});
    return {rows, search, filter, selectAll, submit, counter, selection, clear, window};
}

test('select all respects visibility, expired invites, and capacity across searches', () => {
    const {rows, search, selectAll, submit, selection, clear} = load();
    const choices = rows.map(row => row.querySelector('[name="fighters"]'));
    assert.equal(submit.disabled, true);
    search.value = 'Kai';
    search.input();
    selectAll.click();
    assert.equal(choices[1].checked, true);
    search.value = 'Kim';
    search.input();
    assert.match(selection.textContent, /1 outside this filter/);
    selectAll.click();
    assert.deepEqual(choices.map(choice => choice?.checked), [false, true, undefined, true]);
    assert.equal(choices[0].disabled, true);
    assert.equal(selectAll.disabled, true);
    assert.equal(submit.disabled, false);
    clear.click();
    assert.equal(choices[0].disabled, false);
    assert.equal(submit.disabled, true);
});

test('direct links apply roster views and reveal a fighter previously hidden by a filter', () => {
    const {rows, search, filter, counter, window} = load('#briefs');
    assert.equal(filter.value, 'briefs');
    assert.match(counter.textContent, /2 of 4/);
    window.location.hash = '#drafts';
    window.hashchange();
    assert.equal(rows[1].hidden, true);
    assert.equal(rows[2].hidden, false);
    search.value = 'Another fighter';
    search.input();
    window.location.hash = '#fighter-1';
    window.hashchange();
    assert.equal(rows[1].hidden, false);
    assert.equal(rows[1].scrolled, true);
    assert.equal(rows[1].querySelector('.dr-profile').open, true);
    assert.equal(search.value, '');
});
