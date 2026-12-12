document.addEventListener("DOMContentLoaded", () => {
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

