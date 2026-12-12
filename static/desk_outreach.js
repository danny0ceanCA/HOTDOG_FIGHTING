document.querySelectorAll('[data-copy-field]').forEach(button => {
    button.addEventListener('click', async () => {
        const field = document.getElementById(button.dataset.copyField);
        const status = document.getElementById(button.dataset.copyStatus || 'outreach-copy-status');
        try {
            await navigator.clipboard.writeText(field.value);
            status.textContent = button.dataset.copyMessage || 'Email draft copied.';
        } catch {
            field.focus();
            field.select();
            status.textContent = 'Draft selected. Use your device’s Copy command.';
        }
    });
});

const fighterForm = document.querySelector('.fighter-outreach-form');
if (fighterForm && !fighterForm.querySelector('button[type="submit"]').disabled) {
    const savedState = new URLSearchParams(new FormData(fighterForm)).toString();
    const status = document.getElementById('fighter-save-status');
    const savedLabel = status.textContent;
    const showChanges = () => {
        const edited = new URLSearchParams(new FormData(fighterForm)).toString() !== savedState;
        status.textContent = edited ? 'Unsaved changes' : savedLabel;
    };
    fighterForm.addEventListener('input', showChanges);
    fighterForm.addEventListener('change', showChanges);
}
