(() => {
    const nav = document.querySelector('.site-nav');
    if (!nav) return;
    const back = nav.querySelector('[data-back]');
    const homeLink = nav.querySelector('[data-home]');
    const home = homeLink.pathname;
    const fallback = back?.href;
    const pendingKey = 'hotdog-nav-intent';

    // Keep private desk/invite URLs and form submissions out of return links.
    function publicUrl(value) {
        if (!value) return null;
        try {
            const url = new URL(value);
            if (url.origin === location.origin && !url.username && !url.password &&
                (url.pathname === home || /^\/(regional|amateur|events)(\/|$)/.test(url.pathname)) &&
                !url.pathname.endsWith('/comments')) return url.href;
        } catch { /* An invalid entry uses the parent link. */ }
        return null;
    }

    function ordinaryClick(event) {
        return event.button === 0 && !event.ctrlKey && !event.metaKey && !event.altKey && !event.shiftKey;
    }

    // Coverage, lineup and discussion are sections of one event or story.
    // The site's Back link should leave that page, even after several section jumps.
    function isCurrentSection(href) {
        return href && /^\/(regional|amateur)\/events\//.test(location.pathname) &&
            href.split('#')[0] === location.href.split('#')[0];
    }

    document.addEventListener('click', event => {
        const link = event.target.closest?.('a[href]');
        if (!link || link === back || event.defaultPrevented || !ordinaryClick(event) ||
            (link.target && link.target !== '_self') || link.hasAttribute('download')) return;
        const from = publicUrl(location.href);
        const to = publicUrl(link.href);
        if (!from || !to) return;
        if (from === to || isCurrentSection(to)) return;
        const carryNavPosition = location.pathname === home && link.hasAttribute('data-regional-home') &&
            window.matchMedia('(max-width: 640px)').matches && window.scrollY > 0;
        try {
            const intent = {from, to, time: Date.now()};
            if (carryNavPosition) intent.navTop = Math.max(0, nav.getBoundingClientRect().top);
            sessionStorage.setItem(pendingKey, JSON.stringify(intent));
        } catch { /* Browser storage is optional. */ }
    });

    function rememberedSource() {
        let source = publicUrl(window.history.state?.hotdogBack);
        try {
            const item = sessionStorage.getItem(pendingKey);
            if (item) {
                sessionStorage.removeItem(pendingKey);
                const intent = JSON.parse(item);
                if (intent.to === location.href && Date.now() - intent.time < 60_000 && publicUrl(intent.from)) {
                    source = intent.from;
                    window.history.replaceState({...window.history.state, hotdogBack: source}, '');
                    // Apply once on arrival. Back, Forward and shared URLs retain native scrolling.
                    if (Number.isFinite(intent.navTop) && window.matchMedia('(max-width: 640px)').matches) {
                        window.scrollBy({top: nav.getBoundingClientRect().top - intent.navTop, behavior: 'instant'});
                    }
                }
            }
        } catch { /* The browser may disable storage or history state. */ }
        return source;
    }

    let parentPage;
    function update() {
        const onHome = location.pathname === home;
        if (onHome) homeLink.setAttribute('aria-current', 'page');
        else homeLink.removeAttribute('aria-current');

        const remembered = rememberedSource();
        if (!back) return;
        const history = window.navigation;
        const entries = history?.currentEntry ? history.entries() : [];
        const index = history?.currentEntry?.index ?? 0;
        let distance = 1;
        let previousUrl = publicUrl(entries[index - distance]?.url);
        while (isCurrentSection(previousUrl)) {
            distance++;
            previousUrl = publicUrl(entries[index - distance]?.url);
        }
        if (remembered && !isCurrentSection(remembered)) parentPage = remembered;
        const source = parentPage || previousUrl;
        const canReturn = source && source !== location.href;
        back.href = canReturn ? source : fallback;
        back.onclick = canReturn ? (event) => {
            if (!ordinaryClick(event)) return;
            event.preventDefault();
            if (previousUrl === source) window.history.go(-distance);
            else location.replace(source);
        } : null;
    }
    update();
    window.addEventListener('pageshow', update);
    window.addEventListener('popstate', update);
    window.addEventListener('hashchange', update);
})();
