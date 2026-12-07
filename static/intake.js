/* The day's milk forecast on Trends ("Milk through the day"): what today's bottles will add up to.

   Rule (6 Dec 2026, chosen by a backtest over the journal's own history; the iPhone's
   AppModel.intakeForecast is the same rule in Swift, tests/fixtures/intake_cases.json holds both):

     after = mean over the past days of (the day's total - curve(day, now))
     due   = mean over the past days of (curve(day, now) - curve(day, last)), at most one typical
             feed, where last is the hour of today's latest feed at or before now (midnight
             before the first)
     today ends near soFar + due + after

   curve() is a day's running total with each feed's milk spread evenly over the gap before it,
   so a past day's feed a minute either side of 'now' moves the forecast a little, not by a whole
   bottle. The old rule — soFar / (the share of a past day's milk usually drunk by now) — divided
   one lumpy number by another: it was further off than the plain average (mean error 105 ml
   against 84) and leapt about 32 ml every quarter hour; this one is off by about 71 ml and
   moves about 4 ml. 'due' is the milk a feed now would bring: a baby behind the usual pace is
   usually just due for a bottle, not drinking less that day.

   Runs in the page (global Intake) and under Node (module.exports) for the tests. */
(function (root) {
  "use strict";

  /** A day's cumulative ml at hour h. pts: [{h, ml}] running totals in hour order, starting at
      {h: 0, ml: 0}; a rise at the same hour as the point before it counts from that hour on. */
  function curve(pts, h) {
    let v = 0;
    for (let i = 1; i < pts.length; i++) {
      const a = pts[i - 1], b = pts[i];
      const rise = b.ml - a.ml;
      if (!(rise > 0)) continue;
      if (b.h > a.h) v += rise * Math.min(1, Math.max(0, (h - a.h) / (b.h - a.h)));
      else if (h >= b.h) v += rise;
    }
    return v;
  }

  /** past: [{total, pts}] for the days before today (days with no bottles are left out here);
      today: {total, feeds: [hour, ...]}; nowH: hours since midnight. Null with no past day. */
  function forecast(past, today, nowH) {
    const days = past.filter((d) => d.total > 0);
    if (!days.length) return null;
    const n = days.length;
    let sum = 0, feeds = 0, after = 0;
    for (const d of days) {
      sum += d.total;
      for (let i = 1; i < d.pts.length; i++) if (d.pts[i].ml > d.pts[i - 1].ml) feeds += 1;
    }
    const fed = today.feeds.filter((h) => h <= nowH);
    const last = fed.length ? Math.max.apply(null, fed) : 0;
    let afterLast = 0;
    for (const d of days) {
      after += d.total - curve(d.pts, nowH);
      afterLast += d.total - curve(d.pts, last);
    }
    after /= n;
    afterLast /= n;
    const feedSize = feeds ? sum / feeds : 0;
    const due = Math.min(Math.max(0, afterLast - after), feedSize);
    return {
      days: n,
      soFar: today.total,
      average: sum / n,
      after,
      due,
      last: fed.length ? last : null,
      total: today.total + due + after,
    };
  }

  const api = { curve, forecast };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Intake = api;
})(typeof window !== "undefined" ? window : globalThis);
