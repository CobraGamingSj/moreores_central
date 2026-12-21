document.addEventListener("DOMContentLoaded", function () {
  const previewUrl = document.body.dataset.markdownPreviewUrl;

  function setSelectedButton(button, selected) {
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", selected ? "true" : "false");
  }

  function initializeEditor(textarea) {
    if (textarea.dataset.markdownPreviewReady === "true") return;
    textarea.dataset.markdownPreviewReady = "true";

    const tabs = document.createElement("div");
    tabs.className = "editor-tabs";
    tabs.setAttribute("role", "group");

    const write = document.createElement("button");
    const show = document.createElement("button");
    write.type = show.type = "button";
    write.textContent = "Write";
    show.textContent = "Preview";
    setSelectedButton(write, true);
    setSelectedButton(show, false);
    tabs.append(write, show);

    const preview = document.createElement("div");
    preview.className = "markdown-preview markdown-body";
    preview.hidden = true;
    preview.setAttribute("role", "region");
    preview.setAttribute("aria-label", "Markdown preview");
    preview.setAttribute("aria-live", "polite");

    textarea.parentNode.insertBefore(tabs, textarea);
    textarea.insertAdjacentElement("afterend", preview);

    write.addEventListener("click", function () {
      textarea.hidden = false;
      preview.hidden = true;
      setSelectedButton(write, true);
      setSelectedButton(show, false);
      textarea.focus();
    });

    show.addEventListener("click", async function () {
      textarea.hidden = true;
      preview.hidden = false;
      preview.textContent = "Rendering preview…";
      setSelectedButton(write, false);
      setSelectedButton(show, true);

      const form = textarea.closest("form");
      const csrfToken = form?.querySelector('[name="csrfmiddlewaretoken"]')?.value;
      if (!previewUrl || !csrfToken) {
        preview.textContent = "Preview is unavailable for this form.";
        return;
      }

      try {
        const response = await fetch(previewUrl, {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
            "X-CSRFToken": csrfToken
          },
          body: new URLSearchParams({ markdown: textarea.value })
        });
        if (!response.ok) throw new Error("Preview request failed");
        const result = await response.json();
        preview.innerHTML = result.html;
      } catch (error) {
        preview.textContent = "Preview could not be loaded. Switch to Write and try again.";
      }
    });
  }

  function initializeEditorsWithin(node) {
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    if (node.matches("textarea[data-markdown-preview]")) initializeEditor(node);
    node.querySelectorAll("textarea[data-markdown-preview]").forEach(initializeEditor);
  }

  initializeEditorsWithin(document.body);
  const observer = new MutationObserver(function (records) {
    records.forEach(function (record) {
      record.addedNodes.forEach(initializeEditorsWithin);
    });
  });
  observer.observe(document.body, { childList: true, subtree: true });

  document.querySelectorAll(".release-marquee, .feature-banner-grid").forEach(function (scroller) {
    scroller.addEventListener("wheel", function (event) {
      if (scroller.scrollWidth <= scroller.clientWidth) return;
      const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY;
      if (!delta) return;
      event.preventDefault();
      scroller.scrollLeft += delta;
    }, { passive: false });
  });
});
