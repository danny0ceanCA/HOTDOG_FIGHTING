(() => {
    const form = document.querySelector('[data-demo-open-url]');
    if (!form) return;
    let reported = false;

    async function reportOpen() {
        if (reported || document.visibilityState !== 'visible' || document.prerendering) return;
        reported = true;
        try {
            const response = await fetch(form.dataset.demoOpenUrl, {
                method: 'POST',
                body: new URLSearchParams({csrf: form.elements.csrf.value}),
                keepalive: true,
            });
            if (response.status >= 500) reported = false;
        } catch {
            reported = false;
        }
    }

    document.addEventListener('visibilitychange', reportOpen);
    document.addEventListener('prerenderingchange', reportOpen);
    void reportOpen();
})();
