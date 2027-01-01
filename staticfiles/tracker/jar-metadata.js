(() => {
  const form = document.getElementById("modrinth-version-form");
  if (!form) return;
  const files = form.querySelector("#id_files");
  const version = form.querySelector("#id_version_number");
  const name = form.querySelector("#id_name");
  const message = document.getElementById("jar-detection-message");
  if (!files || !version || !name) return;
  const modName = form.dataset.modName;
  let generatedName = name.value;
  let generation = 0;
  function updateName() {
    if (!name.value || name.value === generatedName) {
      name.value = version.value.trim() ? modName + " " + version.value.trim() : "";
      generatedName = name.value;
    }
  }
  version.addEventListener("input", updateName);
  updateName();

  const decoder = new TextDecoder();
  async function readMetadata(file) {
    const tailOffset = Math.max(0, file.size - 65557);
    const tail = new DataView(await file.slice(tailOffset).arrayBuffer());
    let end = -1;
    for (let i = tail.byteLength - 22; i >= 0; i--) {
      if (tail.getUint32(i, true) === 0x06054b50 && i + 22 + tail.getUint16(i + 20, true) === tail.byteLength) {
        end = i; break;
      }
    }
    if (end < 0) return null;
    const size = tail.getUint32(end + 12, true);
    const offset = tail.getUint32(end + 16, true);
    if (size > 8 * 1024 * 1024 || offset + size > file.size) return null;
    const directory = new DataView(await file.slice(offset, offset + size).arrayBuffer());
    const wanted = ["fabric.mod.json", "quilt.mod.json", "META-INF/neoforge.mods.toml",
      "META-INF/mods.toml", "META-INF/MANIFEST.MF"];
    const entries = new Map();
    for (let pos = 0; pos + 46 <= directory.byteLength;) {
      if (directory.getUint32(pos, true) !== 0x02014b50) break;
      const nameSize = directory.getUint16(pos + 28, true);
      const extra = directory.getUint16(pos + 30, true);
      const comment = directory.getUint16(pos + 32, true);
      if (pos + 46 + nameSize + extra + comment > directory.byteLength) break;
      const entryName = decoder.decode(new Uint8Array(directory.buffer, pos + 46, nameSize));
      if (wanted.includes(entryName)) entries.set(entryName, {
        method: directory.getUint16(pos + 10, true),
        compressed: directory.getUint32(pos + 20, true),
        length: directory.getUint32(pos + 24, true),
        offset: directory.getUint32(pos + 42, true)
      });
      pos += 46 + nameSize + extra + comment;
    }
    async function contents(key) {
      const e = entries.get(key);
      if (!e || e.length > 262144 || e.compressed > 262144 || e.offset + 30 > file.size) return "";
      const header = new DataView(await file.slice(e.offset, e.offset + 30).arrayBuffer());
      if (header.getUint32(0, true) !== 0x04034b50) return "";
      const start = e.offset + 30 + header.getUint16(26, true) + header.getUint16(28, true);
      const blob = file.slice(start, start + e.compressed);
      if (e.method === 0) return decoder.decode(await blob.arrayBuffer());
      if (e.method !== 8 || typeof DecompressionStream === "undefined") return "";
      const reader = blob.stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader();
      const chunks = []; let total = 0;
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        total += value.length;
        if (total > 262144) { await reader.cancel(); return ""; }
        chunks.push(value);
      }
      const bytes = new Uint8Array(total); let pos = 0;
      for (const chunk of chunks) { bytes.set(chunk, pos); pos += chunk.length; }
      return decoder.decode(bytes);
    }
    const manifest = await contents("META-INF/MANIFEST.MF");
    const manifestVersion = manifest.match(/^(?:Implementation-Version|Specification-Version):\s*(.+)$/mi)?.[1]?.trim();
    let result = "";
    if (entries.has("fabric.mod.json")) result = JSON.parse(await contents("fabric.mod.json")).version;
    else if (entries.has("quilt.mod.json")) result = JSON.parse(await contents("quilt.mod.json")).quilt_loader?.version;
    else {
      const toml = await contents(entries.has("META-INF/neoforge.mods.toml") ? "META-INF/neoforge.mods.toml" : "META-INF/mods.toml");
      const section = toml.split(/\[\[mods\]\]/i)[1]?.split(/\n\s*\[/)[0] || "";
      result = section.match(/^\s*version\s*=\s*["']([^"']+)["']/m)?.[1];
    }
    if (typeof result !== "string" || result.includes("${")) result = manifestVersion;
    return typeof result === "string" && result.length <= 64 ? result : null;
  }
  files.addEventListener("change", async () => {
    const current = ++generation;
    const file = files.files[0];
    if (!file) return;
    message.textContent = "Reading JAR metadata…";
    try {
      const detected = await readMetadata(file);
      if (current !== generation) return;
      if (detected) {
        version.value = detected; updateName();
        message.textContent = "Version detected from the primary file. You can edit it.";
      } else message.textContent = "No version detected. Enter the version manually.";
    } catch {
      if (current === generation) message.textContent = "Could not read JAR metadata. Enter the version manually.";
    }
  });
})();
