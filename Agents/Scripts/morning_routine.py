#!/usr/bin/env python3
"""
Morning routine for the vault: writes yesterday's log and today's journal.

The script collects every piece of data itself, without AI: sessions, changed notes,
active projects with their end date and open tasks, so there is nothing to make up.
The local model (Ollama) only writes text: each day's log, the review and the summaries.
Focus, dates and audit are computed by the script.
It only writes in Agents/ and Journal/, plus the Inbox/ guardian, and never overwrites.

Conventions it reads (see AGENTS.md):
  Each project is a folder Projects/<Name>/ with an index note <Name>.md whose
  frontmatter may have status (active, paused, done) and end_date (YYYY-MM-DD).
  Tasks are "- [ ] text", optionally with "📅 YYYY-MM-DD" or "due: YYYY-MM-DD"
  and "⏫" or "#urgent" for high priority.

Usage:
    python morning_routine.py                        normal run
    python morning_routine.py --test                 writes nothing, shows what it would do
    python morning_routine.py --no-ai                does not call the model
    python morning_routine.py --test --data          also shows the data sent to the model
    pythonw morning_routine.py --ideas               only opens the ideas window
    python morning_routine.py --similar="text"       the 10 notes closest in meaning to a text
    python morning_routine.py --test --date=2026-12-12   simulate another day
"""

import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

# On Windows, stop git from opening console windows at startup
NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}

VAULT = Path(__file__).resolve().parents[2]
OLLAMA = "http://127.0.0.1:11434"
MODEL = "qwen35-9b-64k"
EMBEDDING_MODEL = "qwen3-embedding:0.6b"
SIMILARITY_THRESHOLD = 0.5      # minimum similarity (0 to 1) for two notes to count as related
MAX_DAYS_BACK = 7               # days without a log that it catches up on, at most
DAYS_BEFORE_ARCHIVE = 7         # older journals, logs and sessions move to Archive/
AUTO_COMMIT = True
END_WARNING_DAYS = 30           # warn about projects ending in fewer days than this
UPCOMING_DAYS = 14              # "Upcoming dates" shows tasks due within this many days
WORK_FOLDERS = ["Projects", "Areas", "Resources", "Memory", "Inbox"]
MAX_NOTE_CHARS = 2500
MAX_DATA_CHARS = 40000

SCRIPTS = VAULT / "Agents" / "Scripts"
LOCAL_CONFIG = SCRIPTS / "config_local.json"     # git-ignored: holds the secret calendar links
STATE = SCRIPTS / ".last_run"
RUN_LOG = SCRIPTS / "routine.log"

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
INACTIVE = {"paused", "done", "archived", "cancelled"}

TEST = "--test" in sys.argv
SHOW_DATA = "--data" in sys.argv
ONLY_IDEAS = "--ideas" in sys.argv
SIMILAR = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--similar=")), None)
NO_AI = "--no-ai" in sys.argv
DATE = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--date=")), None)


def log(msg):
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    print(line)
    if not TEST:
        SCRIPTS.mkdir(parents=True, exist_ok=True)
        with RUN_LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")


def read(p, limit=None):
    try:
        t = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return t if limit is None or len(t) <= limit else t[:limit] + "\n[…cut…]"


def md_notes(folders):
    for c in folders:
        base = VAULT / c
        if base.exists():
            for p in base.rglob("*.md"):
                if ".obsidian" not in p.parts:
                    yield p


def rel(p):
    return p.relative_to(VAULT).as_posix()


def frontmatter(p):
    m = re.match(r"^---\s*\n(.*?)\n---", read(p), flags=re.S)
    data = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line and not line.startswith((" ", "-")):
                k, v = line.split(":", 1)
                data[k.strip().lower()] = v.strip().strip("\"'")
    return data


def to_date(txt):
    try:
        return date.fromisoformat(str(txt).strip()[:10])
    except ValueError:
        return None


def clean(txt):
    """Removes bold and italics so focus lines read cleanly."""
    return re.sub(r"\*+", "", txt).strip()


def local_config():
    try:
        return json.loads(LOCAL_CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def user_name():
    return local_config().get("name", "the user")


def language():
    return local_config().get("language", "English")


def projects():
    res = []
    base = VAULT / "Projects"
    if not base.exists():
        return res
    for folder in sorted(p for p in base.iterdir() if p.is_dir()):
        index = folder / f"{folder.name}.md"
        fm = frontmatter(index) if index.exists() else {}
        res.append({
            "name": folder.name,
            "folder": folder,
            "index": index if index.exists() else None,
            "status": fm.get("status", "active").lower() or "active",
            "end_date": to_date(fm.get("end_date", "")),
        })
    return res


def areas():
    res = []
    base = VAULT / "Areas"
    if not base.exists():
        return res
    for folder in sorted(p for p in base.iterdir() if p.is_dir()):
        index = folder / f"{folder.name}.md"
        fm = frontmatter(index) if index.exists() else {}
        res.append({"name": folder.name, "folder": folder,
                    "index": index if index.exists() else None,
                    "status": "active", "end_date": None, "habit": fm.get("habit", "")})
    return res


def sessions_of_day(d):
    folder = VAULT / "Agents" / "Sessions"
    return sorted(folder.glob(f"{d.isoformat()}*.md")) if folder.exists() else []


def notes_changed_on(d):
    """Notes edited that day on this machine (modification time) or on another one (commits)."""
    res = set()
    for p in md_notes(WORK_FOLDERS):
        try:
            if date.fromtimestamp(p.stat().st_mtime) == d:
                res.add(p)
        except OSError:
            pass
    res |= files_from_commits_on(d)
    return sorted(res)


RE_TASK = re.compile(r"^[>\s]*[-*] \[ \]\s+(.+)$")
RE_DUE = re.compile(r"(?:📅|due:?)\s*(\d{4}-\d{2}-\d{2})", re.I)
RE_URGENT = re.compile(r"⏫|#urgent", re.I)


def open_tasks(owners):
    res = []
    for pr in owners:
        for p in pr["folder"].rglob("*.md"):
            try:
                mtime = p.stat().st_mtime
            except OSError:
                continue
            for line in read(p).splitlines():
                m = RE_TASK.match(line)
                if not m or not m.group(1).strip():
                    continue
                text = m.group(1).strip()
                v = RE_DUE.search(text)
                res.append({
                    "project": pr, "note": p, "text": text, "mtime": mtime,
                    "due": to_date(v.group(1)) if v else None,
                    "urgent": bool(RE_URGENT.search(text)),
                })
    return res


def all_link_targets():
    targets = set()
    for p in md_notes(["."]):
        for m in re.finditer(r"\[\[([^\]|#]+)", read(p)):
            targets.add(Path(m.group(1).strip()).name.lower())
    return targets


def unlinked_notes(since, until):
    targets = all_link_targets()
    res, d = set(), since
    while d <= until:
        for p in notes_changed_on(d):
            is_index = p.stem == p.parent.name
            if not is_index and "[[" not in read(p) and p.stem.lower() not in targets:
                res.add(p)
        d += timedelta(days=1)
    return sorted(res)


def day_focus(tasks, session_pending, today, how_many=3):
    """
    Priority order: overdue or due within 3 days, urgent, left pending by yesterday's
    sessions, project with the nearest end date, most recently touched notes.
    At most 2 tasks from the same project, unless there are no others.
    """
    pending = {clean(t) for _, t in session_pending}
    far = date.max

    def key(t):
        due_soon = t["due"] is not None and (t["due"] - today).days <= 3
        return (
            0 if due_soon else 1,
            t["due"] if due_soon else far,      # a distant due date does not move a task up
            0 if t["urgent"] else 1,
            0 if clean(t["text"]) in pending else 1,
            t["project"]["end_date"] or far,
            -t["mtime"],
        )

    chosen, per_project = [], {}
    for t in sorted(tasks, key=key):
        n = t["project"]["name"]
        if per_project.get(n, 0) >= 2:
            continue
        chosen.append(t)
        per_project[n] = per_project.get(n, 0) + 1
        if len(chosen) == how_many:
            break
    for t in sorted(tasks, key=key):
        if len(chosen) == how_many:
            break
        if t not in chosen:
            chosen.append(t)
    return chosen


def calendar_events(since, until):
    """Events between two dates (both included) from the calendars in config_local.json.
    Returns (events, warning)."""
    sources = local_config().get("calendars", [])
    if not sources:
        return [], None
    try:
        import icalendar
        import recurring_ical_events
    except ImportError:
        return [], "missing libraries: run `pip install icalendar recurring-ical-events`"
    from datetime import time as dtime
    events, failures = [], 0
    for source in sources:
        try:
            if source.startswith("http"):
                with urllib.request.urlopen(source, timeout=30) as r:
                    data = r.read()
            else:
                data = Path(source).read_bytes()
            cal = icalendar.Calendar.from_ical(data)
            for ev in recurring_ical_events.of(cal).between(since, until + timedelta(days=1)):
                start, end = ev.get("DTSTART").dt, (ev.get("DTEND") or ev.get("DTSTART")).dt
                all_day = not isinstance(start, datetime)
                if not all_day:
                    start = start.astimezone().replace(tzinfo=None) if start.tzinfo else start
                    end = end.astimezone().replace(tzinfo=None) if end.tzinfo else end
                else:
                    start, end = datetime.combine(start, dtime()), datetime.combine(end, dtime())
                events.append({"title": str(ev.get("SUMMARY", "(no title)")),
                               "start": start, "end": end, "all_day": all_day})
        except Exception as e:
            failures += 1
            log(f"Could not read a calendar: {type(e).__name__}")
    events.sort(key=lambda e: (e["start"], not e["all_day"]))
    return events, (f"{failures} calendar(s) could not be read" if failures else None)


def events_of_day(events, d):
    start = datetime.combine(d, datetime.min.time())
    end = datetime.combine(d + timedelta(days=1), datetime.min.time())
    return [e for e in events if e["start"] < end and e["end"] > start and
            not (e["all_day"] and e["end"] <= start)]


def busy_hours(events, d):
    """Busy hours inside the working day (all-day events excluded), merging overlaps."""
    w = local_config().get("workday", {"start": "08:00", "end": "22:00"})
    if isinstance(w, list):
        w = {"start": w[0], "end": w[1]}
    h0, h1 = (datetime.combine(d, datetime.strptime(w[k], "%H:%M").time()) for k in ("start", "end"))
    spans = sorted((max(e["start"], h0), min(e["end"], h1))
                   for e in events_of_day(events, d) if not e["all_day"])
    total, current_end = 0.0, h0
    for a, b in spans:
        a = max(a, current_end)
        if b > a:
            total += (b - a).total_seconds() / 3600
            current_end = b
    return total, (h1 - h0).total_seconds() / 3600


def events_text(evs):
    if not evs:
        return "- Nothing in the calendar."
    out = []
    for e in evs:
        when = "All day" if e["all_day"] else f"{e['start']:%H:%M}–{e['end']:%H:%M}"
        out.append(f"- {when} · {e['title']}")
    return "\n".join(out)


def tasks_for_load(free):
    """How many focus tasks fit in the day's free hours."""
    return 3 if free >= 6 else 2 if free >= 3 else 1


def ollama_available(wait=180):
    end = time.time() + wait
    while time.time() < end:
        try:
            urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5)
            return True
        except Exception:
            time.sleep(10)
    return False


def ask(system, user):
    body = {
        "model": MODEL, "stream": False, "think": False,
        "options": {"temperature": 0.2},
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user[:MAX_DATA_CHARS]}],
    }
    for attempt in range(2):
        try:
            req = urllib.request.Request(f"{OLLAMA}/api/chat", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=900) as r:
                text = json.loads(r.read())["message"]["content"]
            return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
        except urllib.error.HTTPError as e:
            if attempt == 0 and e.code == 400:      # older Ollama versions do not know "think"
                body.pop("think", None)
                continue
            log(f"Ollama error: {e}")
        except Exception as e:
            log(f"Ollama error: {e}")
            break
    return None


def system_prompt():
    return (f"You write notes in {language()} for the Obsidian vault of {user_name()}. "
            "Use ONLY the data you are given; do not make up tasks, notes, figures or concepts. "
            "To link a note write [[Note name]] with the exact name that appears in the data. "
            "Reply only with the requested Markdown, without introduction or comments.")


LOG_HEADINGS = ["## What was done today", "## What was learned / failures",
                "## What is open or blocked"]


def has_git():
    return (VAULT / ".git").exists()


def git(*args, attempts=6):
    """Runs git. If another process (e.g. Obsidian Git) holds index.lock, waits and retries."""
    for i in range(attempts):
        try:
            r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=VAULT,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", **NO_WINDOW)
        except OSError:
            return 1, ""
        if r.returncode != 0 and "index.lock" in (r.stderr or "") and i < attempts - 1:
            time.sleep(10)
            continue
        return r.returncode, r.stdout
    return 1, ""


_BASE = None


def comparison_base():
    """The commit of the routine's last run, not just the last commit: changes coming
    from another machine already arrive with commits of their own."""
    global _BASE
    if _BASE is None:
        _, h = git("log", "--grep=^Morning routine", "-n", "1", "--format=%H")
        _BASE = h.strip() or "HEAD"
    return _BASE


def files_from_commits_on(d):
    """Notes touched that day in commits not made by the routine: changes from other machines."""
    if not has_git():
        return set()
    _, out = git("log", f"{comparison_base()}..HEAD", f"--since={d.isoformat()} 00:00",
                 f"--until={(d + timedelta(days=1)).isoformat()} 00:00",
                 "--invert-grep", "--grep=^Morning routine", "--name-only", "--format=")
    res = set()
    for line in out.splitlines():
        if line.endswith(".md") and line.split("/")[0] in WORK_FOLDERS:
            q = VAULT / line
            if q.exists():
                res.add(q)
    return res


def note_changes(p):
    """What changed in a note since the last routine: a new note is sent whole,
    an existing one only with its added or changed lines."""
    if not has_git():
        return "content", read(p, MAX_NOTE_CHARS)
    base = comparison_base()
    code, _ = git("cat-file", "-e", f"{base}:{rel(p)}")
    if code != 0:
        return "new note", read(p, MAX_NOTE_CHARS)
    _, diff = git("diff", base, "--unified=0", "--", rel(p))
    added = [l[1:] for l in diff.splitlines()
             if l.startswith("+") and not l.startswith("+++") and l[1:].strip()]
    if not added:
        return None, ""
    return "added or changed lines", "\n".join(added)[:MAX_NOTE_CHARS]


def day_data(d):
    parts = [f"### Session summary: {p.stem}\n{read(p, 8000)}" for p in sessions_of_day(d)]
    for p in notes_changed_on(d):
        kind, text = note_changes(p)
        if kind:
            parts.append(f"### [[{p.stem}]] ({rel(p)}), {kind}:\n{text}")
    return "\n\n".join(parts)


def log_body(d, data):
    if not data:
        return "\n\n".join(f"{t}\n- No activity recorded." for t in LOG_HEADINGS), False
    fallback = (f"{LOG_HEADINGS[0]}\n" +
                "\n".join(f"- [[{p.stem}]]" for p in sessions_of_day(d) + notes_changed_on(d)) +
                f"\n\n{LOG_HEADINGS[1]}\n- (not written: see the linked notes)"
                f"\n\n{LOG_HEADINGS[2]}\n- (not written: see the linked notes)")
    if NO_AI:
        return fallback, False
    request = (f"Data for {d.isoformat()}:\n\n{data}\n\n---\n"
               "Write that day's log with EXACTLY these three headings, in this order:\n"
               + "\n".join(LOG_HEADINGS) +
               "\nUnder each heading, short and concrete bullets taken from the data, linking the notes "
               "and naming the project when known. In the third section use '- [ ] ' for each pending "
               "task. If a section has no data, write '- Nothing recorded.'")
    for _ in range(2):
        r = ask(system_prompt(), request)
        if r and all(t in r for t in LOG_HEADINGS):
            return r[r.index(LOG_HEADINGS[0]):].strip(), True
    log(f"The model did not return a valid log for {d}; using the unwritten fallback.")
    return fallback, False


def review(logs_text):
    if not logs_text.strip():
        return "- First run: nothing to review yet."
    if "No activity recorded" in logs_text and "[[" not in logs_text:
        return "- No activity recorded yesterday."
    if NO_AI:
        return "- (not written: see the linked log)"
    r = ask(system_prompt(), f"Logs of the previous days:\n{logs_text}\n\n---\n"
                             "Write 3-5 bullets with the most important things to remember today in 5 minutes: "
                             "concepts learned, decisions and failures. Each bullet starts with '- '. "
                             "Reply only with the bullets.")
    if r:
        lines = [l for l in r.splitlines() if l.strip().startswith(("-", "*"))]
        if lines:
            return "\n".join(lines)
    return "- (the model did not answer: see the linked log)"


SUMMARIES = VAULT / "Agents" / "Summaries"
RE_NAME_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def find_note(name, folders):
    """Finds a note by name in its original folder or in the archive."""
    for c in folders:
        p = VAULT / c / name
        if p.exists():
            return p
    for p in (VAULT / "Archive").rglob(name):
        return p
    return None


def read_log(d):
    p = find_note(f"Log-{d.isoformat()}.md", ["Agents"])
    return read(p) if p else ""


def read_journal(d):
    p = find_note(f"{d.isoformat()}.md", ["Journal"])
    return read(p) if p else ""


def without_frontmatter(t):
    return re.sub(r"^---\s*\n.*?\n---\s*\n", "", t, count=1, flags=re.S)


def archive_old(today):
    """Moves journals, logs and sessions older than DAYS_BEFORE_ARCHIVE to Archive/.
    It only moves: nothing is deleted, and everything stays in git."""
    limit = today - timedelta(days=DAYS_BEFORE_ARCHIVE)
    sources = [(VAULT / "Journal", "*.md", "Journal"),
               (VAULT / "Agents", "Log-*.md", "Logs"),
               (VAULT / "Agents" / "Sessions", "*.md", "Sessions")]
    moved = 0
    for folder, pattern, target in sources:
        if not folder.exists():
            continue
        for p in sorted(folder.glob(pattern)):
            m = RE_NAME_DATE.search(p.name)
            d = to_date(m.group(1)) if m else None
            if not d or d >= limit:
                continue
            new = VAULT / "Archive" / target / f"{d.year}" / f"{d.month:02d}" / p.name
            if new.exists():
                log(f"Not archiving {rel(p)}: {rel(new)} already exists")
                continue
            if TEST:
                print(f"[test] would archive {rel(p)} → {rel(new)}")
            else:
                new.parent.mkdir(parents=True, exist_ok=True)
                p.rename(new)
            moved += 1
    if moved:
        log(f"Archived {moved} old notes.")
    return moved


SUMMARY_HEADINGS = ["## What was done", "## What was learned / failures", "## What is pending"]


def write_summary(period, source):
    if NO_AI:
        return None
    request = (f"{source}\n\n---\nSummarise {period} with EXACTLY these three headings, in this order:\n"
               + "\n".join(SUMMARY_HEADINGS) +
               "\nUnder each heading, 3 to 8 bullets grouping what matters (do not copy day by day). "
               "Name the project of each item when known and link notes with [[...]] as they appear. "
               "If a section has no data, write '- Nothing recorded.'")
    for _ in range(2):
        r = ask(system_prompt(), request)
        if r and all(t in r for t in SUMMARY_HEADINGS):
            return r[r.index(SUMMARY_HEADINGS[0]):].strip()
    return None


def habits_done(days):
    """Counts the ticked habit boxes in those days' journals."""
    count = {}
    for d in days:
        t = read_journal(d)
        m = re.search(r"^## Habits\s*\n(.*?)(?=^## |\Z)", t, flags=re.S | re.M)
        if not m:
            continue
        for line in m.group(1).splitlines():
            h = re.match(r"^\s*- \[([ xX])\]\s+(.+)$", line)
            if h:
                name = h.group(2).strip()
                total, done = count.get(name, (0, 0))
                count[name] = (total + 1, done + (h.group(1).lower() == "x"))
    return count


def pending_summaries(today):
    """Writes the missing summaries of the last complete weeks, month and year."""
    created = []
    for back in range(6, 0, -1):
        created += week_summary(today, today - timedelta(days=today.weekday() + 7 * back))
    created += month_and_year_summaries(today)
    return created


def short_date(d):
    return f"{d.day} {MONTHS[d.month - 1][:3]}"


def week_summary(today, monday):
    created = []
    days = [monday + timedelta(days=i) for i in range(7)]
    iso_year, week, _ = monday.isocalendar()
    name = f"Week {iso_year}-W{week:02d}"
    p = SUMMARIES / f"{name}.md"
    logs = [(d, read_log(d)) for d in days]
    if not p.exists() and any(t for _, t in logs):
        active = [(d, t) for d, t in logs if t and "No activity recorded" not in t]
        source = "\n\n".join(f"### Log {d.isoformat()}\n{without_frontmatter(t)}" for d, t in active)
        body = (write_summary(f"the week from {short_date(days[0])} to {short_date(days[-1])}", source) if active
                else "\n\n".join(f"{t}\n- No activity recorded." for t in SUMMARY_HEADINGS))
        if body is None:
            body = "*(Not written: the model was not available. See the logs linked below.)*"
        hab = habits_done(days)
        hab_text = "\n".join(f"- {h}: {k}/{n} days" for h, (n, k) in hab.items()) or "- (no habits recorded)"
        text = (f"---\ntype: summary\nperiod: week\nfrom: {days[0].isoformat()}\nto: {days[-1].isoformat()}\n"
                f"generated: {today.isoformat()}\ntags: [summary, week]\n---\n"
                f"# {name} ({short_date(days[0])} – {short_date(days[-1])})\n\n"
                f"Days with activity: {len(active)} of 7\n\n{body}\n\n## Habits\n{hab_text}\n\n"
                f"## Logs\n" + " · ".join(f"[[Log-{d.isoformat()}]]" for d, t in logs if t) + "\n")
        if write(p, text):
            created.append(p)
    return created


def month_and_year_summaries(today):
    created = []
    # The last complete month, once its last week is over:
    # a week belongs to the month its Thursday falls in.
    month_end = today.replace(day=1) - timedelta(days=1)
    month_start = month_end.replace(day=1)
    last_thursday = month_end - timedelta(days=(month_end.weekday() - 3) % 7)
    if today <= last_thursday + timedelta(days=3):
        return created
    name = f"Month {month_start:%Y-%m}"
    p = SUMMARIES / f"{name}.md"
    weeklies = []
    if SUMMARIES.exists():
        for q in sorted(SUMMARIES.glob("Week *.md")):
            d = to_date(frontmatter(q).get("from", ""))
            if d and month_start <= d + timedelta(days=3) <= month_end:
                weeklies.append(q)
    if not p.exists() and weeklies:
        source = "\n\n".join(f"### {q.stem}\n{without_frontmatter(read(q))}" for q in weeklies)
        month_name = MONTHS[month_start.month - 1]
        body = write_summary(f"the month of {month_name} {month_start.year}", source) or \
            "*(Not written: the model was not available. See the weeks linked below.)*"
        text = (f"---\ntype: summary\nperiod: month\nfrom: {month_start.isoformat()}\nto: {month_end.isoformat()}\n"
                f"generated: {today.isoformat()}\ntags: [summary, month]\n---\n"
                f"# {month_name} {month_start.year}\n\n{body}\n\n"
                f"## Weeks\n" + " · ".join(f"[[{q.stem}]]" for q in weeklies) + "\n")
        if write(p, text):
            created.append(p)

    year = today.year - 1
    name = f"Year {year}"
    p = SUMMARIES / f"{name}.md"
    monthlies = sorted(SUMMARIES.glob(f"Month {year}-*.md")) if SUMMARIES.exists() else []
    if not p.exists() and monthlies:
        source = "\n\n".join(f"### {q.stem}\n{without_frontmatter(read(q))}" for q in monthlies)
        body = write_summary(f"the year {year}", source) or \
            "*(Not written: the model was not available. See the months linked below.)*"
        text = (f"---\ntype: summary\nperiod: year\nfrom: {year}-01-01\nto: {year}-12-31\n"
                f"generated: {today.isoformat()}\ntags: [summary, year]\n---\n"
                f"# Year {year}\n\n{body}\n\n## Months\n" + " · ".join(f"[[{q.stem}]]" for q in monthlies) + "\n")
        if write(p, text):
            created.append(p)
    return created


COMPACT_PROFILE = VAULT / "Agents" / "Compact profile.md"


def clean_sections(p):
    """A profile note without frontmatter, date stamps, history or empty headings."""
    t = without_frontmatter(read(p))
    t = re.sub(r"\s*\*\(\d{4}-\d{2}-\d{2}[^)]*\)\*", "", t)
    t = re.sub(r"\s*\(before: [^)]*\)", "", t)
    t = re.sub(r"\[\[([^\]|]+)\|?([^\]]*)\]\]", lambda m: m.group(2) or m.group(1), t)
    blocks, current = [], []
    for line in t.splitlines():
        if line.startswith("#") and current:
            blocks.append(current)
            current = []
        current.append(line)
    if current:
        blocks.append(current)
    out = []
    for b in blocks:
        body = [l for l in b[1:] if l.strip().startswith(("-", "*", "1", "2", "3")) and l.strip() not in ("-", "- ")]
        if b[0].startswith("# ") or body:
            out.append("\n".join([b[0]] + body))
    return "\n\n".join(x for x in out if x.strip())


def compact_profile(active, today):
    """A short profile for AIs that cannot read the vault (Gemini, etc.). No AI involved."""
    rules = ("## Rules\n- Honesty: if you don't know something or aren't sure, say so. Don't make up data or sources.\n"
             "- Stick to what is asked; if something is ambiguous, ask first.\n- Cite your sources.\n"
             f"- Explain the why, not only the result. Answer in {language()}.")
    projects_text = "## Active projects\n" + ("\n".join(
        f"- {pr['name']}" + (f" (until {pr['end_date'].isoformat()})" if pr["end_date"] else "") for pr in active
    ) or "- (none)")
    parts = [f"# Profile of {user_name()} for AI assistants\n\n(Generated automatically on {today.isoformat()} "
             "from the vault. Do not edit: it is regenerated whenever the profile changes.)", rules]
    for name in ("About me.md", "How I learn.md"):
        q = VAULT / "Memory" / name
        if q.exists():
            txt = re.sub(r"^## ", "### ", clean_sections(q), flags=re.M)
            parts.append(re.sub(r"^# ", "## ", txt, count=1, flags=re.M))
    parts.append(projects_text)
    return "\n\n".join(parts) + "\n"


def update_compact_profile(active, today):
    """Checked every day but only rewritten when the profile changed (ignoring the date).
    Also copied to the Google Drive folder set in config_local.json."""
    text = compact_profile(active, today)
    no_date = lambda t: re.sub(r"Generated automatically on \d{4}-\d{2}-\d{2}", "", t)
    target = local_config().get("profile_copy")
    copy = Path(target) / "AI profile.txt" if target else None
    if COMPACT_PROFILE.exists() and no_date(read(COMPACT_PROFILE)) == no_date(text) \
            and (copy is None or copy.exists()):
        return
    if TEST:
        print(f"\n[{rel(COMPACT_PROFILE)}]\n{text}")
        return
    COMPACT_PROFILE.write_text(text, encoding="utf-8")       # the only overwritten file: it is generated
    log("Compact profile updated.")
    if copy:
        try:
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_text(text, encoding="utf-8")
            log("Compact profile copied to Drive.")
        except OSError as e:
            log(f"Could not copy the profile to Drive: {type(e).__name__}")


INBOX = VAULT / "Inbox"
STOP_WORDS = set("""about after again because before being between could every first from have into just
like make more most much only other over some such than that their them then there these they this
those through under very what when where which while with would your idea ideas project projects note
notes using based local""".split())
DECISIONS = {"project": "project", "resources": "resources", "resource": "resources",
             "archive": "archive", "discard": "archive", "discarded": "archive"}


def split_frontmatter(t):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", t, flags=re.S)
    return (m.group(1), t[m.end():]) if m else (None, t)


def set_field(p, key, value):
    """Changes or adds a frontmatter field without touching the rest of the note."""
    fm, body = split_frontmatter(read(p))
    if fm is None or TEST:
        return
    lines, done = fm.splitlines(), False
    for i, l in enumerate(lines):
        if re.match(rf"^{key}\s*:", l):
            lines[i], done = f"{key}: {value}", True
    if not done:
        lines.append(f"{key}: {value}")
    p.write_text("---\n" + "\n".join(lines) + "\n---\n" + body, encoding="utf-8")


def idea_title(p):
    _, body = split_frontmatter(read(p))
    m = re.search(r"(?m)^# (.+)$", body)
    if m:
        return m.group(1).strip()
    for l in body.splitlines():
        if l.strip():
            return l.strip()[:80]
    return p.stem


def section(p, title):
    m = re.search(rf"(?m)^## {re.escape(title)}[^\n]*\n(.*?)(?=^## |\Z)", read(p), flags=re.S)
    return m.group(1).strip() if m else ""


def inbox_notes():
    return sorted(INBOX.glob("*.md")) if INBOX.exists() else []


def normalise_inbox():
    """Adds the idea frontmatter to Inbox/ notes that lack it (written by hand or copied
    as rendered text). Nothing else changes."""
    done = []
    for p in inbox_notes():
        t = read(p)
        if t.lstrip().startswith("---"):
            continue
        m = RE_NAME_DATE.search(p.name)
        created = m.group(1) if m else date.fromtimestamp(p.stat().st_mtime).isoformat()
        body = t if re.search(r"(?m)^# ", t) else f"# {p.stem}\n\n{t}"
        new = (f"---\ntype: idea\ncreated: {created}\norigin: manual\nstatus: to-screen\ndecision:\n"
               f"tags: [idea]\n---\n{body}")
        if TEST:
            print(f"[test] would add the idea frontmatter to {rel(p)}")
        else:
            p.write_text(new, encoding="utf-8")
        done.append(p)
    if done:
        log(f"Idea frontmatter added to {len(done)} Inbox/ notes.")
    return done


def inbox_ideas():
    res = []
    for p in inbox_notes():
        fm = frontmatter(p)
        if fm.get("type", "idea") != "idea":
            continue
        res.append({"note": p, "title": idea_title(p), "status": fm.get("status", "to-screen").lower(),
                    "decision": DECISIONS.get(fm.get("decision", "").strip().lower(), "")})
    return res


def keywords(text):
    return {w for w in re.findall(r"[a-záéíóúñü0-9]{5,}", text.lower()) if w not in STOP_WORDS}


def candidate_notes(p):
    """Vault notes to compare an idea with, leaving out archived journals, logs and sessions."""
    res = []
    for c in ["Projects", "Areas", "Resources", "Memory/Decisions", "Archive"]:
        for q in md_notes([c]):
            if q == p or q.parent == INBOX or any(x in q.parts for x in ("Journal", "Logs", "Sessions")):
                continue
            res.append(q)
    return res


def related_by_keywords(p, candidates):
    """Fallback without the embedding model: counts shared keywords in the title and 'The idea'."""
    keys = keywords(idea_title(p) + " " + section(p, "The idea"))
    if not keys:
        return []
    scored = []
    for q in candidates:
        text = q.stem
        if q.stem == q.parent.name:             # index notes are compared by their content too
            text += " " + read(q, 1500)
        n = len(keys & keywords(text))
        if n >= 2:
            scored.append((n, q))
    scored.sort(key=lambda x: -x[0])
    return [q for _, q in scored[:5]]


EMBEDDING_CACHE = SCRIPTS / ".embeddings.json"
_embedding_cache = None
QUERY_INSTRUCTION = ("Instruct: Given a project idea, find notes about related projects, "
                     "topics or decisions\nQuery: ")


def embeddings(texts):
    """Asks Ollama for the vectors of a list of texts. Returns a list of vectors, or None."""
    try:
        body = json.dumps({"model": EMBEDDING_MODEL, "input": [t[:4000] for t in texts]}).encode()
        req = urllib.request.Request(f"{OLLAMA}/api/embed", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read())["embeddings"]
    except Exception:
        return None


def cosine(a, b):
    """Cosine similarity: 1 means the same meaning, 0 means unrelated."""
    prod = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    return prod / (na * nb) if na and nb else 0.0


def note_text(q):
    """What represents a note: its name and the start of its content."""
    return f"{q.stem}\n{without_frontmatter(read(q, 3000))[:1500]}"


def note_vectors(notes):
    """The vector of each note, from the cache: only new or changed notes are computed."""
    global _embedding_cache
    if _embedding_cache is None:
        try:
            _embedding_cache = json.loads(EMBEDDING_CACHE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _embedding_cache = {}
        if _embedding_cache.get("_model") != EMBEDDING_MODEL:     # vectors of another model don't compare
            _embedding_cache = {"_model": EMBEDDING_MODEL}
    pending = [q for q in notes
               if _embedding_cache.get(rel(q), {}).get("mtime") != q.stat().st_mtime]
    for i in range(0, len(pending), 32):
        batch = pending[i:i + 32]
        vecs = embeddings([note_text(q) for q in batch])
        if vecs is None:
            return None
        for q, v in zip(batch, vecs):
            _embedding_cache[rel(q)] = {"mtime": q.stat().st_mtime, "v": v}
    if pending and not TEST:
        EMBEDDING_CACHE.write_text(json.dumps(_embedding_cache), encoding="utf-8")
    return {q: _embedding_cache[rel(q)]["v"] for q in notes}


def related_by_meaning(p, candidates):
    """The notes closest in meaning to the idea. None if the model is not available."""
    query = f"{QUERY_INSTRUCTION}{idea_title(p)}\n{section(p, 'The idea')}"
    v_idea = embeddings([query])
    if not v_idea:
        return None
    vecs = note_vectors(candidates)
    if vecs is None:
        return None
    scored = sorted(((cosine(v_idea[0], v), q) for q, v in vecs.items()), key=lambda x: -x[0])
    if SHOW_DATA:
        print(f"\n[similarity] {idea_title(p)[:60]}")
        for sim, q in scored[:10]:
            print(f"  {sim:.3f}  {q.stem}")
    return [q for sim, q in scored[:5] if sim >= SIMILARITY_THRESHOLD]


def related(p):
    candidates = candidate_notes(p)
    res = related_by_meaning(p, candidates)
    if res is None:
        log("Embedding model not available: looking for related notes by keywords.")
        return related_by_keywords(p, candidates)
    return res


def second_opinion(p, related_notes):
    if NO_AI:
        return None
    _, body = split_frontmatter(read(p))
    context = "\n\n".join(f"### [[{q.stem}]] ({rel(q)})\n{read(q, 400)}" for q in related_notes) or "(none)"
    profile = read(COMPACT_PROFILE, 3000) if COMPACT_PROFILE.exists() else ""
    request = (f"Profile of {user_name()}:\n{profile}\n\n---\nIdea they wrote down:\n{body[:6000]}\n\n---\n"
               f"Notes from their vault that look related:\n{context}\n\n---\n"
               "Give a short, objective second opinion on this idea, in 3-5 bullets starting with '- ':\n"
               "- whether it overlaps with an existing note or project (link it with [[...]]),\n"
               "- what is still unclear before deciding,\n"
               "- whether you agree with the idea's own proposal (if it has one) and why,\n"
               "- your final recommendation: discard, keep in Resources or turn into a project.\n"
               "Don't make up data. Reply only with the bullets.")
    r = ask(system_prompt(), request)
    if r:
        lines = [l for l in r.splitlines() if l.strip().startswith(("-", "*"))]
        if lines:
            return "\n".join(lines)
    return None


def screen_inbox(today):
    """A second opinion for each idea to screen. It only appends a section and changes the status."""
    screened = []
    for i in inbox_ideas():
        if i["status"] != "to-screen" or i["decision"]:
            continue
        p = i["note"]
        related_notes = related(p)
        opinion = second_opinion(p, related_notes)
        if opinion is None:                     # without the model it is retried tomorrow
            continue
        rel_text = ", ".join(f"[[{q.stem}]]" for q in related_notes) or "none"
        block = (f"\n\n## Second opinion (routine, {today.isoformat()})\n"
                 f"Related notes: {rel_text}\n\n{opinion}\n")
        if TEST:
            print(f"[test] second opinion for {rel(p)}:{block}")
        else:
            p.write_text(read(p).rstrip("\n") + block, encoding="utf-8")
            set_field(p, "status", "screened")
        screened.append(p)
    if screened:
        log(f"Ideas screened: {len(screened)}.")
    return screened


def safe_name(txt):
    return re.sub(r'[\\/:*?"<>|#\[\]]', "", txt).strip()[:60] or "New project"


def move(p, folder, name=None):
    target = folder / (name or p.name)
    if target.exists():
        return None
    if not TEST:
        folder.mkdir(parents=True, exist_ok=True)
        p.rename(target)
    return target


def carry_out_decisions(today):
    """Does what you decided for each idea (the decision field). Only creates and moves; never deletes."""
    done, warnings = [], []
    for i in inbox_ideas():
        d, p = i["decision"], i["note"]
        if not d:
            continue
        if d == "project":
            name = safe_name(i["title"])
            folder = VAULT / "Projects" / name
            if folder.exists():
                warnings.append(f"Not creating the project “{name}”: `Projects/{name}/` already exists.")
                continue
            idea_name = p.name if p.stem != name else f"Idea - {p.name}"   # don't clash with the index note
            template = read(VAULT / "Templates" / "Project.md") or \
                "---\ntype: project\nstatus: active\n---\n# {{title}}\n\n## Goal\n"
            index = (template.replace("{{date:YYYY-MM-DD}}", today.isoformat()).replace("{{title}}", name)
                     .replace("## Goal\n", f"## Goal\nSee the original idea: [[{idea_name[:-3]}]]\n", 1))
            if not TEST:
                folder.mkdir(parents=True)
                set_field(p, "status", "decided")
                move(p, folder, idea_name)
                (folder / f"{name}.md").write_text(index, encoding="utf-8")
            done.append(f"[[{name}]] created as a project from the idea “{i['title']}”")
        else:
            folder = VAULT / ("Resources" if d == "resources" else "Archive") / "Ideas"
            if not TEST:
                set_field(p, "status", "decided")
            if move(p, folder) is None and not TEST:
                warnings.append(f"Not moving “{i['title']}”: it already exists in `{rel(folder)}/`.")
                continue
            done.append(f"“{i['title']}” → `{rel(folder)}/`")
    for h in done:
        log(f"Idea: {h}")
    return done, warnings


def ideas_to_decide_text():
    pending = [i for i in inbox_ideas() if not i["decision"]]
    if not pending:
        return "- Nothing pending."
    lines = []
    for i in pending:
        prop = section(i["note"], "Proposal").splitlines()
        prop = prop[0].strip() if prop else "no proposal"
        status = "with a second opinion" if i["status"] == "screened" else "not screened yet"
        lines.append(f"- [[{i['note'].stem}]] · proposal: {prop} · {status}")
    lines.append("\n*Decide in the ideas window (it opens at startup, or with `pythonw morning_routine.py --ideas`), "
                 "or ask a chat agent: \"what ideas do I have to decide?\".*")
    return "\n".join(lines)


def ideas_window():
    """A window to decide pending ideas without opening any note. Returns {note: decision}."""
    pending = [i for i in inbox_ideas() if not i["decision"]]
    if not pending or TEST:
        return {}
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError:
        log("Ideas window not available (tkinter is missing).")
        return {}
    import urllib.parse
    import webbrowser
    chosen = {}
    root = tk.Tk()
    root.title(f"Ideas to decide ({len(pending)})")
    root.geometry("760x620")
    root.attributes("-topmost", True)
    root.after(1500, lambda: root.attributes("-topmost", False))
    canvas = tk.Canvas(root, highlightthickness=0)
    bar = ttk.Scrollbar(root, orient="vertical", command=canvas.yview)
    frame = ttk.Frame(canvas)
    frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=frame, anchor="nw", width=730)
    canvas.configure(yscrollcommand=bar.set)
    choices = []
    for i in pending:
        box = ttk.LabelFrame(frame, text=" " + i["title"][:90] + " ", padding=10)
        box.pack(fill="x", padx=10, pady=6)
        prop = section(i["note"], "Proposal") or "(no proposal)"
        ttk.Label(box, text="Proposal: " + prop[:400], wraplength=690, justify="left").pack(anchor="w")
        op = section(i["note"], "Second opinion")
        if op:
            op = "\n".join(l for l in op.splitlines() if l.strip().startswith(("-", "*")))[:600]
            ttk.Label(box, text="Second opinion:\n" + op, wraplength=690, justify="left",
                      foreground="#555").pack(anchor="w", pady=(6, 0))
        row = ttk.Frame(box)
        row.pack(anchor="w", pady=(8, 0))
        v = tk.StringVar(value="")
        for text, value in [("Project", "project"), ("Resources", "resources"),
                            ("Archive", "archive"), ("Later", "")]:
            ttk.Radiobutton(row, text=text, variable=v, value=value).pack(side="left", padx=(0, 12))
        uri = ("obsidian://open?vault=" + urllib.parse.quote(VAULT.name) +
               "&file=" + urllib.parse.quote(rel(i["note"])[:-3]))
        ttk.Button(row, text="Open note", command=lambda u=uri: webbrowser.open(u)).pack(side="left", padx=12)
        choices.append((i["note"], v))
    footer = ttk.Frame(root)

    def save():
        for note, v in choices:
            if v.get():
                chosen[note] = v.get()
        root.destroy()
    ttk.Button(footer, text="Save", command=save).pack(side="right", padx=10, pady=8)
    ttk.Button(footer, text="Not now", command=root.destroy).pack(side="right", pady=8)
    footer.pack(side="bottom", fill="x")
    bar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    root.after(20 * 60 * 1000, root.destroy)           # closes itself after 20 minutes
    root.mainloop()
    return chosen


def decide_with_window(today):
    if local_config().get("ideas_window", True) is False:
        return []
    chosen = ideas_window()
    for note, d in chosen.items():
        set_field(note, "decision", d)
    done, _ = carry_out_decisions(today) if chosen else ([], [])
    return done


def save_to_git(message):
    if TEST or not AUTO_COMMIT or not has_git():
        return
    git("add", "-A")
    c, out = git("commit", "-m", message)
    log("Commit done." if c == 0 else f"No commit: {out.strip()[:200]}")
    _, remotes = git("remote")
    if remotes.strip():
        c, _ = git("push")
        log("Push done." if c == 0 else "Push failed: it will be pushed on the next run.")


def notice(text):
    """A small message window, for runs with pythonw where there is no console."""
    print(text)
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo("Ideas to decide", text)
        root.destroy()
    except Exception:
        pass


def only_ideas():
    """The --ideas mode: pulls, opens the window, carries out the decisions and syncs."""
    global NO_AI
    log("Ideas window opened by hand.")
    today = date.fromisoformat(DATE) if DATE else date.today()
    if not TEST and has_git():
        git("pull", "--rebase", "--autostash")
    normalise_inbox()
    if ollama_available(wait=5):            # second opinion for new ideas before deciding
        screen_inbox(today)
    else:
        NO_AI = True
        log("Ollama is not answering: opening the window without a second opinion.")
    if not [i for i in inbox_ideas() if not i["decision"]]:
        notice("There are no ideas to decide in Inbox/.")
        return
    done = decide_with_window(today)
    if done or any(i["status"] == "screened" for i in inbox_ideas()):
        save_to_git(f"Ideas decided {today.isoformat()}")


def write(p, text):
    if p.exists():
        log(f"Already exists, leaving it alone: {rel(p)}")
        return False
    if TEST:
        print(f"\n[{rel(p)}]\n{text}")
        return True
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    log(f"Created: {rel(p)}")
    return True


def audit_text(all_projects, active, tasks, since, yesterday, today):
    lines = []
    inbox = [p for p in INBOX.glob("*") if p.is_file() and p.name != ".gitkeep"] if INBOX.exists() else []
    lines.append(f"- Inbox/ not processed: {len(inbox)}"
                 + (": " + ", ".join(f"[[{p.stem}]]" for p in inbox) if inbox else ""))
    unlinked = unlinked_notes(since, yesterday)
    lines.append("- Changed notes without links: " + (", ".join(f"[[{p.stem}]]" for p in unlinked) or "none"))
    for pr in active:
        link = f"[[{pr['index'].stem}]]" if pr["index"] else pr["name"]
        n = sum(1 for t in tasks if t["project"] is pr)
        end = pr["end_date"]
        if end is None:
            extra = "no `end_date`"
        elif end < today:
            extra = f"**end date passed** ({end.isoformat()}): finish it and move it to Archive/?"
        elif (end - today).days <= END_WARNING_DAYS:
            extra = f"ends in **{(end - today).days} days** ({end.isoformat()})"
        else:
            extra = f"ends on {end.isoformat()}"
        lines.append(f"- Project {link}: {n} open tasks · {extra}")
    finished = [pr for pr in all_projects if pr["status"] in {"done", "archived"}]
    if finished:
        lines.append("- Finished projects still in Projects/ (move to Archive/): "
                     + ", ".join(pr["name"] for pr in finished))
    profile = VAULT / "Memory" / "About me.md"
    if profile.exists() and since <= date.fromtimestamp(profile.stat().st_mtime) <= yesterday:
        lines.append("- [[About me]] changed: check what the agents wrote down")
    about = [p for d in range((yesterday - since).days + 1) for p in sessions_of_day(since + timedelta(days=d))
             if re.search(r'^## For "About me"\s*\n(?:\(.*\)\s*\n)?\s*[-*] \S', read(p), flags=re.M)]
    if about:
        lines.append("- Facts for [[About me]] waiting to be moved in: " + ", ".join(f"[[{p.stem}]]" for p in about))
    overdue = [t for t in tasks if t["due"] and t["due"] < today]
    if overdue:
        lines.append(f"- Overdue tasks: {len(overdue)}")
    return "\n".join(lines)


def main():
    global NO_AI
    today = date.fromisoformat(DATE) if DATE else date.today()
    yesterday = today - timedelta(days=1)
    journal = VAULT / "Journal" / f"{today.isoformat()}.md"
    if journal.exists():
        log("Today's journal already exists: nothing to do.")
        return

    # On the first run there is nothing to review: the vault's starting notes are not
    # yesterday's work, so no past logs are written.
    first_run = not STATE.exists()
    try:
        last = date.fromisoformat(STATE.read_text().strip())
        since = min(max(last, today - timedelta(days=MAX_DAYS_BACK)), yesterday)
    except (OSError, ValueError):
        since = today if first_run else yesterday

    if not TEST and has_git():
        _, remotes = git("remote")
        if remotes.strip():
            c, _ = git("pull", "--rebase", "--autostash")
            log("Pull done." if c == 0 else "Pull failed (going on with the local copy).")

    if not NO_AI and not ollama_available():
        log("Ollama is not answering: going on without AI.")
        NO_AI = True

    normalise_inbox()
    ideas_done, ideas_warnings = carry_out_decisions(today)      # decisions taken through a chat
    screen_inbox(today)

    all_projects = projects()
    active = [pr for pr in all_projects if pr["status"] not in INACTIVE]
    tasks = open_tasks(active)
    area_list = areas()
    area_tasks = open_tasks(area_list)
    # Area tasks only reach the focus when urgent or due within 3 days
    focus_tasks = tasks + [t for t in area_tasks if t["urgent"] or
                           (t["due"] and (t["due"] - today).days <= 3)]
    logs, session_pending, written = [], [], 0

    d = since
    while d <= yesterday:
        data = day_data(d)
        if SHOW_DATA:
            print(f"\n[data sent to the model for {d}, {len(data)} characters]\n{data or '(nothing)'}")
        body, with_ai = log_body(d, data)
        written += with_ai
        text = (f"---\ntype: log\ncreated: {d.isoformat()}\ngenerated: {today.isoformat()}\n"
                f"tags: [agents, log]\n---\n# Log {d.isoformat()}\n\n{body}\n")
        p = VAULT / "Agents" / f"Log-{d.isoformat()}.md"
        write(p, text)
        logs.append(read(p) if p.exists() and not TEST else text)
        for s in sessions_of_day(d):
            for line in read(s).splitlines():
                m = RE_TASK.match(line)
                if m:
                    session_pending.append((s, m.group(1).strip()))
        d += timedelta(days=1)

    events, cal_warning = calendar_events(today, today + timedelta(days=1))
    has_calendar = bool(local_config().get("calendars"))
    how_many, load_text = 3, ""
    if has_calendar and not cal_warning:
        busy, workday = busy_hours(events, today)
        free = max(0.0, workday - busy)
        how_many = tasks_for_load(free)
        load_text = (f"\n\n*Today you have about {busy:.1f} h busy and {free:.1f} h free "
                     f"→ {how_many} focus {'task' if how_many == 1 else 'tasks'}.*")
    if has_calendar:
        agenda_text = (f"**Today**\n{events_text(events_of_day(events, today))}\n\n"
                       f"**Tomorrow**\n{events_text(events_of_day(events, today + timedelta(days=1)))}"
                       + (f"\n\nCalendar warning: {cal_warning}" if cal_warning else "") + load_text)
    else:
        agenda_text = "- (calendar not set up: see `Agents/Scripts/config_local.json`)"

    focus = day_focus(focus_tasks, session_pending, today, how_many)
    focus_lines = []
    for i, t in enumerate(focus, 1):
        extra = []
        if t["due"]:
            extra.append(f"due {t['due'].isoformat()}")
        if t["urgent"]:
            extra.append("urgent")
        suffix = f" *({', '.join(extra)})*" if extra else ""
        focus_lines.append(f"{i}. {clean(RE_DUE.sub('', t['text']))}{suffix} → "
                           f"[[{t['note'].stem}]] · {t['project']['name']}")
    focus_text = "\n".join(focus_lines) or "1. There are no open tasks in the active projects."

    upcoming = []
    for t in sorted((t for t in tasks + area_tasks if t["due"] and
                     (t["due"] - today).days <= UPCOMING_DAYS), key=lambda t: t["due"]):
        days = (t["due"] - today).days
        when = (f"overdue by {-days} days" if days < 0 else "today" if days == 0
                else "tomorrow" if days == 1 else f"in {days} days")
        upcoming.append(f"- **{when}** ({t['due'].isoformat()}): {clean(RE_DUE.sub('', t['text']))} "
                        f"→ [[{t['note'].stem}]] · {t['project']['name']}")
    for pr in active:
        end = pr["end_date"]
        if end and 0 <= (end - today).days <= END_WARNING_DAYS:
            upcoming.append(f"- **project ends in {(end - today).days} days** ({end.isoformat()}): {pr['name']}")
    upcoming_text = "\n".join(upcoming) or f"- Nothing in the next {UPCOMING_DAYS} days."

    habits = [f"- [ ] {a['habit']} · {a['name']}" for a in area_list if a["habit"]]
    habits_text = "\n".join(habits) or "- (no habits defined: set `habit:` in each area's index note)"
    log_links = ", ".join(f"[[Log-{(since + timedelta(days=i)).isoformat()}]]"
                          for i in range((yesterday - since).days + 1)) or "none yet"

    new_summaries = pending_summaries(today)
    extra_text = ("\n\n**New summary:** " + " · ".join(f"[[{q.stem}]]" for q in new_summaries)
                  if new_summaries else "")
    if any(q.stem.startswith("Month ") for q in new_summaries):
        extra_text += ("\n\n**Monthly profile session** (10 minutes): open a chat agent with access to the vault "
                       "and write *\"profile session\"*. It will ask you a few questions to bring "
                       "[[About me]] and [[How I learn]] up to date.")
    update_compact_profile(active, today)
    if ideas_done or ideas_warnings:
        extra_text += "\n\n**Ideas processed:**\n" + "\n".join(f"- {h}" for h in ideas_done + ideas_warnings)

    journal_text = (
        f"---\ntype: journal\ncreated: {today.isoformat()}\ntags: [journal]\n---\n"
        f"# {DAYS[today.weekday()]} {today.day} {MONTHS[today.month - 1]}\n\n"
        f"## Yesterday's review\n{review(chr(10).join(logs))}\n\nLog: {log_links}\n\n"
        f"## Agenda\n{agenda_text}\n\n"
        f"## Day focus\n{focus_text}\n\n"
        f"## Upcoming dates\n{upcoming_text}\n\n"
        f"## Ideas to decide\n{ideas_to_decide_text()}\n\n"
        f"## Habits\n{habits_text}\n\n"
        f"## Vault audit\n{audit_text(all_projects, active, tasks, since, yesterday, today)}{extra_text}\n\n"
        f"## Notes of the day\n"
    )
    write(journal, journal_text)
    for h in decide_with_window(today):
        log(f"Decided in the window: {h}")
    archive_old(today)

    if not TEST:
        STATE.write_text(today.isoformat())
        save_to_git(f"Morning routine {today.isoformat()}")
    log(f"Done. Logs written with AI: {written}. No AI mode: {NO_AI}.")


def show_similar(text):
    """Testing tool: similarity of a free text with every candidate note, to tune the threshold."""
    v = embeddings([QUERY_INSTRUCTION + text])
    if not v:
        print(f"The model {EMBEDDING_MODEL} is not answering. Is Ollama running and the model downloaded?")
        return
    vecs = note_vectors(candidate_notes(None))
    for sim, q in sorted(((cosine(v[0], w), q) for q, w in vecs.items()), key=lambda x: -x[0])[:10]:
        mark = "*" if sim >= SIMILARITY_THRESHOLD else " "
        print(f"{mark} {sim:.3f}  {rel(q)}")
    print(f"\n* = above the current threshold ({SIMILARITY_THRESHOLD})")


if __name__ == "__main__":
    try:
        if SIMILAR:
            show_similar(SIMILAR)
        elif ONLY_IDEAS:
            only_ideas()
        else:
            main()
    except Exception:
        import traceback
        log("ERROR:\n" + traceback.format_exc())        # with pythonw this is the only way to see it
        if ONLY_IDEAS:
            notice("Something went wrong. Details in Agents/Scripts/routine.log")
        raise
