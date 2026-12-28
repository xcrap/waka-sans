/* Shared by the specimen and comparison. Data comes from the built fonts. */
(() => {
  "use strict";
  const coverage = new Set(window.WAKA_GLYPHS.flatMap(([, chars]) => [...chars]));

  function display(ch) {
    // Draw the actual width of a space between two rules, in the selected
    // font and style. Selection and copying always use the original character.
    if (/^\p{Zs}$/u.test(ch)) {
      const blank = document.createElement("span");
      blank.className = "space-mark";
      blank.textContent = ch;
      return blank;
    }
    if (ch === "\r") return "CR";
    if (ch === "\u2028") return "LS";
    if (ch === "\u2029") return "PS";
    return /\p{Mark}/u.test(ch) ? "o" + ch : ch;
  }

  function label(ch) {
    const code = ch.codePointAt(0).toString(16).toUpperCase().padStart(4, "0");
    return "U+" + code + " · " + (window.WAKA_NAMES[ch] || ch);
  }

  function unsupported(text) {
    // Check direct coverage first: NFC would turn the supported ohm sign
    // into Greek omega. Also accept decomposable base + mark sequences.
    return [...new Set(text)].filter(ch => !coverage.has(ch) && !/[\n\t]/.test(ch) &&
      ![...ch.normalize("NFD")].every(part => coverage.has(part)));
  }

  function grid(container, onSelect, {rowClass, initial = "g", render = display}) {
    const cells = [];
    let current;
    const groups = document.createDocumentFragment();
    for (const [title, chars] of window.WAKA_GLYPHS) {
      const h = document.createElement("h4");
      h.textContent = title + " (" + [...chars].length + ")";
      const group = document.createElement("div");
      group.className = rowClass;
      group.setAttribute("role", "group");
      group.setAttribute("aria-label", title);
      for (const ch of chars) {
        const cell = document.createElement("button");
        cell.type = "button";
        cell.tabIndex = -1;
        cell.title = label(ch);
        cell.setAttribute("aria-label", cell.title);
        cell.append(render(ch));
        cell.addEventListener("click", () => select(cell, ch));
        cell.addEventListener("focus", () => select(cell, ch));
        cells.push(cell);
        group.append(cell);
      }
      groups.append(h, group);
    }
    function select(cell, ch) {
      if (current === cell) return;
      if (current) {
        current.removeAttribute("aria-current");
        current.tabIndex = -1;
      }
      current = cell;
      cell.tabIndex = 0;
      cell.setAttribute("aria-current", "true");
      onSelect(ch, cell);
    }

    container.replaceChildren(groups);
    container.addEventListener("keydown", event => {
      if (event.altKey || event.metaKey || event.ctrlKey) return;
      const i = cells.indexOf(event.target);
      if (i < 0) return;
      let target;
      switch (event.key) {
        case "ArrowRight": target = i + 1; break;
        case "ArrowLeft": target = i - 1; break;
        case "Home": target = 0; break;
        case "End": target = cells.length - 1; break;
        case "ArrowUp":
        case "ArrowDown": {
          // Follow the rendered rows, including partially filled last rows.
          const step = event.key === "ArrowDown" ? 1 : -1;
          const {offsetTop: top, offsetLeft: left} = cells[i];
          let j = i + step;
          while (cells[j]?.offsetTop === top) j += step;
          target = j;
          while (cells[j] && cells[j].offsetTop === cells[target].offsetTop) {
            if (Math.abs(cells[j].offsetLeft - left) < Math.abs(cells[target].offsetLeft - left)) target = j;
            j += step;
          }
          break;
        }
        default: return;
      }
      event.preventDefault();
      cells[target]?.focus();
    });
    const first = [...coverage].indexOf(initial);
    select(cells[first], initial);
  }

  window.WakaGlyphs = { grid, label, display, unsupported };
})();
