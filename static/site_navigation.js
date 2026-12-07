(() => {
    const nav = document.querySelector('.site-nav');
    if (!nav) return;
    const back = nav.querySelector('[data-back]');
    const homeLink = nav.querySelector('[data-home]');
    const home = homeLink.pathname;
    const fallback = back.href;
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

    document.addEventListener('click', event => {
        const link = event.target.closest?.('a[href]');
        if (!link || link === back || event.defaultPrevented || !ordinaryClick(event) ||
            (link.target && link.target !== '_self') || link.hasAttribute('download')) return;
        const from = publicUrl(location.href);
        const to = publicUrl(link.href);
        if (!from || !to) return;
        // On phones these two links select panels already in this document.
        // Preserve the viewport while keeping a shareable URL and a Back entry.
        if (location.pathname === home && link.dataset?.topic && nav.contains(link) &&
            link.pathname === home &&
            window.matchMedia('(max-width: 640px)').matches) {
            if (from !== to) {
                window.history.pushState({hotdogBack: from, hotdogTopicEntry: true}, '', to);
            }
            event.preventDefault();
            update();
            return;
        }
        if (from === to) return;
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

    function update() {
        const onHome = location.pathname === home;
        const topic = location.hash === '#boxing-news' ? 'boxing' : 'mma';
        const selectedTopic = onHome && ['#mma-news', '#boxing-news'].includes(location.hash);
        if (onHome) document.body.dataset.homeSport = topic;
        if (onHome && !selectedTopic) homeLink.setAttribute('aria-current', 'page');
        else homeLink.removeAttribute('aria-current');
        for (const link of nav.querySelectorAll('[data-topic]')) {
            if (selectedTopic && topic === link.dataset.topic) link.setAttribute('aria-current', 'location');
            else link.removeAttribute('aria-current');
        }

        const history = window.navigation;
        const previous = history?.currentEntry && history.entries()[history.currentEntry.index - 1];
        const previousUrl = publicUrl(previous?.url);
        const source = rememberedSource() || previousUrl;
        const canReturn = source && source !== location.href;
        back.href = canReturn ? source : fallback;
        back.hidden = onHome && !canReturn && !location.hash;
        back.onclick = canReturn ? (event) => {
            if (!ordinaryClick(event)) return;
            event.preventDefault();
            if (previousUrl === source || window.history.state?.hotdogTopicEntry) window.history.back();
            else location.replace(source);
        } : null;
    }
    update();
    window.addEventListener('pageshow', update);
    window.addEventListener('popstate', update);
    window.addEventListener('hashchange', update);
})();
