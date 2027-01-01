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

    function expandStories(open) {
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

    function filterInterviews(on) {
        filtering = on;
        filters?.querySelectorAll('button').forEach(button => {
            button.setAttribute('aria-pressed', String(button.matches('.interview-switch') === on));
        });
        expandStories(false);
    }
    filters?.querySelectorAll('button').forEach(button => {
        button.onclick = () => {
            const on = button.matches('.interview-switch');
            if (on !== filtering) filterInterviews(on);
        };
    });
    more.onclick = () => expandStories(more.getAttribute('aria-expanded') !== 'true');

    function showStories(key) {
        const first = related.querySelector('ul');
        const rest = others.querySelector('#event-stories');
        for (const story of headlines) {
            story.hidden = false;
            const match = key && story.dataset.fights.split(' ').includes(key);
            (match ? first : rest).append(story);
        }
        if (clips) clips.hidden = !!key;
        if (filters) filters.hidden = !!key;
        related.hidden = !first.childElementCount;
        others.hidden = !rest.childElementCount && (!clips || clips.hidden);
        filterInterviews(false);
    }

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
        showStories(next?.dataset.fight);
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
        if (anchor?.matches('li[data-story-position][hidden]')) {
            filterInterviews(false);
            expandStories(true);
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
    expandStories(false);
    layout();
})();
