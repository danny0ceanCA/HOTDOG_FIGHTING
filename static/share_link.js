document.querySelectorAll("[data-share-path]").forEach((control) => {
    const button = control.querySelector("button");
    const input = control.querySelector("input");
    const status = control.querySelector("[role='status']");
    const url = new URL(control.dataset.sharePath, window.location.origin).href;
    button.hidden = false;

    button.addEventListener("click", async () => {
        try {
            await navigator.clipboard.writeText(url);
            input.hidden = true;
            status.textContent = "Link copied.";
        } catch {
            input.value = url;
            input.hidden = false;
            input.focus();
            input.select();
            status.textContent = "Select and copy this link to share it.";
        }
    });
});
