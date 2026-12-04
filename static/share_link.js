document.querySelectorAll("[data-share-path]").forEach((control) => {
    const button = control.querySelector("button");
    const input = control.querySelector("input");
    const status = control.querySelector("[role='status']");
    const permalink = control.querySelector("a");
    const url = permalink.href;
    button.hidden = false;
    permalink.hidden = true;

    button.addEventListener("click", async () => {
        let result;
        try {
            await navigator.clipboard.writeText(url);
            input.hidden = true;
            status.textContent = "Link copied.";
            result = "copied";
        } catch {
            input.value = url;
            input.hidden = false;
            input.focus();
            input.select();
            status.textContent = "The link is selected. Use your device’s Copy command.";
            result = "fallback";
        }
        control.dispatchEvent(new CustomEvent("hotdog:regional-share", {
            bubbles: true, detail: {result}
        }));
    });
});
