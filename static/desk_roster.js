(() => {
    'use strict';
    const roster = document.querySelector('[data-desk-roster]');
    if (!roster) return;

    const form = roster.querySelector('#bulk-invites');
    const search = roster.querySelector('#roster-search');
    const filter = roster.querySelector('#roster-filter');
    const count = roster.querySelector('#roster-count');
    const selectAll = roster.querySelector('#select-all');
    const clear = roster.querySelector('[data-clear-selection]');
    const submit = form.querySelector('[type="submit"]');
    const selection = form.querySelector('#selection-count');
    const empty = roster.querySelector('[data-no-matches]');
    const capacity = Number(form.dataset.available);
    const stateFilters = {
        'needs-invite': ['available', 'expired', 'revoked'], invites: ['invited'], 'in-progress': ['progress'],
        drafts: ['draft'], published: ['published'], expired: ['expired']
    };
    const rows = Array.from(roster.querySelectorAll('[data-fighter-row]'), element => ({
        element,
        name: (element.dataset.name + ' ' + element.dataset.opponent).toLocaleLowerCase(),
        status: element.dataset.status,
        hasBrief: element.dataset.hasBrief === 'yes',
        coachStages: (element.dataset.coachStages || '').split(' ').filter(Boolean),
        choice: element.querySelector('[name="fighters"]')
    }));

    function matchesState(row) {
        if (filter.value === 'briefs') return row.hasBrief;
        if (filter.value === 'missing-briefs') return !row.hasBrief;
        if (filter.value === 'coaches') return row.coachStages.length > 0;
        const matching = stateFilters[filter.value];
        if (!matching || matching.includes(row.status)) return true;
        return filter.value !== 'needs-invite' && row.coachStages.some(stage => matching.includes(stage));
    }

    function updateSelection() {
        const selected = rows.filter(row => row.choice?.checked);
        const remaining = capacity - selected.length;
        const hiddenCount = selected.filter(row => row.element.hidden).length;
        const available = rows.filter(row => row.choice && !row.choice.checked && !row.element.hidden);
        selection.textContent = selected.length + ' selected' +
            (hiddenCount ? ' (' + hiddenCount + ' outside this filter)' : '') +
            ' · ' + remaining + (remaining === 1 ? ' spot left' : ' spots left');
        submit.disabled = !selected.length || remaining < 0;
        selectAll.disabled = remaining <= 0 || !available.length;
        clear.hidden = !selected.length;
        for (const {element, choice} of rows) {
            if (!choice) continue;
            choice.disabled = !choice.checked && remaining <= 0;
            element.classList.toggle('dr-selected', choice.checked);
        }
    }

    function applyFilters() {
        const query = search.value.trim().toLocaleLowerCase();
        roster.dataset.view = filter.value;
        let visible = 0;
        for (const row of rows) {
            row.element.hidden = !row.name.includes(query) || !matchesState(row);
            if (!row.element.hidden) visible++;
        }
        count.textContent = (visible === rows.length ? visible : visible + ' of ' + rows.length) +
            (rows.length === 1 ? ' fighter' : ' fighters');
        empty.hidden = visible !== 0;
        if (!visible) {
            const reasons = {
                drafts: 'No drafts are ready for review on this card.',
                invites: 'This card has no active invites.',
                published: 'No roster fighters or coaches have published interviews on this card.',
                coaches: 'No coach interviews have been created for these matchups.',
                'missing-briefs': 'Every fighter on this roster has a brief.',
                'in-progress': 'No interviews are in progress on this card.'
            };
            empty.querySelector('p').textContent = (!query && reasons[filter.value]) || 'No fighters match these filters.';
        }
        updateSelection();
    }

    function useHash() {
        const hash = window.location.hash.slice(1);
        const target = rows.find(row => row.element.id === hash);
        const coach = hash.startsWith('coach-') && document.getElementById(hash);
        if (coach) {
            filter.value = 'all';
            search.value = '';
            applyFilters();
            coach.scrollIntoView({block: 'nearest'});
            return;
        }
        const selectedFilter = Array.from(filter.options).find(option => option.value === hash);
        if (hash !== 'fighters' && !target && !selectedFilter) return;
        filter.value = selectedFilter?.value || 'all';
        search.value = '';
        applyFilters();
        if (target) {
            target.element.querySelector('.dr-profile').open = true;
            target.element.scrollIntoView({block: 'start'});
        }
    }

    function setFilterHash() {
        const url = new URL(window.location.href);
        url.hash = filter.value === 'all' ? 'fighters' : filter.value;
        window.history.replaceState(window.history.state, '', url);
    }

    filter.addEventListener('change', () => { setFilterHash(); applyFilters(); });
    search.addEventListener('input', applyFilters);
    selectAll.addEventListener('click', () => {
        const available = capacity - rows.filter(row => row.choice?.checked).length;
        const visible = rows.filter(row => !row.element.hidden && row.choice && !row.choice.checked);
        for (const row of visible.slice(0, Math.max(0, available))) row.choice.checked = true;
        updateSelection();
    });
    clear.addEventListener('click', () => {
        for (const {choice} of rows) if (choice) choice.checked = false;
        updateSelection();
    });
    for (const {choice} of rows) choice?.addEventListener('change', updateSelection);
    roster.querySelector('[data-reset-filter]').addEventListener('click', () => {
        filter.value = 'all';
        search.value = '';
        setFilterHash();
        applyFilters();
        search.focus();
    });
    const copyStatus = roster.querySelector('#copy-status');
    for (const button of roster.querySelectorAll('[data-copy]')) {
        button.hidden = false;
        button.addEventListener('click', async () => {
            const message = document.getElementById(button.dataset.copy);
            try {
                await navigator.clipboard.writeText(message.value);
                copyStatus.textContent = button.dataset.recipient ? 'Invite copied for ' + button.dataset.recipient + '.' : 'Invite message copied.';
                button.textContent = 'Copied';
            } catch {
                for (let details = message.closest('details'); details; details = details.parentElement.closest('details')) {
                    details.open = true;
                }
                message.focus();
                message.select();
                copyStatus.textContent = 'Message selected. Use your device’s Copy command.';
            }
        });
    }
    roster.querySelector('[data-roster-filters]').hidden = false;
    selectAll.hidden = false;
    applyFilters();
    useHash();
    document.addEventListener('click', event => {
        const link = event.target.closest('a[href^="#"]');
        if (link && link.hash === window.location.hash && event.button === 0 &&
                !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) useHash();
    });
    window.addEventListener('hashchange', useHash);
    window.addEventListener('pageshow', applyFilters);
})();
