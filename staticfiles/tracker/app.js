document.addEventListener("DOMContentLoaded", function () {
  const description = document.getElementById("id_description");
  if (!description) return;
  const preview = document.createElement("div");
  preview.className = "markdown-preview";
  preview.hidden = true;
  const tabs = document.createElement("div");
  tabs.className = "editor-tabs";
  const write = document.createElement("button");
  const show = document.createElement("button");
  write.type = show.type = "button";
  write.textContent = "Write";
  show.textContent = "Preview";
  write.className = "selected";
  tabs.append(write, show);
  description.parentNode.insertBefore(tabs, description);
  description.insertAdjacentElement("afterend", preview);
  function escapeText(value) {
    return value.replace(/[&<>"']/g, function (c) {
      return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c];
    });
  }
  function renderMarkdown(value) {
    const tick = String.fromCharCode(96);
    let listType = null;
    let output = "";
    escapeText(value).split(/\r?\n/).forEach(function (line) {
      let match = line.match(/^[-*] (.*)$/);
      let kind = "ul";
      if (!match) {
        match = line.match(/^\d+\. (.*)$/);
        kind = "ol";
      }
      if (match) {
        if (listType !== kind) {
          if (listType) output += "</" + listType + ">";
          output += "<" + kind + ">";
          listType = kind;
        }
        output += "<li>" + match[1] + "</li>";
        return;
      }
      if (listType) {
        output += "</" + listType + ">";
        listType = null;
      }
      if (!line) return;
      let heading = line.match(/^(#{1,3}) (.*)$/);
      if (heading) {
        output += "<h" + heading[1].length + ">" + heading[2] + "</h" + heading[1].length + ">";
        return;
      }
      const codePattern = new RegExp(tick + "([^" + tick + "]+)" + tick, "g");
      const text = line.replace(codePattern, "<code>$1</code>")
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.+?)\*/g, "<em>$1</em>");
      output += "<p>" + text + "</p>";
    });
    if (listType) output += "</" + listType + ">";
    return output;
  }
  show.addEventListener("click", function () {
    preview.innerHTML = renderMarkdown(description.value);
    description.hidden = true;
    preview.hidden = false;
    show.classList.add("selected");
    write.classList.remove("selected");
  });
  write.addEventListener("click", function () {
    description.hidden = false;
    preview.hidden = true;
    write.classList.add("selected");
    show.classList.remove("selected");
  });
});
