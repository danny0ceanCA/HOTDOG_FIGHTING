(() => {
    const button = document.getElementById('copy-dot-request');
    if (!button) return;
    const request = document.getElementById('dot-request');
    const status = document.getElementById('dot-copy-status');
    button.hidden = false;
    button.addEventListener('click', async () => {
        try {
            await navigator.clipboard.writeText(request.value);
            status.textContent = 'Roster and research instructions copied.';
        } catch {
            request.focus();
            request.select();
            status.textContent = 'The request is selected. Use your device’s Copy command.';
        }
    });
})();
