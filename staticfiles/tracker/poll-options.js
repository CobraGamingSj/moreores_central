document.addEventListener("DOMContentLoaded", function () {
  const list = document.getElementById("poll-option-list");
  const template = document.getElementById("poll-option-template");
  const addButton = document.getElementById("add-poll-option");
  const countInput = document.querySelector("[name='option_count']");
  if (!list || !template || !addButton || !countInput) return;

  function renumberOptions() {
    const entries = Array.from(list.querySelectorAll("[data-poll-option]"));
    entries.forEach(function (entry, index) {
      const number = index + 1;
      const legendNumber = entry.querySelector("[data-option-number]");
      const removeButton = entry.querySelector("[data-remove-option]");
      if (legendNumber) legendNumber.textContent = String(number);
      if (removeButton) {
        removeButton.disabled = entries.length <= 2;
        removeButton.setAttribute("aria-label", "Remove choice " + number);
      }

      entry.querySelectorAll("[name]").forEach(function (field) {
        field.name = field.name
          .replace(/option-\d+-/g, "option-" + index + "-")
          .replace(/option-files-\d+/g, "option-files-" + index);
      });
      entry.querySelectorAll("[id]").forEach(function (field) {
        field.id = field.id
          .replace(/option-\d+-/g, "option-" + index + "-")
          .replace(/option-files-\d+/g, "option-files-" + index);
      });
      entry.querySelectorAll("label[for]").forEach(function (label) {
        label.htmlFor = label.htmlFor
          .replace(/option-\d+-/g, "option-" + index + "-")
          .replace(/option-files-\d+/g, "option-files-" + index);
      });
    });

    countInput.value = String(entries.length);
    addButton.disabled = entries.length >= 8;
  }

  addButton.addEventListener("click", function () {
    const index = list.querySelectorAll("[data-poll-option]").length;
    if (index >= 8) return;
    const entryHtml = template.innerHTML
      .replaceAll("__INDEX__", String(index))
      .replaceAll("__NUMBER__", String(index + 1));
    list.insertAdjacentHTML("beforeend", entryHtml);
    renumberOptions();
  });

  list.addEventListener("click", function (event) {
    const removeButton = event.target.closest("[data-remove-option]");
    if (!removeButton || list.querySelectorAll("[data-poll-option]").length <= 2) return;
    removeButton.closest("[data-poll-option]").remove();
    renumberOptions();
  });

  renumberOptions();
});
