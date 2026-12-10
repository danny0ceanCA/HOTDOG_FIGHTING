document.querySelectorAll("[data-share-path]").forEach((control) => {
    const button = control.querySelector("button");
    const input = control.querySelector("input");
    const status = control.querySelector("[role='status']");
    const permalink = control.querySelector("a");
    button.hidden = false;
    permalink.hidden = true;

    button.addEventListener("click", async () => {
        let url = permalink.href;
        let shareId;
        if (control.hasAttribute("data-track-share")) {
            const link = new URL(url);
            if (link.origin === "https://hotdogfighting.com") {
                shareId = globalThis.crypto?.randomUUID?.();
                link.searchParams.set("utm_source", "hotdog_share");
                link.searchParams.set("utm_medium", "shared_link");
                link.searchParams.set("utm_campaign", "regional_share");
                if (shareId) link.searchParams.set("utm_id", shareId);
                url = link.href;
            }
        }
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
            bubbles: true, detail: {result, shareId}
        }));
    });
});
