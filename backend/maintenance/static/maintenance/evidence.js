for (const preview of document.querySelectorAll("[data-evidence-preview]")) {
    const fallback = preview.parentElement.querySelector("[data-evidence-unavailable]");
    const showFallback = () => {
        preview.hidden = true;
        fallback.hidden = false;
    };

    preview.addEventListener("error", showFallback, { once: true });
    if (preview.complete && preview.naturalWidth === 0) {
        showFallback();
    }
}
