(() => {
    const sidebar = document.querySelector('.ld-sidebar');
    if (!sidebar) return;
    const menu = sidebar.querySelector('.ld-menu');
    const nav = sidebar.querySelector('#desk-nav');
    menu.hidden = false;
    sidebar.dataset.enhanced = '';
    function showMenu(open) {
        menu.setAttribute('aria-expanded', String(open));
        sidebar.classList.toggle('ld-menu-open', open);
    }
    menu.addEventListener('click', () => showMenu(menu.getAttribute('aria-expanded') !== 'true'));
    nav.addEventListener('click', event => {
        if (event.target.closest('a')) showMenu(false);
    });
    sidebar.addEventListener('keydown', event => {
        if (event.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
            showMenu(false);
            menu.focus();
        }
    });
    if (!document.getElementById('overview')) return;
    const links = Array.from(nav.querySelectorAll('[data-desk-section]'));
    function highlight() {
        const hash = window.location.hash.slice(1) || 'overview';
        const selected = links.some(link => link.dataset.deskSection === hash) ? hash :
            hash === 'missing-briefs' ? 'briefs' : 'fighters';
        for (const link of links) {
            if (link.dataset.deskSection === selected) link.setAttribute('aria-current', 'location');
            else link.removeAttribute('aria-current');
        }
    }
    window.addEventListener('hashchange', highlight);
    document.getElementById('roster-filter')?.addEventListener('change', highlight);
    document.querySelector('[data-reset-filter]')?.addEventListener('click', highlight);
    highlight();
})();
