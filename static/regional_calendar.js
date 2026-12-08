(() => {
    const links = [...document.querySelectorAll('[data-calendar-sport]')];
    if (!links.length) return;
    const breadcrumbSport = document.getElementById('calendar-breadcrumb-sport');
    const stateLinks = document.querySelectorAll('[data-calendar-state]');

    let currentSport;
    function show(selected, method) {
        for (const link of links) {
            const active = link === selected;
            document.getElementById(link.getAttribute('aria-controls')).hidden = !active;
            if (active) link.setAttribute('aria-current', 'page');
            else link.removeAttribute('aria-current');
        }
        const sport = selected.dataset.calendarSport;
        if (breadcrumbSport) breadcrumbSport.textContent = selected.textContent.trim();
        for (const link of stateLinks) link.pathname = selected.pathname;
        const changed = currentSport !== undefined && currentSport !== sport;
        currentSport = sport;
        if (changed) {
            selected.dispatchEvent(new CustomEvent('hotdog:regional-sport', {
                bubbles: true, detail: {sport, method}
            }));
        }
    }

    function restore() {
        // Older shared URLs could contain a boxing section anchor on the MMA route.
        const target = document.getElementById(location.hash.slice(1));
        const linkedSport = links.find(link =>
            target && document.getElementById(link.getAttribute('aria-controls')).contains(target));
        const pathSport = links.find(link => location.pathname.endsWith('/' + link.dataset.calendarSport));
        const selected = linkedSport || pathSport || links[0];
        const correctPath = linkedSport && location.pathname !== selected.pathname;
        if (correctPath) {
            history.replaceState(history.state, '', selected.pathname + location.search + location.hash);
        }
        show(selected, 'history');
        if (correctPath) target.scrollIntoView();
    }

    for (const link of links) {
        link.addEventListener('click', event => {
            if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            // The two calendars are already on this page. Keep the address shareable.
            history.replaceState(history.state, '', link.href);
            show(link, 'click');
            event.preventDefault();
        });
    }
    restore();
    window.addEventListener('pageshow', restore);
    window.addEventListener('popstate', restore);
    window.addEventListener('hashchange', restore);
})();
