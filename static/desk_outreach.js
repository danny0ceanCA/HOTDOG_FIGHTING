document.querySelectorAll('[data-copy-field]').forEach(button => {
    button.addEventListener('click', async () => {
        const field = document.getElementById(button.dataset.copyField);
        const status = document.getElementById('outreach-copy-status');
        try {
            await navigator.clipboard.writeText(field.value);
            status.textContent = 'Email draft copied.';
        } catch {
            field.focus();
            field.select();
            status.textContent = 'Draft selected. Use your device’s Copy command.';
        }
    });
});
