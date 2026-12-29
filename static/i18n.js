/* The PC page in English or Simplified Chinese.

   The page is built in English. This swaps every text and label that matches an entry of
   i18n/strings.json (the same table the iPhone app reads), including entries with {placeholders},
   and keeps doing so as the page redraws, through a MutationObserver. That way no line of app.js
   has to change for a label to be translated, and a label missing from the table simply stays in
   English. Chinese is the default. The choice is kept in the app's settings (GET/POST
   /api/settings, key "lang"), so every window and browser on this PC shows the same language;
   localStorage "bl.pc.lang" is only a copy, read before the page draws so English never flashes. */
(function (root) {
  "use strict";
  const KEY = "bl.pc.lang";
  const ATTRS = ["placeholder", "title", "aria-label"];
  const SKIP = { SCRIPT: 1, STYLE: 1, TEXTAREA: 1 };
  // The placeholders that only ever hold a whole number: since.* durations and the ages.
  const WHOLE = /^[mhdw]$/;
  const LIST_JOINS = [", ", " + "];

  function choice() {
    try { return root.localStorage ? root.localStorage.getItem(KEY) || "" : ""; } catch (e) { return ""; }
  }
  function setChoice(v) {
    try { root.localStorage.setItem(KEY, v); } catch (e) { /* private window: stays English */ }
  }
  /** "en" or "zh-Hans": the stored choice, else Chinese (no longer Windows' language: the app
      window reports English on an English Windows, and the family reads Chinese). */
  function resolved() {
    const c = choice();
    return c === "en" || c === "zh-Hans" ? c : "zh-Hans";
  }
  /** The settings file is the record; the copy here may be missing or stale (another window
      changed it, the cache was cleared). When they differ, take the file's and reload once. */
  function syncFromServer(current) {
    if (!root.fetch) return;
    root.fetch("/api/settings", { cache: "no-cache" })
      .then((r) => (r.ok ? r.json() : null))
      .then((j) => {
        const lang = j && j.settings && j.settings.lang;
        if (lang !== "en" && lang !== "zh-Hans") return;
        if (choice() !== lang) setChoice(lang);
        // Reload only when the copy really took, or a blocked localStorage would loop.
        if (lang !== current && choice() === lang) root.location.reload();
      })
      .catch(() => { /* an old server or none: keep the copy */ });
  }

  // Dates the Chinese way. The shared core.js (also the frozen phone web app) keeps its
  // English formatters; on this page they are swapped for these when the language is Chinese.
  const ZH_DOW = "日一二三四五六";
  function zhDay(iso) {
    const s = String(iso);
    const y = Number(s.slice(0, 4)), m = Number(s.slice(5, 7)), d = Number(s.slice(8, 10));
    const dt = new Date(Date.UTC(y, m - 1, d));
    if (Number.isNaN(dt.getTime())) return s.slice(0, 10);
    return `${y}年${m}月${d}日 周${ZH_DOW[dt.getUTCDay()]}`;
  }
  function chineseDates(core) {
    if (!core || typeof core.fmtTime !== "function") return;
    core.fmtDay = zhDay;
    core.fmtDateTime = (iso) => `${zhDay(iso)} ${core.fmtTime(iso)}`;
  }

  const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

  /** A translate(text) for one table: exact strings first, then the templates, longest first so
      the most specific one wins. Surrounding whitespace is kept; a value filling a placeholder is
      translated too ("{type} saved" with "Feed"). A text joined with " · " is matched with care,
      see translate(). */
  function make(table) {
    const exact = new Map();
    const templates = [];
    for (const key of Object.keys(table || {})) {
      const e = table[key];
      if (!e || typeof e.en !== "string" || typeof e["zh-Hans"] !== "string") continue;
      const en = e.en.trim();
      const zh = e["zh-Hans"];
      if (!en || en === zh) continue;
      if (/\{[a-zA-Z]+\}/.test(en)) {
        // A template must carry words of its own, or "{a}" would match every text on the page —
        // except a clock unit after whole numbers only: "{m} m" can take "45 m" and nothing else.
        const letters = en.replace(/\{[a-zA-Z]+\}/g, "").replace(/[^A-Za-z]/g, "").length;
        const allWhole = (en.match(/\{[a-zA-Z]+\}/g) || []).every((p) => WHOLE.test(p.slice(1, -1)));
        if (letters < 2 && !(letters === 1 && allWhole)) continue;
        // {n} is always a number (a count, an amount, a percentile label such as "<1"); held to
        // that, "{n} entry" cannot take "Bulk entry" for a count nor "{n} cm" half a growth line.
        // {m} {h} {d} {w} are whole minutes, hours, days, weeks (or months in an age).
        const names = [];
        const body = escapeRe(en).replace(/\\\{([a-zA-Z]+)\\\}/g, (m, n) => {
          names.push(n);
          if (n === "n") return "([<>]?-?\\d[\\d,.]*)";
          return WHOLE.test(n) ? "(\\d+)" : "(.+?)";
        });
        templates.push({ re: new RegExp("^" + body + "$"), names, zh, en, len: en.length, dotted: en.indexOf(" · ") >= 0 });
      } else if (!exact.has(en)) {
        exact.set(en, zh);
      }
    }
    templates.sort((a, b) => b.len - a.len);

    function translate(text) {
      if (typeof text !== "string") return text;
      const lead = /^\s*/.exec(text)[0];
      const rest = text.slice(lead.length);
      const trail = /\s*$/.exec(rest)[0];
      const core = rest.slice(0, rest.length - trail.length);
      if (!core || !/[A-Za-z]/.test(core)) return text;
      if (exact.has(core)) return lead + exact.get(core) + trail;
      // A text joined with " · " (a growth line, the bulk counts) would otherwise go to the first
      // template that fits it at all, which lets one placeholder swallow the rest of the line:
      // "Weight {weight}" took "5.2 kg · Length 59.7 cm" whole, "{n} sleep · {duration}" took the
      // counts. So such a text tries, in order, a template written with " · " whose values hold
      // no " · " ("{what} · bottom washed"), then each piece on its own — taken when any piece
      // has a translation, so a formula's name or an English date beside it stays as it is — and
      // only then the templates as before.
      if (core.indexOf(" · ") >= 0) {
        for (const t of templates) {
          if (!t.dotted) continue;
          const m = t.re.exec(core);
          if (m && m.slice(1).every((v) => v.indexOf(" · ") < 0)) return lead + fill(t, m) + trail;
        }
        const parts = core.split(" · ");
        const done = parts.map(translate);
        if (done.some((d, i) => d !== parts[i])) return lead + done.join(" · ") + trail;
      }
      // A list joined with ", " (a diaper's "yellow, seedy, bottom washed") or " + " (a paper
      // row's "15 min + 20 ml formula") goes word by word — taken only when every word has a
      // translation, so a note typed with a comma stays as it was typed. A template written with
      // the joiner ("made {made}, left {left}") is tried first.
      for (const sep of LIST_JOINS) {
        if (core.indexOf(sep) < 0) continue;
        for (const t of templates) {
          if (t.en.indexOf(sep) < 0) continue;
          const m = t.re.exec(core);
          if (m) return lead + fill(t, m) + trail;
        }
        const parts = core.split(sep);
        const done = parts.map(translate);
        if (done.every((d, i) => d !== parts[i] || !/[A-Za-z]/.test(parts[i]))) {
          return lead + done.join(sep === ", " ? "、" : sep) + trail;
        }
      }
      for (const t of templates) {
        const m = t.re.exec(core);
        if (m) return lead + fill(t, m) + trail;
      }
      return text;
    }
    function fill(t, m) {
      let out = t.zh;
      t.names.forEach((n, i) => { out = out.split("{" + n + "}").join(translate(m[i + 1])); });
      return out;
    }
    return translate;
  }

  function translateAttrs(translate, node) {
    for (const a of ATTRS) {
      const v = node.getAttribute && node.getAttribute(a);
      if (v) {
        const t = translate(v);
        if (t !== v) node.setAttribute(a, t);
      }
    }
  }
  /** Translate a node and everything under it; a textarea (typed text) is left alone. */
  function apply(translate, node) {
    if (!node) return;
    if (node.nodeType === 3) {
      const p = node.parentNode;
      if (p && SKIP[p.nodeName]) return;
      const t = translate(node.nodeValue);
      if (t !== node.nodeValue) node.nodeValue = t;
      return;
    }
    if (node.nodeType !== 1 || SKIP[node.nodeName]) return;
    translateAttrs(translate, node);
    for (const c of Array.from(node.childNodes)) apply(translate, c);
  }

  async function start() {
    const lang = resolved();
    const doc = root.document;
    doc.documentElement.lang = lang === "zh-Hans" ? "zh-Hans" : "en";
    syncFromServer(lang);
    if (lang !== "zh-Hans") return;
    // Before the first await: app.js has not drawn anything yet, so every date comes out Chinese.
    // core.js declares Core with a top-level const, which is a global name but not a window
    // property, so it is looked up by name.
    chineseDates(typeof Core !== "undefined" ? Core : root.Core);   // eslint-disable-line no-undef
    // Hidden until translated, so the English does not flash; shown regardless after 2 s.
    doc.documentElement.style.visibility = "hidden";
    const show = () => { doc.documentElement.style.visibility = ""; };
    const fallback = setTimeout(show, 2000);
    let table;
    try {
      const r = await fetch("/i18n/strings.json", { cache: "no-cache" });
      table = (await r.json()).strings;
    } catch (e) {
      clearTimeout(fallback);
      show();
      return;
    }
    const translate = make(table);
    apply(translate, doc.body);
    doc.title = translate(doc.title);
    new MutationObserver((muts) => {
      for (const m of muts) {
        if (m.type === "childList") m.addedNodes.forEach((n) => apply(translate, n));
        else if (m.type === "characterData") apply(translate, m.target);
        else if (m.type === "attributes") translateAttrs(translate, m.target);
      }
    }).observe(doc.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
    clearTimeout(fallback);
    show();
  }

  const api = { make, resolved, choice, setChoice, start, zhDay, chineseDates };
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.I18n = api;
    if (root.document) start();
  }
})(typeof window !== "undefined" ? window : globalThis);
