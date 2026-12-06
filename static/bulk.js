/* Baby Log — the bulk-entry shorthand parser for the PC's Catch up screen (SPEC.md §6.2).

   A month of paper slips, twenty-odd lines a day, typed as one line per entry. Every form has
   a short English spelling, the fast one to type (owner's request, 6 Dec 2026); the Chinese
   words are accepted beside them:

       11/02                  a day header: 11/02 · 11-02 · 11.2 · 2026-11-02 · 11月2日 · 2日
       130 70 enfamil         01:30, a 70 ml formula feed of Enfamil
       130 90-20              a bottle of 90 made, 20 left: 70 drunk (also 90剩20, 冲90剩20)
       345 w                  03:45, a wet diaper (d dirty, wd both; also 尿, 屎, 尿屎)
       400 wd+                wet + dirty, bottom washed (also wd wash, wd 洗, wd 洗屁股)
       1:30pm 80 # slow       13:30, 80 ml of the last formula, note "slow" (also 下午1:30)
       1000 t 15              tummy time, 15 min (also tummy 15, 抬头 15, 抬头15分钟)
       1100 s 20              sun time, 20 min (also sun 20, 晒 20, 晒太阳 20)
       1000-1015 t            the minutes from a time range
       2200-130 z             a sleep from 22:00 to 01:30 the next day (also sleep, nap, 睡)
       900 wt 5.2 l 59.7 h 39.3  growth: 5.2kg · 5200g · 10.4斤; len/身长, hc/head/头围
       900 # shots            a note on its own
       1015 sp 10             a spit-up of about 10 ml, an entry of its own (also spit 10, 溢奶 10,
                              吐奶 10; sp alone when no amount was guessed)

   Pure functions, no DOM, no storage, and nothing from Core beyond what the caller passes in
   (opts.isoLocal), so the file runs standalone under Node for tests/test_bulk.py. Nothing here
   throws on bad input: every line becomes a row, and a line the parser cannot read is a row with
   `error` set, so the preview can show the slip beside the complaint and the save can skip it.
   Must run in Edge and Node 14/16 — so no ??=, no .at(), no optional chaining. */
"use strict";

const Bulk = (() => {
  const pad = (n) => String(n).padStart(2, "0");
  const OZ_ML = 29.5735;
  const MIN = 60000;

  // Day headers. The year forms accept 年/月/日 as well as - / . so a slip copied from a
  // Chinese calendar reads; the 日 after the day is optional everywhere it could appear.
  const FULL_DATE = /^(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?$/;
  const MONTH_DAY = /^(\d{1,2})[-/.月](\d{1,2})日?$/;
  const DAY_ONLY = /^(\d{1,2})日$/;

  // The time at the head of an entry: an optional Chinese half-day word, the digits (3 or 4
  // without a colon, or h:mm), an optional am/pm, then whitespace, a range dash or the end of
  // the line — the boundary is what stops "1300 70" from being read as 13:00 + "70" and "130070"
  // as anything, while "2200-0130" still reads as a range.
  const TIME_RE = /^(上午|早上|早晨|凌晨|下午|中午|傍晚|晚上)?\s*(\d{1,2}:\d{2}|\d{3,4})\s*(am|pm|a\.m\.|p\.m\.)?(?=\s|$|[-~～到至])/i;
  const RANGE_RE = /^(?:-|~|～|到|至)\s*/;
  const AM_WORDS = ["上午", "早上", "早晨", "凌晨"];
  const PM_WORDS = ["下午", "中午", "傍晚", "晚上"];

  // A feed: an optional 奶, the ml (whole or decimal), an optional ml/毫升, then the formula name.
  const FEED_RE = /^(?:奶\s*)?(\d+(?:\.\d+)?)\s*(?:ml|毫升)?(?:\s+(.*))?$/i;
  // A bottle made and what was left of it, the way the phone's feed sheet records it: 90-20,
  // 90剩20, 冲90剩20, "made 90 left 20". What was drunk is the difference.
  const MADE_RE = /^(?:奶\s*)?(?:(?:冲|made)\s*)?(\d+(?:\.\d+)?)\s*(?:ml|毫升)?\s*(?:-|剩|left)\s*(\d+(?:\.\d+)?)\s*(?:ml|毫升)?(?:\s+(.*))?$/i;
  const DIAPERS = {
    w: "wet", wet: "wet", "尿": "wet", "小便": "wet", "尿尿": "wet",
    d: "dirty", dirty: "dirty", p: "dirty", poo: "dirty", poop: "dirty",
    "屎": "dirty", "便": "dirty", "大便": "dirty", "便便": "dirty",
    wd: "both", dw: "both", both: "both", "尿屎": "both", "屎尿": "both", "都有": "both",
  };
  // "w+", "wd wash", "d 洗屁股": the diaper word, then that the bottom was washed. A bare "+"
  // is the quick one: two keys, no Chinese input method.
  const WASHED_RE = /^(.*?)\s*(\+|\+?\s*(?:洗屁股|洗|washed|wash))$/i;
  // Tummy time and sun time share the `tummy` type (activity null/"tummy" or "sun").
  const ACTIVITIES = {
    t: "tummy", tummy: "tummy", "抬头": "tummy", "趴": "tummy", "趴趴": "tummy",
    s: "sun", sun: "sun", "晒": "sun", "晒太阳": "sun",
  };
  const ACT_RE = /^(\S+?)\s*(?:(\d+(?:\.\d+)?)\s*(?:minutes|minute|mins|min|m|分钟|分)?)?$/i;
  const SLEEPS = { "睡": 1, "睡觉": 1, "小睡": 1, sleep: 1, nap: 1, z: 1, zz: 1, zzz: 1 };
  // A spit-up (溢奶) and its estimated ml, never part of a feed: "sp 10", "spit ~10ml", "溢奶10".
  const SPIT_RE = /^(?:sp|spit|spitup|spit-up|溢|溢奶|吐|吐奶)\s*(?:(?:~|约)?\s*(\d+(?:\.\d+)?)\s*(?:ml|毫升)?)?$/i;
  // Growth: any of weight, length and head, in any order, each with its word or its unit. A bare
  // weight under 30 is kilograms, otherwise grams; 斤 is half a kilogram (how it is often said).
  const GROWTH_ITEMS = [
    ["weight", /^(?:体重|weight|wt)\s*(\d+(?:\.\d+)?)\s*(kg|公斤|千克|g|克|斤)?/i],
    ["weight", /^(\d+(?:\.\d+)?)\s*(kg|公斤|千克|g|克|斤)(?![a-z])/i],
    ["length", /^(?:身长|身高|length|len|l)\s*(\d+(?:\.\d+)?)\s*(?:cm|厘米)?/i],
    ["head", /^(?:头围|head|hc|h)\s*(\d+(?:\.\d+)?)\s*(?:cm|厘米)?/i],
    ["length", /^(\d+(?:\.\d+)?)\s*(?:cm|厘米)(?![a-z])/i],
  ];
  // Plausible from birth to seven (the growth standard's range); outside is a typo, said so.
  const LIMITS = { weight_g: [500, 40000], length_cm: [30, 150], head_cm: [20, 65] };

  // The same shape Core.isoLocal writes, for a caller that passes no isoLocal (tests, a REPL).
  function isoLocalFallback(d) {
    const off = -d.getTimezoneOffset();
    const a = Math.abs(off);
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
      + `T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
      + `${off < 0 ? "-" : "+"}${pad(Math.floor(a / 60))}:${pad(a % 60)}`;
  }
  const dateStr = (y, m, d) => `${y}-${pad(m)}-${pad(d)}`;
  const daysIn = (y, m) => new Date(Date.UTC(y, m, 0)).getUTCDate();
  const localDateOf = (d) => dateStr(d.getFullYear(), d.getMonth() + 1, d.getDate());
  const round1 = (x) => Math.round(x * 10) / 10;

  // A header line → {date, month} or {error}, or null when the line is not a date at all.
  // `ctx` carries the month the previous header set (for "2日") and today's date for the year
  // rule: the current year unless that would be in the future, then the year before — the slips
  // are always about days already lived, so "12/02" typed on 3 Nov means last December.
  function parseHeader(text, ctx) {
    let m = FULL_DATE.exec(text);
    let y, mo, d, fixedYear = false;
    if (m) { y = Number(m[1]); mo = Number(m[2]); d = Number(m[3]); fixedYear = true; }
    else if ((m = MONTH_DAY.exec(text))) { mo = Number(m[1]); d = Number(m[2]); }
    else if ((m = DAY_ONLY.exec(text))) { mo = ctx.month; d = Number(m[1]); }
    else return null;
    // Without a year, 2000 (a leap year) stands in so 29 Feb is judged once the year is known.
    if (mo < 1 || mo > 12 || d < 1 || d > daysIn(fixedYear ? y : 2000, mo)) {
      return { error: `not a real date: ${text}` };
    }
    if (!fixedYear) {
      y = Number(ctx.today.slice(0, 4));
      if (dateStr(y, mo, d) > ctx.today) y -= 1;
      if (d > daysIn(y, mo)) return { error: `not a real date: ${text}` };
    }
    return { date: dateStr(y, mo, d), month: mo };
  }

  // The time at the head of an entry → {hhmm, rest, half} or {error}. 12-hour only when an
  // am/pm word is present; 凌晨/晚上 12:xx is midnight-side in Chinese usage, so both map hour
  // 12 to 0, while an English "12:30 pm" stays noon. `half` says which word was there ("am",
  // "pm" or null), so the end of a range can follow its start ("下午1:30-3:00" ends at 15:00).
  function parseTime(text) {
    const m = TIME_RE.exec(text);
    if (!m) return { error: "unreadable time" };
    const word = m[1] || "";
    const digits = m[2];
    const suffix = (m[3] || "").toLowerCase().replace(/\./g, "");
    let h, mi;
    if (digits.indexOf(":") >= 0) {
      const parts = digits.split(":");
      h = Number(parts[0]); mi = Number(parts[1]);
    } else {
      h = Number(digits.slice(0, digits.length - 2));
      mi = Number(digits.slice(-2));
    }
    const am = suffix === "am" || AM_WORDS.indexOf(word) >= 0;
    const pm = suffix === "pm" || PM_WORDS.indexOf(word) >= 0;
    if (am && pm) return { error: "unreadable time" };
    if (am) {
      if (h > 12) return { error: "unreadable time" };
      if (h === 12) h = 0;
    } else if (pm) {
      if (h < 12) h += 12;
      else if (h === 12 && word === "晚上") h = 0;
    }
    if (h > 23 || mi > 59) return { error: "unreadable time" };
    return { hhmm: `${pad(h)}:${pad(mi)}`, rest: text.slice(m[0].length).trim(), half: am ? "am" : pm ? "pm" : null };
  }

  // The end of a range, in minutes after the start (1..1439), or null. A plain end after an
  // afternoon start reads in the afternoon when that keeps it later the same day ("下午1:30-3:00"),
  // and otherwise as written; an end at or before the start is the next day ("2200-0130").
  function rangeMinutes(start, end) {
    const s = Number(start.hhmm.slice(0, 2)) * 60 + Number(start.hhmm.slice(3, 5));
    let e = Number(end.hhmm.slice(0, 2)) * 60 + Number(end.hhmm.slice(3, 5));
    if (start.half === "pm" && !end.half && e < 12 * 60 && e + 12 * 60 > s) e += 12 * 60;
    let span = e - s;
    if (span <= 0) span += 24 * 60;
    return span >= 24 * 60 ? null : span;
  }

  // A typed formula name spelt the way it is already on file ("enfamil" → "Enfamil"), so a
  // month typed in lower case does not become a second chip beside the real one; a name never
  // seen before gets its initials capitalised.
  function canonical(typed, known) {
    const low = typed.toLowerCase();
    for (const k of known || []) if (typeof k === "string" && k.toLowerCase() === low) return k;
    return typed.replace(/(^|\s)(\S)/g, (m0, sp, ch) => sp + ch.toUpperCase());
  }

  // "wt 5.2 h 39.3" / "体重 5.2 头围 39.3" → {data} or {error}, or null when it is not growth.
  function parseGrowth(text) {
    const data = { weight_g: null, length_cm: null, head_cm: null };
    let rest = text.trim();
    let any = false;
    while (rest) {
      let hit = null;
      for (const item of GROWTH_ITEMS) {
        const m = item[1].exec(rest);
        if (m) { hit = { field: item[0], m }; break; }
      }
      if (!hit) return any ? { error: `unreadable growth: ${text}` } : null;
      const v = Number(hit.m[1]);
      if (hit.field === "weight") {
        if (data.weight_g != null) return { error: "weight given twice" };
        const u = (hit.m[2] || "").toLowerCase();
        const g = u === "g" || u === "克" ? v : u === "斤" ? v * 500 : u ? v * 1000 : (v < 30 ? v * 1000 : v);
        data.weight_g = Math.round(g);
      } else {
        const key = hit.field === "length" ? "length_cm" : "head_cm";
        if (data[key] != null) return { error: `${hit.field} given twice` };
        data[key] = round1(v);
      }
      any = true;
      rest = rest.slice(hit.m[0].length).replace(/^[\s,，;；·]+/, "");
    }
    const bad = checkGrowth(data);
    return bad ? { error: bad } : { data };
  }

  // A growth entry's values against LIMITS → the complaint, or null. The Catch up strip's
  // growth fields ask the same question.
  function checkGrowth(data) {
    for (const key of Object.keys(LIMITS)) {
      const v = data[key];
      if (v != null && (v < LIMITS[key][0] || v > LIMITS[key][1])) {
        const shown = key === "weight_g" ? `${v / 1000} kg` : `${v} cm`;
        return `${key === "weight_g" ? "weight" : key === "length_cm" ? "length" : "head"} looks wrong: ${shown}`;
      }
    }
    return null;
  }

  // What happened → {type, data, typed?, range?} or {error}. `range` says how a time range
  // is used: "end" (sleep: needs one), "minutes" (tummy/sun: may give the minutes), or absent
  // (a range is refused).
  function parseWhat(text, lastFormula, known) {
    const key = text.toLowerCase();
    if (Object.prototype.hasOwnProperty.call(DIAPERS, key)) {
      const which = DIAPERS[key];
      return { type: "diaper", data: { wet: which !== "dirty", dirty: which !== "wet" } };
    }
    if (!text) return { error: "nothing after the time" };
    const washed = WASHED_RE.exec(text);
    if (washed && Object.prototype.hasOwnProperty.call(DIAPERS, washed[1].toLowerCase())) {
      const which = DIAPERS[washed[1].toLowerCase()];
      return { type: "diaper", data: { wet: which !== "dirty", dirty: which !== "wet", washed: true } };
    }
    if (Object.prototype.hasOwnProperty.call(SLEEPS, key)) {
      return { type: "sleep", data: {}, range: "end" };
    }
    const act = ACT_RE.exec(text);
    if (act && Object.prototype.hasOwnProperty.call(ACTIVITIES, act[1].toLowerCase())) {
      const minutes = act[2] == null ? null : Math.round(Number(act[2]));
      if (minutes != null && (minutes <= 0 || minutes > 24 * 60)) return { error: "minutes must be between 1 and 1440" };
      return { type: "tummy", data: { minutes, activity: ACTIVITIES[act[1].toLowerCase()] }, range: "minutes" };
    }
    const spit = SPIT_RE.exec(text);
    if (spit) {
      const ml = spit[1] == null ? null : Math.round(Number(spit[1]) * 10) / 10;
      if (ml != null && !(ml > 0)) return { error: "a spit-up amount must be more than 0 ml" };
      return { type: "spitup", data: { ml } };
    }
    const growth = parseGrowth(text);
    if (growth) return growth.error ? growth : { type: "growth", data: growth.data };
    const made = MADE_RE.exec(text);
    if (made) {
      const madeMl = Math.round(Number(made[1]));
      const leftMl = Math.round(Number(made[2]));
      if (!(madeMl > 0)) return { error: "amount must be more than 0 ml" };
      if (leftMl >= madeMl) return { error: `nothing drunk: ${leftMl} left of ${madeMl}` };
      const typed = canonical((made[3] || "").replace(/\s+/g, " ").trim(), known);
      const formula = typed || lastFormula || null;
      return { type: "feed", typed,
        data: { bottles: [{ kind: "formula", ml: madeMl - leftMl, formula }], made_ml: madeMl, leftover_ml: leftMl } };
    }
    const m = FEED_RE.exec(text);
    if (!m) return { error: `unreadable entry: ${text}` };
    const ml = Math.round(Number(m[1]));
    if (!Number.isFinite(ml) || ml <= 0) return { error: "amount must be more than 0 ml" };
    const typed = canonical((m[2] || "").replace(/\s+/g, " ").trim(), known);
    const formula = typed || lastFormula || null;
    return { type: "feed", data: { bottles: [{ kind: "formula", ml, formula }] }, typed };
  }

  function blankRow(line, text) {
    return { line, kind: "ignore", date: null, hhmm: null, type: null, data: null, note: "",
      time: null, end: null, text, error: null };
  }

  /* parse(text, opts) → {rows, counts, days}.
     opts: now (Date), born ("YYYY-MM-DD" | null), lastFormula (string | null),
     isoLocal (Date → the §3.2 iso string). A formula typed on one line carries to the lines
     below it, the way a slip reads — the owner writes the brand once when it changes. A row's
     `end` is set only for a sleep (its range's end); every other entry is a moment. */
  function parse(text, opts) {
    const o = opts || {};
    const now = o.now instanceof Date ? o.now : new Date();
    const isoLocal = typeof o.isoLocal === "function" ? o.isoLocal : isoLocalFallback;
    const born = typeof o.born === "string" && o.born ? o.born : null;
    const today = localDateOf(now);
    const latest = now.getTime() + 10 * MIN;
    const ctx = { today, month: now.getMonth() + 1, date: null };
    let lastFormula = typeof o.lastFormula === "string" && o.lastFormula ? o.lastFormula : null;
    const known = Array.isArray(o.formulas) ? o.formulas.slice() : [];
    if (lastFormula) known.push(lastFormula);
    const rows = [];
    const counts = { feeds: 0, wet: 0, dirty: 0, both: 0, tummy: 0, sun: 0, sleep: 0, growth: 0,
      spitups: 0, notes: 0, errors: 0, entries: 0 };
    const days = new Set();
    const lines = String(text == null ? "" : text).split(/\r?\n/);

    lines.forEach((raw, i) => {
      const row = blankRow(i + 1, raw);
      rows.push(row);
      const hash = raw.indexOf("#");
      const body = (hash < 0 ? raw : raw.slice(0, hash)).trim();
      const note = hash < 0 ? "" : raw.slice(hash + 1).trim();
      if (!body) return;   // blank, or a comment line

      const fail = (why) => { row.kind = "error"; row.error = why; counts.errors += 1; };

      // A header sets the date for everything below it; a bad one unsets it, so the lines below
      // complain too rather than land on the previous day unnoticed.
      const header = parseHeader(body, ctx);
      if (header) {
        row.kind = "header";
        if (header.error) { ctx.date = null; fail(header.error); return; }
        ctx.month = header.month;
        if (born && header.date < born) {
          ctx.date = null;
          fail(`${header.date} is before the child's birth (${born})`);
          return;
        }
        ctx.date = header.date;
        row.date = header.date;
        return;
      }

      row.kind = "entry";
      row.note = note;
      row.date = ctx.date;
      const t = parseTime(body);
      if (t.error) { fail(t.error); return; }
      row.hhmm = t.hhmm;
      if (!ctx.date) { fail("no date above this line"); return; }
      let rest = t.rest;
      let span = null;
      const sep = RANGE_RE.exec(rest);
      if (sep) {
        const e = parseTime(rest.slice(sep[0].length));
        if (e.error) { fail("unreadable end time"); return; }
        span = rangeMinutes(t, e);
        if (span == null) { fail("the end is the same as the start"); return; }
        rest = e.rest;
      }
      // A time and only a note is a note entry of its own ("0900 # 打疫苗").
      const what = !rest && !span && note ? { type: "note", data: {} } : parseWhat(rest, lastFormula, known);
      if (what.error) { fail(what.error); return; }
      if (span != null && !what.range) { fail("a time range is only for sleep, tummy time and sun time"); return; }
      if (what.range === "end" && span == null) { fail("a sleep needs a start and an end, e.g. 2200-0130 sleep"); return; }
      if (what.range === "minutes" && span != null) {
        if (what.data.minutes != null) { fail("give the minutes or a time range, not both"); return; }
        what.data.minutes = span;
      }
      const d = new Date(Number(ctx.date.slice(0, 4)), Number(ctx.date.slice(5, 7)) - 1,
        Number(ctx.date.slice(8, 10)), Number(t.hhmm.slice(0, 2)), Number(t.hhmm.slice(3, 5)));
      if (d.getTime() > latest) { fail("later than now"); return; }
      let end = null;
      if (what.range === "end") {
        // Built from the calendar fields, not +ms, so a range across a DST change keeps its clock.
        end = new Date(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes() + span);
        if (end.getTime() > latest) { fail("ends later than now"); return; }
      }
      row.type = what.type;
      row.data = what.data;
      row.time = isoLocal(d);
      row.end = end ? isoLocal(end) : null;
      if (what.type === "feed") {
        counts.feeds += 1;
        if (what.typed) { lastFormula = what.typed; if (!known.includes(what.typed)) known.push(what.typed); }
      } else if (what.type === "diaper") {
        if (what.data.wet && what.data.dirty) counts.both += 1;
        else if (what.data.wet) counts.wet += 1;
        else counts.dirty += 1;
      } else if (what.type === "tummy") counts[what.data.activity === "sun" ? "sun" : "tummy"] += 1;
      else if (what.type === "note") counts.notes += 1;
      else if (what.type === "spitup") counts.spitups += 1;
      else counts[what.type] += 1;
      counts.entries += 1;
      days.add(ctx.date);
    });
    return { rows, counts, days: Array.from(days).sort() };
  }

  // "22 ml" / "0.75 oz", the same rounding Core.fmtAmount uses so the preview and the day sheet
  // agree on what a quarter ounce is.
  function fmtAmount(ml, unit) {
    if (unit === "oz") {
      const q = Math.round((ml / OZ_ML) * 4) / 4;
      return `${q === 0 && ml > 0 ? Math.round((ml / OZ_ML) * 100) / 100 : q} oz`;
    }
    return `${Math.round(ml)} ml`;
  }

  // One line of preview text for a row: what will be saved, or the date for a header, else "".
  // The page uses Core.describe for every type but the feed (which names its formula here).
  function describe(row, unit) {
    if (!row) return "";
    if (row.kind === "header") return row.date || "";
    if (row.kind !== "entry" || !row.data) return "";
    const d = row.data;
    if (row.type === "feed") {
      let ml = 0, formula = null;
      for (const b of d.bottles || []) { ml += Number(b.ml) || 0; if (b.formula && !formula) formula = b.formula; }
      // Made and leftover stay ml, the bottle's own scale, as on the phone.
      const made = d.made_ml != null ? ` · made ${Math.round(d.made_ml)} ml, left ${Math.round(d.leftover_ml || 0)} ml` : "";
      return `${fmtAmount(ml, unit)} formula${formula ? ` · ${formula}` : ""}${made}`;
    }
    if (row.type === "diaper") {
      const text = d.wet && d.dirty ? "Wet + dirty" : d.wet ? "Wet" : d.dirty ? "Dirty" : "Diaper";
      return d.washed ? `${text} · bottom washed` : text;
    }
    if (row.type === "tummy") {
      const name = d.activity === "sun" ? "Sun time" : "Tummy time";
      return d.minutes != null ? `${name} ${d.minutes} min` : name;
    }
    if (row.type === "sleep") {
      const mins = Math.round((Date.parse(row.end) - Date.parse(row.time)) / MIN);
      return `Sleep ${Math.floor(mins / 60)}h ${pad(mins % 60)}m`;
    }
    if (row.type === "growth") {
      const parts = [];
      if (d.weight_g != null) parts.push(`Weight ${d.weight_g / 1000} kg`);
      if (d.length_cm != null) parts.push(`Length ${d.length_cm} cm`);
      if (d.head_cm != null) parts.push(`Head ${d.head_cm} cm`);
      return parts.join(" · ");
    }
    if (row.type === "note") return "Note";
    if (row.type === "spitup") return d.ml != null ? `Spit-up ~${fmtAmount(d.ml, unit)}` : "Spit-up";
    return "";
  }

  return { parse, describe, parseHeader, parseTime, parseWhat, parseGrowth, checkGrowth, fmtAmount };
})();

if (typeof module !== "undefined") module.exports = Bulk;
