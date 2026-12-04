(() => {
    const board = document.getElementById('discussion');
    if (!board?.dataset.draftPath) return;
    const key = 'hotdog.comment-draft:' + board.dataset.draftPath;
    const form = board.querySelector('form');
    const fields = form?.elements;
    const freshToken = fields?.csrf.value;
    let pending;

    function save() {
        try {
            const name = fields.display_name.value;
            const body = fields.body.value;
            if (!name && !body) {
                sessionStorage.removeItem(key);
                return;
            }
            sessionStorage.setItem(key, JSON.stringify({name, body, pending}));
        } catch { /* The native comment form works without tab storage. */ }
    }

    function restore(fromHistory = false) {
        let draft;
        try {
            draft = JSON.parse(sessionStorage.getItem(key));
            const sent = draft?.pending;
            if (sent?.revision && sent.id === board.dataset.acknowledgedForm &&
                    sent.revision === board.dataset.acknowledgedRevision) {
                if (sent.name === draft.name && sent.body === draft.body) {
                    sessionStorage.removeItem(key);
                    draft = null;
                } else {
                    delete draft.pending;
                    sessionStorage.setItem(key, JSON.stringify(draft));
                }
            }
        } catch { return; }
        if (!form) return;
        if (!fromHistory && board.querySelector('#discussion-error')) {
            // Validation and ambiguous writes return the submitted text and the server's retry token.
            const sent = draft?.pending;
            if (sent?.name?.trim() === fields.display_name.value && sent.body?.trim() === fields.body.value) {
                fields.display_name.value = draft.name;
                fields.body.value = draft.body;
            }
            pending = {id: form.dataset.formId, token: freshToken};
            save();
            return;
        }
        pending = null;
        fields.csrf.value = freshToken;
        if (draft && typeof draft.name === 'string' && typeof draft.body === 'string') {
            fields.display_name.value = draft.name;
            fields.body.value = draft.body;
            if (draft.pending?.token && draft.pending.id) {
                pending = draft.pending;
                fields.csrf.value = pending.token;
            }
        } else if (fromHistory) {
            // A cached history entry can contain a comment already acknowledged elsewhere in this tab.
            fields.display_name.value = '';
            fields.body.value = '';
        }
    }

    restore();
    try {
        const url = new URL(window.location.href);
        if (url.searchParams.has('comment_receipt')) {
            url.searchParams.delete('comment_receipt');
            window.history.replaceState(window.history.state, '', url);
        }
    } catch { /* Comment links also work without history access. */ }
    window.addEventListener('pageshow', event => { if (event.persisted) restore(true); });
    form?.addEventListener('input', save);
    form?.addEventListener('submit', () => {
        // Retain an unresolved token, including after edits/undo. Each attempt gets its
        // own receipt revision so a delayed response cannot clear a different payload.
        const bytes = crypto.getRandomValues(new Uint8Array(16));
        const revision = Array.from(bytes, n => n.toString(16).padStart(2, '0')).join('');
        fields.draft_revision.value = revision;
        pending = {id: pending?.id || form.dataset.formId, token: fields.csrf.value, revision,
            name: fields.display_name.value, body: fields.body.value};
        save();
    });
})();
