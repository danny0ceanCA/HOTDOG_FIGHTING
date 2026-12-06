(() => {
    if (!window.fetch || !window.FormData || !window.DOMParser || !window.AbortController) return;

    document.addEventListener('submit', async event => {
        const form = event.target;
        const ballot = form.closest('.bout-poll');
        const choice = event.submitter;
        if (!ballot || choice?.name !== 'choice' || event.defaultPrevented) return;
        event.preventDefault();
        if (form.getAttribute('aria-busy') === 'true') return;

        const payload = new URLSearchParams(new FormData(form));
        payload.set('choice', choice.value);
        const feedback = ballot.querySelector('.pick-feedback');
        const controller = new AbortController();
        const timeout = window.setTimeout(() => controller.abort(), 20000);
        form.setAttribute('aria-busy', 'true');
        feedback.textContent = 'Saving your pick…';
        try {
            const response = await fetch(form.action, {
                method: 'POST', body: payload, headers: {Accept: 'application/json'},
                credentials: 'same-origin', signal: controller.signal,
            });
            const result = await response.json();
            if (response.status >= 500 || typeof result.html !== 'string') {
                feedback.textContent = result.message || 'We couldn’t confirm your pick. Try again when you’re ready.';
                return;
            }
            const doc = new DOMParser().parseFromString(result.html, 'text/html');
            const updated = doc.querySelector('.bout-poll');
            const content = updated?.querySelector('.pick-ballot-content');
            if (!content || updated.id !== ballot.id) throw new Error('Unexpected ballot');

            // Capture where the reader is now, in case they scrolled while the request was running.
            const pageX = window.scrollX;
            const pageY = window.scrollY;
            const lineup = ballot.closest('.lineup-scroll');
            const lineupX = lineup?.scrollLeft;
            const lineupY = lineup?.scrollTop;
            const focused = document.activeElement;
            const restoreFocus = form.contains(focused);
            const focusedChoice = focused?.value || choice.value;

            ballot.querySelector('.pick-ballot-content').replaceWith(content);
            feedback.textContent = result.message || (response.ok ? 'Your pick is saved.' : 'Please check your pick.');
            if (restoreFocus) {
                const next = [...content.querySelectorAll('button[name="choice"]')]
                    .find(button => button.value === focusedChoice);
                (next || ballot).focus({preventScroll: true});
            }
            if (lineup) lineup.scrollTo({left: lineupX, top: lineupY, behavior: 'instant'});
            window.scrollTo({left: pageX, top: pageY, behavior: 'instant'});
        } catch {
            feedback.textContent = 'We couldn’t confirm your pick. Try again when you’re ready.';
        } finally {
            window.clearTimeout(timeout);
            form.removeAttribute('aria-busy');
        }
    });
})();
