// El código del manual se colorea como en Studio, se puede copiar con un
// clic, y el índice de la derecha marca por dónde vas leyendo.
(() => {
  const KEYWORDS = new Set((
    "bpm seed beats length master title artist import ver visual energy " +
    "gain dist pan prob lpf hpf res delay tiempo feedback reverb sala crush pump " +
    "fold chorus phaser chop width attack decay sustain release tune voices detune " +
    "glide env desde hasta trozos velocidad synth sample kick snare hat " +
    "saw square sine triangle pulse noise hoover reese acid " +
    "gabber hardstyle frenchcore donk techno clap rim open texto"
  ).split(" "));

  // En el móvil el menú empieza plegado: si no, empuja el texto muy abajo.
  if (matchMedia("(max-width: 820px)").matches) {
    for (const d of document.querySelectorAll(".side details")) d.removeAttribute("open");
  }

  const esc = s => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const span = (cls, s) => `<span class="${cls}">${esc(s)}</span>`;

  function paintLine(line) {
    // El comentario va hasta el final de la línea.
    // Solo cuenta el que empieza la línea o va tras un espacio: el de
    // `F#2` es parte de la nota.
    const found = /(^|\s)#/.exec(line);
    const hash = found ? found.index + found[1].length : -1;
    const code = hash >= 0 ? line.slice(0, hash) : line;
    const comment = hash >= 0 ? line.slice(hash) : "";
    // Una sección: «drop 16:».
    const section = /^\s*([a-z_][\w]*)\s+(\d+)\s*:\s*$/i.exec(code);
    if (section) {
      return code.replace(/^(\s*)(\S+)(\s+)(\d+)(\s*:)/, (_, a, name, b, n, c) =>
        esc(a) + span("t-sec", name) + esc(b) + span("t-num", n) + esc(c)) + (comment ? span("t-com", comment) : "");
    }
    const out = code.replace(/("[^"]*")|(\b[A-G][#b]?-?\d\b)|(-?\b\d+(?:\.\d+)?\b)|([A-Za-záéíóúñ_][\wáéíóúñ]*)|([xX?]+)|([^"\wxX?]+)/g,
      (m, str, note, num, word, hits, rest) => {
        if (str) return span("t-str", str);
        if (note) return span("t-note", note);
        if (num) return span("t-num", num);
        if (word) return KEYWORDS.has(word) ? span("t-kw", word) : esc(word);
        if (hits) return span("t-hit", hits);
        return esc(rest);
      });
    return out + (comment ? span("t-com", comment) : "");
  }

  for (const pre of document.querySelectorAll('pre.code')) {
    const code = pre.querySelector("code");
    const text = code.textContent;
    if (pre.dataset.lang === "cicada" || pre.dataset.lang === "text") {
      code.innerHTML = text.split("\n").map(paintLine).join("\n");
    }
    if (pre.dataset.lang === "cicada") {
      const button = document.createElement("button");
      button.className = "copy";
      button.type = "button";
      button.textContent = "copiar";
      button.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(text);
          button.textContent = "copiado";
        } catch {
          button.textContent = "no se pudo";
        }
        setTimeout(() => (button.textContent = "copiar"), 1400);
      });
      pre.appendChild(button);
    }
  }

  // El índice: marca el apartado que se está leyendo.
  const links = [...document.querySelectorAll(".toc a")];
  if (!links.length || !("IntersectionObserver" in window)) return;
  const byId = new Map(links.map(a => [decodeURIComponent(a.hash.slice(1)), a]));
  const seen = new Map();
  const observer = new IntersectionObserver(entries => {
    for (const e of entries) seen.set(e.target.id, e.isIntersecting);
    const current = [...byId.keys()].find(id => seen.get(id));
    if (!current) return;
    links.forEach(a => a.classList.remove("on"));
    byId.get(current)?.classList.add("on");
  }, { rootMargin: "0px 0px -70% 0px" });
  for (const id of byId.keys()) {
    const el = document.getElementById(id);
    if (el) observer.observe(el);
  }
})();
