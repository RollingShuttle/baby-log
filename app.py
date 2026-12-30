"""
app.py — the local web server.

Serves the PC front end and its JSON API at http://127.0.0.1:8766 (SPEC.md §6.1). The journal in
the OneDrive app folder (store.py) is the only thing written to on a request; `Baby Log.xlsx` and
the day sheets in Yisen File are regenerated from it by rollup.py in a background thread — at
startup, 20 s after any API write, and whenever a 60 s scan finds a file the last rollup did not
see, because the phones' entries arrive through the OneDrive client with no API call at all.

The app is a factory (create_app) so the tests can inject a temp journal, a temp output folder and
a temp data folder, and switch the background threads off. launch.py calls create_app(config)
with the config path alone and reads STATIC_DIR for the tray icon.

Every rebuild — startup, the post-write timer, the scan and the Rebuild button — goes through
Rollup.run and its build lock, so two builds never write the same workbook at once.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import os
import shutil
import subprocess
import sys
import threading
import time as _time
from datetime import datetime
from pathlib import Path

import yaml
from flask import Flask, Response, jsonify, request, send_from_directory

import bundle
import rollup as rollup_mod
import store as store_mod

VERSION = "1.0.0"

log = logging.getLogger("baby_log")

# The journal index kept between runs, in the local data folder (store.Journal cache_path).
INDEX_CACHE = "journal-index.json"

# What this computer signs its entries with (config.yaml `device`). "pc" is the first PC, whose
# config predates the key; setup_machine.py gives every other computer "pc-" and 4 hex, so two
# computers on one journal can tell each other's changes from their own.
DEVICE_RE = re.compile(r"pc(-[0-9a-f]{4})?")


def _resource_dir():
    """Where the bundled read-only files live. Packaged, PyInstaller unpacks them to a temp
    folder and points sys._MEIPASS at it; from source they sit beside this file."""
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) if base else Path(__file__).resolve().parent


STATIC_DIR = _resource_dir() / "static"
CORE_JS = _resource_dir() / "docs" / "core.js"
I18N_JSON = _resource_dir() / "i18n" / "strings.json"
# The git checkout the app was built from: the exe sits in it; from source, this file does.
REPO_DIR = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parent)


def _git(*args, timeout=60):
    """(ok, output) of one git command in the checkout, with no console window flashing."""
    flags = 0x08000000 if os.name == "nt" else 0   # CREATE_NO_WINDOW
    try:
        done = subprocess.run(["git", *args], cwd=str(REPO_DIR), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout, creationflags=flags)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return done.returncode == 0, (done.stdout + done.stderr).strip()


def update_status():
    """How far this checkout is behind GitHub's main, for the Settings card. Fetches; never pulls."""
    if not (REPO_DIR / ".git").exists():
        return {"ok": False, "error": "this copy is not a git checkout"}
    ok, out = _git("fetch", "--quiet", "origin", "main")
    if not ok:
        return {"ok": False, "error": out[-200:] or "git fetch failed"}
    ok, behind = _git("rev-list", "--count", "HEAD..origin/main")
    if not ok:
        return {"ok": False, "error": behind[-200:]}
    n = int(behind) if behind.strip().isdigit() else 0
    _, current = _git("log", "-1", "--format=%cd", "--date=format:%Y-%m-%d %H:%M", "HEAD")
    latest = _git("log", "-1", "--format=%s", "origin/main")[1][:120] if n else ""
    return {"ok": True, "behind": n, "current": current, "latest": latest, "stale": _app_is_stale()}


def _app_is_stale():
    """The running exe is older than the code in the checkout it sits in. On the PC the code is
    written on nothing is ever behind GitHub, so without this Update now never offered the
    rebuild (bundle.py). Run from source, the code is always the running one."""
    if not getattr(sys, "frozen", False):
        return False
    try:
        return bundle.is_stale(Path(sys.executable), REPO_DIR)
    except OSError:
        return False


def _spawn_updater():
    """Start tools/update.py --relaunch in its own console and return at once. It closes this
    app (which holds its own exe open), rebuilds it and opens it again; its window stays open
    only when something failed."""
    python = shutil.which("python") or shutil.which("py")
    if not python:
        return False, "Python is not on PATH"
    script = REPO_DIR / "tools" / "update.py"
    if not script.exists():
        return False, f"{script} is missing"
    flags = 0x00000010 if os.name == "nt" else 0   # CREATE_NEW_CONSOLE
    try:
        # Without this app's PyInstaller variables (bundle.fresh_env), or the exe it rebuilds and
        # reopens would run from this copy's unpacked folder and serve the old page.
        subprocess.Popen([python, str(script), "--relaunch"], cwd=str(REPO_DIR), creationflags=flags,
                         env=bundle.fresh_env())
    except OSError as e:
        return False, str(e)
    return True, ""

# The one settings shape every device has (§6.1). The phone adds `device`; the PC does not.
SETTINGS_DEFAULTS = {
    "label": "", "units": "ml", "made_units": "ml", "step_ml": None, "quick_mode": "range",
    "quick_custom": [],
    "quick_from": 50, "quick_to": 100, "quick_step": 10,
    "night_from": "21:00", "night_to": "07:00", "child_id": None,
    # The PC page's language, kept here rather than only in the browser so a new window, another
    # browser or a cleared cache still opens in it. Chinese unless the owner picks English.
    "lang": "zh-Hans",
}

# The rhythm of the background rollup (§6.1). The scan is what picks up the phones' files.
SCAN_INTERVAL_S = 60.0

# The only fields a client may send for an event; everything else is stamped here. A bulk
# body never names an event_id: it is for new entries, and a revision would look like a
# duplicate of itself to the minute check.
EVENT_FIELDS = {"event_id", "child_id", "type", "time", "end", "data", "note", "logged_by"}
BULK_FIELDS = EVENT_FIELDS - {"event_id"}
BULK_MAX = 2000
CHILD_FIELDS = {"child_id", "name", "born", "born_time", "sex", "birth_weight_g", "targets"}


def _load_cfg(config_path):
    with open(config_path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class _ApiError(Exception):
    """A refusal with its HTTP status, raised by the shared write path so the single route can
    answer with it and the bulk route can file it under the event's index instead."""

    def __init__(self, msg, code=400):
        super().__init__(str(msg))
        self.code = code


def _now_local():
    return datetime.now().astimezone()


def _today():
    return _now_local().strftime("%Y-%m-%d")


def _date_arg(value, default=None):
    """A `YYYY-MM-DD` query argument, or ValueError."""
    if value in (None, ""):
        if default is None:
            raise ValueError("a date is required")
        return default
    if not isinstance(value, str) or not store_mod.DATE_RE.match(value):
        raise ValueError(f"date must be YYYY-MM-DD, got {value!r}")
    datetime.strptime(value, "%Y-%m-%d")
    return value


# -- settings ---------------------------------------------------------------------------------

def validate_settings(patch):
    """The listed keys only, each with its shape; ValueError names the first bad one."""
    if not isinstance(patch, dict):
        raise ValueError("settings must be an object")
    for k, v in patch.items():
        if k not in SETTINGS_DEFAULTS:
            raise ValueError(f"unknown setting {k!r}")
        if k == "label" and not isinstance(v, str):
            raise ValueError("label must be a string")
        if k == "units" and v not in ("ml", "oz"):
            raise ValueError("units must be ml or oz")
        # The Made amount alone may be typed in oz (a formula machine counts in oz); it is
        # still stored as whole ml, and the leftover and the amount drunk stay in `units`.
        if k == "made_units" and v not in ("ml", "oz"):
            raise ValueError("made_units must be ml or oz")
        if k == "lang" and v not in ("zh-Hans", "en"):
            raise ValueError("lang must be zh-Hans or en")
        if k == "step_ml" and v is not None and (not _is_number(v) or v <= 0):
            raise ValueError("step_ml must be null or a number > 0")
        if k == "quick_mode" and v not in ("recent", "range", "custom"):
            raise ValueError("quick_mode must be recent, range or custom")
        if k == "quick_custom" and (not isinstance(v, list)
                                    or any(not _is_number(x) or x <= 0 for x in v)):
            raise ValueError("quick_custom must be a list of numbers > 0")
        # The range bounds may be null (the chips then fall back to nothing, Core.quickRange
        # returns []) and zero is allowed so a half-typed field never gets refused mid-edit.
        if k in ("quick_from", "quick_to", "quick_step") and v is not None and (
                not _is_number(v) or v < 0):
            raise ValueError(f"{k} must be null or a number >= 0")
        if k in ("night_from", "night_to"):
            if not isinstance(v, str) or not store_mod.HHMM_RE.match(v):
                raise ValueError(f"{k} must be HH:MM")
            datetime.strptime(v, "%H:%M")
        if k == "child_id" and v is not None and (not isinstance(v, str) or not v):
            raise ValueError("child_id must be null or a string")
    return patch


class Settings:
    """`data/settings.json`: read on every access (the file is tiny, and a hand edit while the
    app runs should win), written through a temp file like everything else."""

    def __init__(self, path):
        self.path = Path(path)

    def read(self):
        out = dict(SETTINGS_DEFAULTS)
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        if isinstance(saved, dict):
            out.update({k: v for k, v in saved.items() if k in SETTINGS_DEFAULTS})
        return out

    def update(self, patch):
        merged = self.read()
        merged.update(validate_settings(patch))
        store_mod._atomic_write_json(self.path, merged)
        return merged


# -- the background rollup --------------------------------------------------------------------

class Rollup:
    """One debounced worker for every reason the workbook is rebuilt. Nothing here raises: a
    failed rebuild is logged and tried again on the next trigger, because a request must never
    fail over a file that is merely a convenience copy of the journal."""

    def __init__(self, journal, output_folder, backup_dir, keep, delay_s):
        self.journal = journal
        self.output_folder = Path(output_folder)
        self.backup_dir = Path(backup_dir)
        self.keep = keep
        self.delay_s = delay_s
        self.enabled = delay_s is not None
        self.rollup_at = None
        # The journal's fingerprint as the last build saw it — not its newest created_at: a
        # phone's queued upload lands with an older created_at than the last PC write and
        # would never have counted as "newer".
        self.seen = None
        self._build_lock = threading.Lock()
        self._timer_lock = threading.Lock()
        self._timer = None

    def start(self):
        if not self.enabled:
            return
        threading.Thread(target=self.run, name="rollup-startup", daemon=True).start()
        threading.Thread(target=self._scan_forever, name="rollup-scan", daemon=True).start()

    def run(self, *, raise_errors=False):
        """Rebuild now, on this thread, one build at a time. Returns the summary, or None when
        the build was skipped or failed. The Rebuild button passes raise_errors so the person
        who clicked it sees the reason (Excel has the file, the disk is full); the background
        callers get a log line instead."""
        with self._build_lock:
            try:
                if not raise_errors and rollup_mod.is_locked(self.output_folder):
                    log.warning("rollup skipped: %s is open in Excel", rollup_mod.WORKBOOK)
                    return None
                # Captured before the build, so a file that lands during it is not masked.
                seen = self.journal.fingerprint()
                summary = rollup_mod.build(self.journal, self.output_folder, self.backup_dir,
                                           self.keep)
                self.rollup_at = store_mod.now_iso()
                self.seen = seen
                return summary
            except Exception as e:                    # noqa: BLE001 — logged, never raised
                if raise_errors:
                    raise
                log.warning("rollup failed: %s: %s", type(e).__name__, e)
                return None

    def schedule(self):
        """After an API write: one rebuild `delay_s` from the *last* write, not one per write."""
        if not self.enabled:
            return
        with self._timer_lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self.delay_s, self.run)
            self._timer.daemon = True
            self._timer.start()

    def scan_once(self):
        """Rebuild when the journal holds a file the last rollup did not see — the phones'
        entries arrive through OneDrive with no API call. True when a rebuild ran."""
        try:
            now = self.journal.fingerprint()
            if now[0] and now != self.seen:
                return self.run() is not None
        except Exception as e:                        # noqa: BLE001
            log.warning("rollup scan failed: %s: %s", type(e).__name__, e)
        return False

    def _scan_forever(self):
        while True:
            _time.sleep(SCAN_INTERVAL_S)
            self.scan_once()


# -- the app -----------------------------------------------------------------------------------

def _needs_check(rec):
    """A note flagged for correction: it opens with `Check: ` or carries a ` — Check: ` segment
    (the paper import's join of a row's own note and the transcriber's question)."""
    note = str(rec.get("note") or "")
    return note.startswith("Check: ") or " — Check: " in note


def create_app(config_path="config.yaml", *, app_folder=None, output_folder=None, data_dir=None,
               rollup_delay_s=20):
    cfg = _load_cfg(config_path)
    paths = cfg.get("paths") or {}
    device = cfg.get("device") or "pc"
    if not isinstance(device, str) or not DEVICE_RE.fullmatch(device):
        raise RuntimeError(f'config.yaml device must be "pc" or "pc-" and 4 hex characters, '
                           f'got {device!r}')

    out_dir = output_folder or os.environ.get("BABY_LOG_OUTPUT_FOLDER") or paths.get("output_folder")
    if not out_dir:
        raise RuntimeError("no output folder configured")
    out_dir = Path(out_dir)
    if data_dir is not None:
        data_dir = Path(data_dir)
        backup_dir = data_dir / "backups"
    else:
        data_dir = Path(paths.get("local_data") or "./data")
        backup_dir = Path(paths.get("backups") or data_dir / "backups")
    keep = int(paths.get("backup_keep", 30))
    data_dir.mkdir(parents=True, exist_ok=True)
    # The index is kept between runs beside settings.json, so a start reads only the files that
    # arrived since the last run instead of the whole iCloud folder (store.Journal).
    journal = store_mod.Journal(store_mod.resolve_root(cfg, app_folder),
                                cache_path=data_dir / INDEX_CACHE).ensure()
    settings = Settings(data_dir / "settings.json")
    rollup = Rollup(journal, out_dir, backup_dir, keep, rollup_delay_s)

    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0        # dev: always serve fresh static files
    app.json.sort_keys = False
    app.config["journal"] = journal
    app.config["rollup"] = rollup
    app.config["lifecycle"] = {"last": _time.monotonic(), "closing": None, "opened": 0.0}

    def _err(msg, code=400):
        return jsonify({"ok": False, "error": str(msg)}), code

    def _body():
        body = request.get_json(silent=True)
        if body is None and not request.data:
            return {}
        if not isinstance(body, dict):
            raise ValueError("expected a JSON object")
        return body

    def _label():
        return settings.read().get("label") or ""

    def _current_child():
        """The device's chosen child when it is live, else the oldest live child (§3.3)."""
        kids = journal.children()
        chosen = settings.read().get("child_id")
        for k in kids:
            if k["child_id"] == chosen:
                return k
        return kids[0] if kids else None

    def _events_for(child):
        """Live events, narrowed to one child when there is more than one."""
        evs = journal.events()
        if child is None or len(journal.children()) < 2:
            return evs
        return [e for e in evs if e.get("child_id") == child["child_id"]]

    @app.errorhandler(404)
    def _not_found(e):
        if request.path.startswith("/api/"):
            return _err(f"no such route {request.path}", 404)
        return e

    # -- the page ------------------------------------------------------------
    @app.get("/")
    def index():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/core.js")
    def core_js():
        """The shared logic, straight from docs/ so the PC and the phone run the same bytes."""
        resp = send_from_directory(CORE_JS.parent, CORE_JS.name, mimetype="text/javascript")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.get("/i18n/strings.json")
    def i18n_json():
        """The English/Chinese table static/i18n.js translates the page with."""
        resp = send_from_directory(I18N_JSON.parent, I18N_JSON.name, mimetype="application/json")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    # -- updating this PC ----------------------------------------------------
    @app.get("/api/update/check")
    def api_update_check():
        return jsonify(update_status())

    @app.post("/api/update/run")
    def api_update_run():
        ok, why = _spawn_updater()
        if not ok:
            return _err(why, 500)
        return jsonify({"ok": True})

    # -- config and settings -------------------------------------------------
    @app.get("/api/config")
    def api_config():
        return jsonify({"ok": True, "child": _current_child(), "children": journal.children(),
                        "settings": settings.read(), "version": VERSION,
                        "app_folder": str(journal.root), "output_folder": str(out_dir),
                        "label": _label(), "device": device})

    @app.get("/api/settings")
    def api_settings():
        return jsonify({"ok": True, "settings": settings.read()})

    @app.post("/api/settings")
    def api_update_settings():
        try:
            merged = settings.update(_body())
        except ValueError as e:
            return _err(e, 400)
        return jsonify({"ok": True, "settings": merged})

    # -- the now panel -------------------------------------------------------
    @app.get("/api/now")
    def api_now():
        now = _now_local()
        child = _current_child()
        evs = _events_for(child)
        last_feed = rollup_mod.last_of(evs, "feed", now)
        gap = rollup_mod.feed_gap_ms(evs, now)
        return jsonify({
            "ok": True, "now": store_mod.iso_local(now),
            "last_feed": last_feed,
            "last_diaper": rollup_mod.last_of(evs, "diaper", now),
            "running": [e for e in evs if rollup_mod.is_running(e)],
            "today": rollup_mod.totals(evs, now.strftime("%Y-%m-%d"), now),
            "usual_gap_s": None if gap is None else int(round(gap / 1000)),
            "next_feed_at": rollup_mod.next_feed_at(evs, now),
            "targets": (child or {}).get("targets") or dict(store_mod.CHILD_TARGETS),
        })

    # -- reading events ------------------------------------------------------
    @app.get("/api/day")
    def api_day():
        try:
            date = _date_arg(request.args.get("date"), _today())
        except ValueError as e:
            return _err(e, 400)
        now = _now_local()
        evs = journal.events()
        dates = {str(e.get("time", ""))[:10] for e in evs}
        return jsonify({"ok": True, "date": date,
                        "events": [e for e in evs if str(e.get("time", ""))[:10] == date],
                        "totals": rollup_mod.totals(evs, date, now),
                        "has_prev": any(d < date for d in dates),
                        "has_next": any(d > date for d in dates)})

    @app.get("/api/events")
    def api_events():
        try:
            d1 = _date_arg(request.args.get("from"))
            d2 = _date_arg(request.args.get("to"), d1)
        except ValueError as e:
            return _err(e, 400)
        if d2 < d1:
            return _err(f"to {d2} is before from {d1}", 400)
        return jsonify({"ok": True, "events": journal.events_between(d1, d2)})

    @app.get("/api/event/<event_id>")
    def api_event(event_id):
        rec = journal.event(event_id)
        if rec is None:
            return _err(f"no such event {event_id}", 404)
        return jsonify({"ok": True, "event": rec, "history": journal.history(event_id)})

    @app.get("/api/deleted")
    def api_deleted():
        return jsonify({"ok": True, "events": journal.deleted()})

    @app.get("/api/needs-check")
    def api_needs_check():
        # The paper import joins a row's own note and its question as "note — Check: …" (§10),
        # so the marker may follow a " — " rather than open the note.
        return jsonify({"ok": True, "events": [e for e in journal.events() if _needs_check(e)]})

    # -- writing events ------------------------------------------------------
    def _write_from_body(body, fields=EVENT_FIELDS):
        """One client body to one journal file. The client owns the entry's own fields;
        everything about *who wrote this file* is stamped here. Raises _ApiError."""
        if not isinstance(body, dict):
            raise _ApiError("expected a JSON object")
        unknown = set(body) - fields
        if unknown:
            raise _ApiError(f"unknown field {sorted(unknown)[0]!r}")

        event_id = body.get("event_id")
        label = _label()
        if event_id is not None:
            if not isinstance(event_id, str) or journal.event(event_id) is None:
                raise _ApiError(f"no such event {event_id}", 404)
            edited_by = label
        else:
            edited_by = None

        child_id = body.get("child_id")
        if child_id is None:
            if event_id is not None:
                child_id = journal.event(event_id).get("child_id")
            else:
                child = _current_child()
                if child is None:
                    raise _ApiError("no child")
                child_id = child["child_id"]
        elif not isinstance(child_id, str) or journal.child(child_id) is None:
            raise _ApiError(f"no such child {child_id}")

        logged_by = body.get("logged_by")
        if logged_by is None and event_id is None:
            logged_by = label

        try:
            return journal.write_event(
                child_id=child_id, type=body.get("type"), time=body.get("time"),
                end=body.get("end"), data=body.get("data"), note=body.get("note") or "",
                logged_by=logged_by, device=device, entered_from="pc", edited_by=edited_by,
                event_id=event_id)
        except FileExistsError as e:
            raise _ApiError(e, 409) from None
        except KeyError as e:
            raise _ApiError(e.args[0] if e.args else e, 404) from None
        except ValueError as e:
            raise _ApiError(e, 400) from None

    @app.post("/api/event")
    def api_write_event():
        """New event, or a revision when `event_id` names one on file."""
        try:
            rec = _write_from_body(_body())
        except ValueError as e:
            return _err(e, 400)
        except _ApiError as e:
            return _err(e, e.code)
        rollup.schedule()
        return jsonify({"ok": True, "event": rec}), 201

    @app.post("/api/events/bulk")
    def api_write_events_bulk():
        """A month of paper slips in one request (the Catch up screen's bulk panel). Each event
        goes through the same path as POST /api/event; a bad one is reported under its index
        and the rest are still written, because re-typing 20 lines over one typo is the thing
        this route exists to avoid. With `skip_duplicates` (the default) an entry whose type and
        minute match a live event — on file, or earlier in this same request — is skipped, so
        pasting the same page twice adds nothing."""
        try:
            body = _body()
        except ValueError as e:
            return _err(e, 400)
        events = body.get("events")
        if not isinstance(events, list):
            return _err("events must be a list", 400)
        if len(events) > BULK_MAX:
            return _err(f"at most {BULK_MAX} events per request, got {len(events)}", 400)
        skip_dups = body.get("skip_duplicates", True)
        if not isinstance(skip_dups, bool):
            return _err("skip_duplicates must be true or false", 400)
        unknown = set(body) - {"events", "skip_duplicates"}
        if unknown:
            return _err(f"unknown field {sorted(unknown)[0]!r}", 400)
        child = _current_child()
        if child is None:
            return _err("no child", 400)

        # One read of the journal, then a set: 2000 lookups against events() would rescan.
        # The key carries the child so a twin's entry at the same minute is not a duplicate.
        seen = {(e.get("child_id"), e.get("type"), str(e.get("time", ""))[:16])
                for e in journal.events()}
        written, skipped, errors, ids = 0, [], [], []
        for i, ev in enumerate(events):
            key = None
            if isinstance(ev, dict) and isinstance(ev.get("type"), str)                     and isinstance(ev.get("time"), str):
                key = (ev.get("child_id") or child["child_id"], ev["type"], ev["time"][:16])
                if skip_dups and key in seen:
                    skipped.append({"index": i, "reason":
                                    f"a {ev['type']} at {ev['time'][:16]} is already on file"})
                    continue
            try:
                rec = _write_from_body(ev, BULK_FIELDS)
            except _ApiError as e:
                errors.append({"index": i, "error": str(e)})
                continue
            written += 1
            ids.append(rec["event_id"])
            if key is not None:
                seen.add(key)
        if written:
            rollup.schedule()
        return jsonify({"ok": True, "written": written, "skipped": skipped, "errors": errors,
                        "event_ids": ids}), 201

    @app.delete("/api/event/<event_id>")
    def api_delete_event(event_id):
        current = journal.event(event_id)
        if current is None:
            return _err(f"no such event {event_id}", 404)
        if current.get("deleted"):
            return _err(f"{event_id} is already deleted", 409)
        try:
            reason = _body().get("reason")
            rec = journal.delete_event(event_id, reason, device=device, edited_by=_label())
        except ValueError as e:
            return _err(e, 400)
        rollup.schedule()
        return jsonify({"ok": True, "event": rec})

    @app.post("/api/event/<event_id>/restore")
    def api_restore_event(event_id):
        current = journal.event(event_id)
        if current is None:
            return _err(f"no such event {event_id}", 404)
        if not current.get("deleted"):
            return _err(f"{event_id} is not deleted", 409)
        try:
            rec = journal.restore_event(event_id, device=device, edited_by=_label())
        except ValueError as e:
            return _err(e, 400)
        rollup.schedule()
        return jsonify({"ok": True, "event": rec})

    # -- children ------------------------------------------------------------
    @app.get("/api/children")
    def api_children():
        return jsonify({"ok": True, "children": journal.children()})

    @app.post("/api/children")
    def api_write_child():
        try:
            body = _body()
        except ValueError as e:
            return _err(e, 400)
        unknown = set(body) - CHILD_FIELDS
        if unknown:
            return _err(f"unknown field {sorted(unknown)[0]!r}", 400)
        child_id = body.get("child_id")
        held = journal.child(child_id) if child_id is not None else None
        if child_id is not None and held is None:
            return _err(f"no such child {child_id}", 404)
        # A revision keeps whatever the form did not send, so a targets-only edit cannot
        # blank the name.
        fields = {k: held.get(k) for k in ("name", "born", "born_time", "sex", "birth_weight_g",
                                           "targets")} if held else {}
        fields.update({k: v for k, v in body.items() if k != "child_id"})
        try:
            rec = journal.write_child(child_id=child_id, device=device, **fields)
        except TypeError as e:
            return _err(e, 400)
        except KeyError as e:
            return _err(e.args[0] if e.args else e, 404)
        except ValueError as e:
            return _err(e, 400)
        rollup.schedule()
        return jsonify({"ok": True, "child": rec}), 201

    @app.post("/api/sync")
    def api_sync():
        """The PC's Sync now. The PC never calls Graph (the OneDrive client brings the phones'
        files down); this re-reads the folder at once instead of waiting for the 60 s scan,
        and rebuilds the workbook when anything arrived."""
        before = journal.indexed_count()
        journal.load(force=True)          # past the few-seconds read cache: the point of the button
        files, indexed, _newest = journal.fingerprint()
        rebuilt = rollup.scan_once()
        return jsonify({"ok": True, "new": max(0, indexed - before), "files": files,
                        "events": len(journal.events()), "rebuilt": rebuilt})

    # -- the readable files --------------------------------------------------
    @app.post("/api/rollup")
    def api_rollup():
        """The Rebuild button. Through the worker, not rollup_mod.build directly: a click 20 s
        after a write used to race the timer's build on the same file, and on Windows the
        second os.replace fails against the first's open backup copy."""
        try:
            summary = rollup.run(raise_errors=True)
        except RuntimeError as e:
            return _err(e, 409)
        except Exception as e:                        # noqa: BLE001 — surface the real reason
            return _err(f"{type(e).__name__}: {e}", 500)
        return jsonify({"ok": True, "path": summary["path"], "summary": summary})

    @app.post("/api/daysheet/<date>")
    def api_daysheet(date):
        try:
            date = _date_arg(date)
            path = rollup_mod.write_day_sheet(journal, out_dir, date, settings.read(),
                                              child=_current_child())
        except ValueError as e:
            return _err(e, 400)
        except RuntimeError as e:
            return _err(e, 409)
        except OSError as e:
            return _err(f"{type(e).__name__}: {e}", 500)
        return jsonify({"ok": True, "path": str(path)})

    @app.get("/print/day/<date>")
    def print_day(date):
        try:
            date = _date_arg(date)
        except ValueError as e:
            return Response(str(e), status=400, mimetype="text/plain")
        html = rollup_mod.day_sheet_html(_current_child(), journal.events(), date, settings.read())
        return Response(html, mimetype="text/html")

    @app.get("/print/range")
    def print_range():
        try:
            d2 = _date_arg(request.args.get("to"), _today())
            d1 = _date_arg(request.args.get("from"), d2)
        except ValueError as e:
            return Response(str(e), status=400, mimetype="text/plain")
        if d2 < d1:
            return Response(f"to {d2} is before from {d1}", status=400, mimetype="text/plain")
        rows = rollup_mod.daily_rows(journal.events(), d1, d2, _now_local())
        return Response(rollup_mod.range_html(_current_child(), rows, d1, d2, settings.read()),
                        mimetype="text/html")

    # -- status --------------------------------------------------------------
    @app.get("/api/health")
    def api_health():
        stats = journal.stats()
        return jsonify({"ok": True, "journal": stats, "newest_file_at": stats.get("newest_at"),
                        "rollup_at": rollup.rollup_at, "version": VERSION})

    # -- lifecycle -----------------------------------------------------------
    # launch.py attaches its own /api/heartbeat, /api/goodbye and /api/window (endpoints
    # `_heartbeat`, `_goodbye`, `_window`) after create_app returns, and Flask answers with the
    # rule registered first — these. So each one hands over to the launcher's function when it
    # exists, and merely keeps a note otherwise, so `python app.py` answers the page too.
    def _delegate(endpoint, fallback):
        other = app.view_functions.get(endpoint)
        return other() if other is not None else fallback()

    @app.post("/api/heartbeat")
    def api_heartbeat():
        def note():
            state = app.config["lifecycle"]
            state["last"] = _time.monotonic()
            state["closing"] = None
            return {"ok": True}
        return _delegate("_heartbeat", note)

    @app.post("/api/goodbye")
    def api_goodbye():
        def note():
            app.config["lifecycle"]["closing"] = _time.monotonic()
            return "", 204
        return _delegate("_goodbye", note)

    @app.post("/api/window")
    def api_window():
        def note():
            app.config["lifecycle"]["opened"] = _time.monotonic()
            return "", 204
        return _delegate("_window", note)

    rollup.start()
    return app


def main(argv=None):
    ap = argparse.ArgumentParser(description="Baby Log — local server")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--host", help="override server host")
    ap.add_argument("--port", type=int, help="override server port")
    ap.add_argument("--app-folder", help="journal root (also BABY_LOG_APP_FOLDER)")
    ap.add_argument("--output-folder", help="Yisen File folder (also BABY_LOG_OUTPUT_FOLDER)")
    a = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = _load_cfg(a.config)
    srv = cfg.get("server", {})
    host = a.host or ("0.0.0.0" if srv.get("bind_lan") else srv.get("host", "127.0.0.1"))
    port = a.port or int(srv.get("port", 8766))

    app = create_app(a.config, app_folder=a.app_folder, output_folder=a.output_folder)
    print(f"Baby Log  →  http://{host}:{port}")
    print(f"  journal : {app.config['journal'].root}")
    print(f"  output  : {app.config['rollup'].output_folder}")
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
