document.addEventListener("DOMContentLoaded", () => {
  // Pause decorative animation when a scene leaves the viewport.
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        entry.target.classList.toggle("paused", !entry.isIntersecting);
      }
    }, { threshold: 0.05 });
    document.querySelectorAll(".motion-scene").forEach(scene => observer.observe(scene));
  }

  const core = document.querySelector("[data-core]");
  if (core) {
    const buttons = [...document.querySelectorAll("[data-layer-choice]")];
    for (const button of buttons) {
      button.addEventListener("click", () => {
        core.dataset.layer = button.dataset.layerChoice;
        for (const choice of buttons) {
          const selected = choice === button;
          choice.classList.toggle("selected", selected);
          choice.setAttribute("aria-pressed", String(selected));
        }
      });
    }
  }

  const fileInput = document.querySelector("#cv");
  if (fileInput) {
    const zone = document.querySelector("[data-dropzone]");
    const label = zone.querySelector("[data-file-label]");
    fileInput.addEventListener("change", () => {
      label.textContent = fileInput.files.length ? fileInput.files[0].name : "Choose or drop your CV";
    });
    fileInput.addEventListener("dragenter", () => zone.classList.add("dragging"));
    fileInput.addEventListener("dragleave", () => zone.classList.remove("dragging"));
    fileInput.addEventListener("drop", () => zone.classList.remove("dragging"));
  }

  for (const suggestion of document.querySelectorAll("[data-search-suggestion]")) {
    suggestion.addEventListener("click", () => {
      const input = document.querySelector("#web-query");
      if (input) {
        input.value = suggestion.dataset.searchSuggestion;
        input.focus();
      }
    });
  }

  for (const form of document.querySelectorAll("form[data-busy]")) {
    form.addEventListener("submit", event => {
      const button = event.submitter;
      if (!button) return;
      button.setAttribute("aria-busy", "true");
      const original = button.innerHTML;
      // Keep the clicked submitter's name and value in the form submission.
      requestAnimationFrame(() => { button.textContent = form.dataset.busy; });
      window.addEventListener("pageshow", () => {
        button.removeAttribute("aria-busy");
        button.innerHTML = original;
      }, { once: true });
    });
  }
  for (const form of document.querySelectorAll('form[method="post"]')) {
    form.addEventListener('submit', event => {
      if (form.dataset.submitting === 'yes') { event.preventDefault(); return; }
      form.dataset.submitting = 'yes';
      window.addEventListener('pageshow', () => { delete form.dataset.submitting; }, { once: true });
    });
  }
});

