(() => {
    const root = document.querySelector('.fight-browser');
    if (!root) return;
    const detail = root.querySelector('#matchup');
    const rail = root.querySelector('.fight-rail');
    const scroll = rail.querySelector('.fight-scroll');
    const rows = [...rail.querySelectorAll('.fight-row')];
    const panels = [...root.querySelectorAll('[data-fight]')];
    const ballots = [...root.querySelectorAll('[data-ballot]')];
    const related = root.querySelector('.fight-related');
    const others = root.querySelector('.fight-others');
    const more = root.querySelector('.fight-more');
    const headlines = [...root.querySelectorAll('[data-story-position]')]
        .sort((a,b) => Number(a.dataset.storyPosition) - Number(b.dataset.storyPosition));
    const narrow = matchMedia('(max-width: 800px)');
    const clips = root.querySelector('#event-clips');
    const filters = root.querySelector('.story-filters');
    const reads = root.querySelector('.fight-reads');
    const noInterviews = reads.querySelector('.no-interviews');
    const noCoverage = reads.querySelector('.no-coverage');
    const listArea = reads.querySelector('.coverage-items');
    const pager = reads.querySelector('.coverage-pager');
    const pageSize = 4;
    const positions = {articles: 1, interviews: 1};
    const find = key => panels.find(p => p.dataset.fight === key);
    const focus = el => el.focus({preventScroll:true});
    const jump = el => el.scrollIntoView({block:'start',behavior:'instant'});
    const heading = rail.querySelector('#bout-card-heading');
    const railParent = rail.parentElement;
    const toggle = document.createElement('button');
    if (scroll) {
        toggle.type = 'button';
        toggle.className = 'lineup-toggle';
        toggle.setAttribute('aria-controls',scroll.id);
        toggle.setAttribute('aria-labelledby','bout-card-heading bout-count');
        toggle.onclick = () => showCard(scroll.hidden);
    }
    const initialTitle = document.title.split(' · ').slice(-1)[0];
    let activeVideo = null;
    function stop() {
        if (!activeVideo) return;
        activeVideo.slot.replaceWith(activeVideo.button);
        activeVideo = null;
    }
    function play(button) {
        stop();
        const id = button.dataset.clip;
        const slot = document.createElement('div');
        slot.className = 'video-slot';
        const player = document.createElement('iframe');
        player.title = button.getAttribute('aria-label');
        player.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
        player.allowFullscreen = true;
        player.referrerPolicy = 'strict-origin-when-cross-origin';
        player.src = 'https://www.youtube-nocookie.com/embed/' + id + '?autoplay=1&playsinline=1&fs=1';
        const fallback = document.createElement('a');
        fallback.href = 'https://www.youtube.com/watch?v=' + id;
        fallback.target = '_blank';
        fallback.rel = 'noopener';
        fallback.textContent = 'YouTube ↗';
        const close = document.createElement('button');
        close.type = 'button';
        close.textContent = 'Close video ×';
        close.onclick = () => {stop(); focus(button);};
        slot.append(player, fallback, close);
        button.replaceWith(slot);
        activeVideo = {slot, button};
        slot.scrollIntoView({block:'nearest',behavior:'instant'});
        focus(player);
    }
    let selected = null;
    let filtering = false;
    let articlesExpanded = false;

    function paginate(target) {
        const tab = filtering ? 'interviews' : 'articles';
        // On a selected bout the video player sits above the list. Keep the
        // clip index accessible here too when videos are the only coverage.
        const includeClips = filtering || !find(selected) || !headlines.length;
        const entries = [...listArea.querySelectorAll('li')];
        const items = entries.filter(item => item.hasAttribute('data-story-position')
            ? !filtering || item.hasAttribute('data-interview') : includeClips);
        const pages = Math.ceil(items.length / pageSize);
        if (target) positions[tab] = Math.floor(items.indexOf(target) / pageSize) + 1;
        const page = positions[tab] = Math.max(1, Math.min(positions[tab], pages));
        const visible = new Set(items.slice((page - 1) * pageSize, page * pageSize));
        entries.forEach(item => {item.hidden = !visible.has(item);});
        related.hidden = !related.querySelector('li:not([hidden])');
        others.hidden = !others.querySelector('li:not([hidden])');
        if (clips) clips.hidden = !clips.querySelector('li:not([hidden])');
        listArea.scrollTop = 0;

        const total = entries.length;
        reads.classList.toggle('paged-coverage', total > 0);
        reads.style.setProperty('--coverage-rows', Math.min(total, pageSize));
        pager.hidden = total <= pageSize;
        pager.replaceChildren();
        if (pager.hidden) return;
        const label = document.createElement('span');
        label.setAttribute('role', 'status');
        label.textContent = items.length ? 'Page ' + page + ' of ' + pages : '0 interviews';
        pager.append(label);
        if (pages <= 1) return;
        function add(text, number, name) {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = text;
            button.setAttribute('aria-label', name);
            button.setAttribute('aria-controls', listArea.id);
            if (page === number) button.setAttribute('aria-current', 'page');
            button.disabled = number < 1 || number > pages;
            button.onclick = () => {
                positions[tab] = number;
                paginate();
                focus(pager.querySelector('[aria-current]'));
            };
            pager.append(button);
        }
        add('‹', page - 1, 'Previous page');
        const first = Math.max(1, Math.min(page - 1, pages - 2));
        for (let n = first; n <= Math.min(first + 2, pages); n++) add(n, n, 'Page ' + n);
        add('›', page + 1, 'Next page');
    }

    function expandStories(open) {
        articlesExpanded = open;
        const limit = find(selected) ? 3 : 6;
        const items = [...others.querySelectorAll('#event-stories li')];
        const extra = Math.max(0, items.length - limit);
        items.forEach((el,i) => {
            el.hidden = filtering ? !el.hasAttribute('data-interview') : !open && i >= limit;
        });
        more.hidden = filtering || !extra;
        more.setAttribute('aria-expanded', String(open));
        more.textContent = open ? 'Show fewer articles' :
            'Show ' + extra + ' more ' + (extra === 1 ? 'article' : 'articles');
    }

    function showStories(on, target) {
        filtering = on;
        filters?.querySelectorAll('button').forEach(button => {
            button.setAttribute('aria-pressed', String(button.matches('.interview-switch') === on));
        });
        // The interview index spans the whole event. Leave the bout and its player mounted.
        const key = on ? null : find(selected)?.dataset.fight;
        const first = related.querySelector('ul');
        const rest = others.querySelector('#event-stories');
        for (const story of headlines) {
            const match = key && story.dataset.fights.split(' ').includes(key);
            story.hidden = false;
            (match ? first : rest).append(story);
        }
        if (clips) clips.hidden = !!key;
        if (noInterviews) noInterviews.hidden = !on;
        if (noCoverage) noCoverage.hidden = on;
        related.hidden = !first.childElementCount;
        if (filters) {
            others.querySelector('.event-stories-title h3').textContent =
                related.hidden ? 'Articles' : 'More from this event';
        }
        others.hidden = (!rest.childElementCount && (!clips || clips.hidden)) || (on && !!noInterviews);
        if (pager) paginate(target);
        else expandStories(articlesExpanded);
    }
    filters?.querySelectorAll('button').forEach(button => {
        button.onclick = () => {
            const on = button.matches('.interview-switch');
            if (on !== filtering) showStories(on);
        };
    });
    if (more) more.onclick = () => expandStories(more.getAttribute('aria-expanded') !== 'true');

    function showCard(open) {
        if (!scroll) return;
        scroll.hidden = narrow.matches && !open;
        toggle.setAttribute('aria-expanded',String(!scroll.hidden));
        const active = rail.querySelector('[aria-current=true]');
        if (active && scroll.clientHeight) {
            const y = active.getBoundingClientRect().top - scroll.getBoundingClientRect().top;
            if (y < 0 || y + active.offsetHeight > scroll.clientHeight) scroll.scrollTop += y - 8;
        }
    }

    function layout() {
        // Keep the mobile disclosure and its fights together in keyboard order.
        if (scroll && narrow.matches) {
            root.prepend(rail);
            heading.parentElement.append(toggle);
        } else if (toggle.isConnected) {
            toggle.remove();
            if (railParent === root) root.append(rail);
            else railParent.prepend(rail);
        }
        restore();
    }

    function select(key) {
        stop();
        selected = key;
        const next = find(key);
        if (detail) {
            detail.hidden = key === null;
            detail.querySelector('.fight-missing').hidden = key === null || !!next;
        }
        panels.forEach(p => {p.hidden = p !== next;});
        ballots.forEach(el => {el.hidden = el.dataset.ballot !== key;});
        articlesExpanded = false;
        positions.articles = 1;
        showStories(false);
        rows.forEach(row => {
            if (row.dataset.selectFight === key) {
                row.setAttribute('aria-current','true');
                row.setAttribute('aria-description','Select again to return to all event articles');
            } else {
                row.removeAttribute('aria-current');
                row.removeAttribute('aria-description');
            }
        });
        showCard(false);
        document.title = next ? next.querySelector('h2').textContent.trim() + ' · ' + initialTitle : initialTitle;
    }

    function restore() {
        const anchor = document.getElementById(location.hash.slice(1));
        const target = anchor?.closest('[data-fight]');
        const row = anchor?.closest('li')?.querySelector('.fight-row');
        const poll = anchor?.closest('[data-ballot]');
        const key = target?.dataset.fight || poll?.dataset.ballot || row?.dataset.selectFight ||
            new URLSearchParams(location.search).get('matchup');
        if (selected !== key) select(key);
        const list = anchor && rail.contains(anchor);
        showCard(!!list);
        if (anchor?.matches('li[data-story-position]') && (filtering || anchor.hidden)) {
            showStories(false, anchor);
            if (more) expandStories(true);
        }
        if (anchor && (target || poll || list || anchor === detail || anchor.matches('li[data-story-position],#coverage-heading'))) jump(anchor);
    }

    document.addEventListener('click',event => {
        if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
            event.shiftKey || event.altKey) return;
        const link = event.target.closest('a');
        if (link?.matches('.fight-row[aria-current=true]') && rail.contains(link)) {
            event.preventDefault();
            const home = new URL(location.href);
            home.searchParams.delete('matchup');
            home.hash = 'coverage-heading';
            if (home.href !== location.href) history.pushState(null,'',home.href);
            select(null);
            const title = reads.querySelector('#coverage-heading');
            focus(title);
            if (narrow.matches || reads.getBoundingClientRect().top < 0) jump(title);
            return;
        }
        if (link?.matches('[data-select-fight]') && root.contains(link)) {
            event.preventDefault();
            if (link.href !== location.href) history.pushState(null,'',link.href);
            select(link.dataset.selectFight);
            focus(detail);
            if (narrow.matches || detail.getBoundingClientRect().top < 45 ||
                detail.getBoundingClientRect().top > 450) jump(detail);
            return;
        }
        const button = event.target.closest('button[data-clip]');
        if (button && !button.disabled && root.contains(button)) {play(button);return;}
        const href = link?.getAttribute('href');
        if (href === '#bout-card-heading') {
            stop();
            showCard(true);
            focus(heading);
        } else if (href === '#discussion') {
            stop();
            showCard(false);
        }
    });
    narrow.addEventListener('change',layout);
    window.addEventListener('popstate',restore);
    window.addEventListener('hashchange',restore);
    if (filters) filters.hidden = false;
    showStories(false);
    layout();
})();
