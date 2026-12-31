"""Build the public web page and graphs from the model outputs.

    python report.py              fragments + graphs in the report folder
    python report.py --full-page  make status_report.html a complete HTML document

Reads status.csv, status_future.csv and summary.json (written by main.py); all wording
comes from content.json. A missing or stale result is shown as UNAVAILABLE - never as a
good one.

Output files (inline styles throughout, so they survive being pasted into WordPress):
    status_report.html    the whole page            (was status_report.html)
    headline.html         latest status badge       (was status_report_1.html)
    history_table.html    last 30 days              (was status_report_2.html)
    forecast_table.html   next days, status only    (was status_report_3.html)
    forecast_detail.html  next days, with E.coli/IE (was status_report_4.html)
    recent_summary.html   last n modelled days, yesterday first (n = RECENT_SUMMARY_DAYS)
    spill_status.html     spilling now (and since when) or when the last spill was and how long it lasted
                          (also rewritten by stormlog.py on every run, so its 'last checked' time is current)
    ecoli_95th.png ie_95th.png ecoli_90th.png ie_90th.png
"""
from __future__ import annotations

import argparse
import html
import json
import logging
import os
from datetime import date, datetime, timedelta, timezone
from typing import NamedTuple

import config as cfg
import storage

log = logging.getLogger("bathing.report")
UTC = timezone.utc

# (background, text) for every status; the same colours are used for tables, the badge and graph bands
STATUS_STYLES = {
    "EXCELLENT": ("#cce5ff", "#004085"),
    "GOOD": ("#d4edda", "#155724"),
    "SUFFICIENT": ("#fff3cd", "#856404"),
    "POOR": ("#f8d7da", "#721c24"),
    "SPILLING": ("#222222", "#ffffff"),
    "UNAVAILABLE": ("#e2e3e5", "#383d41"),
}

BLOCK = "margin-bottom:24px;line-height:1.6;font-size:15px;text-align:left;"
PARA = "margin:0 0 12px 0;"
CELL = "border:1px solid #333333;padding:8px;"


class Row(NamedTuple):
    date: date
    ec95: float
    ec90: float
    ec: str
    ie95: float
    ie90: float
    ie: str
    overall: str


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def read_status(path) -> list[Row]:
    """status.csv / status_future.csv, by column name (so column order doesn't matter)."""
    import csv
    try:
        f = open(path, newline="", encoding="utf-8")
    except FileNotFoundError:
        return []
    with f:
        return [Row(date.fromisoformat(r["Date"]), float(r["EC 95th"]), float(r["EC 90th"]),
                    r["EC Status"], float(r["IE 95th"]), float(r["IE 90th"]), r["IE Status"],
                    r["Overall Status"])
                for r in csv.DictReader(f)]


def choose_headline(today: date, summary: dict, observed: list[Row], forecast: list[Row]):
    """-> (status, date it applies to, notes to show above it). Fails safe to UNAVAILABLE."""
    notes: list[str] = []
    if not summary:
        return "UNAVAILABLE", today, ["No up-to-date model output is available."]

    stale = (not observed or (today - observed[-1].date).days > cfg.STALE_AFTER_DAYS
             or not summary_is_fresh(summary))

    if summary.get("spilling_now"):
        return "SPILLING", today, notes
    if stale:
        return "UNAVAILABLE", today, ["The model has not updated recently, so no estimate is shown."]
    if not summary.get("observed_ok", True):
        notes.append("Some data sources were unavailable today, so this estimate may be less reliable.")
    for r in forecast:
        if r.date == today:
            return r.overall, today, notes
    notes.append("Today's forecast is unavailable; showing the most recent modelled day.")
    return observed[-1].overall, observed[-1].date, notes


# --------------------------------------------------------------------------
# HTML pieces
# --------------------------------------------------------------------------
def esc(value) -> str:
    return html.escape(str(value))


def paragraphs(items: list[str]) -> str:
    # content.json is trusted and may contain simple HTML such as <em> or <a>
    return "\n".join(f'<p style="{PARA}">{text}</p>' for text in items)


def banner(text: str) -> str:
    return ('<div role="alert" style="background:#fff3cd;color:#856404;border:1px solid #856404;'
            f'border-radius:4px;padding:10px 12px;margin:0 0 12px 0;">{esc(text)}</div>')


def table(caption: str, headers: list[str], rows: list[list[str]]) -> str:
    out = ['<div style="overflow-x:auto;">',
           '<table style="border-collapse:collapse;width:100%;text-align:center;">']
    if caption:
        out.append(f'<caption style="text-align:left;padding:0 0 8px 0;">{esc(caption)}</caption>')
    out.append('<thead><tr style="background-color:#f2f2f2;">')
    out += [f'<th scope="col" style="{CELL}">{esc(h)}</th>' for h in headers]
    out.append('</tr></thead><tbody>')
    for row in rows:
        out.append('<tr>')
        for i, cell in enumerate(row):
            colours = STATUS_STYLES.get(str(cell).strip().upper()) if i > 0 else None
            extra = f"font-weight:bold;background-color:{colours[0]};color:{colours[1]};" if colours else ""
            out.append(f'<td style="{CELL}{extra}">{esc(cell)}</td>')
        out.append('</tr>')
    out.append('</tbody></table></div>')
    return "\n".join(out)


def fmt_day(d: date) -> str:
    return d.strftime("%A %d-%m-%y")


def render_headline(content, status, label_date, notes, updated) -> str:
    bg, fg = STATUS_STYLES.get(status, STATUS_STYLES["UNAVAILABLE"])
    parts = [f'<div style="{BLOCK}">'] + [banner(n) for n in notes]
    if status != "UNAVAILABLE":
        parts.append(f'<p style="margin:0 0 6px 0;font-size:16px;">{esc(content["headline_label"])} '
                     f'<strong>{esc(label_date.strftime("%A, %d %B %Y"))}</strong>:</p>')
    parts += [
        '<p style="margin:12px 0;text-align:center;">'
        f'<span style="display:inline-block;padding:8px 28px;border-radius:8px;font-size:40px;'
        f'font-weight:bold;background-color:{bg};color:{fg};">{esc(status)}</span></p>',
        f'<p style="margin:0 0 6px 0;font-size:16px;">{esc(content["headline_caption"])}</p>',
        f'<p style="margin:0;font-size:13px;color:#555555;">{esc(updated)}</p>',
        '</div>',
    ]
    return "\n".join(parts)


def render_history(content, observed: list[Row]) -> str:
    rows = [[fmt_day(r.date), r.overall, r.ec, r.ie] for r in observed[-cfg.TABLE_DAYS:][::-1]]
    return table(content["history_caption"], content["table_headers"], rows)


def render_forecast(content, forecast: list[Row], detail: bool, issued: date | None = None) -> str:
    if detail:   # the full table, with E. coli and Enterococcus columns
        if not forecast:
            return f'<p style="{PARA}">Forecast not currently available.</p>'
        rows = [[fmt_day(r.date), r.overall, r.ec, r.ie] for r in forecast]
        return table(content["forecast_caption"], content["table_headers"], rows)
    return render_forecast_box(content, forecast, issued or date.today())


def render_status_key(content) -> str:
    return paragraphs(list(content["status_key"].values()))


def image_url(name: str) -> str:
    return f"{cfg.IMAGE_BASE_URL}{name}.png"


def render_graphs(content, names: list[str]) -> str:
    cells = [f'<div><img src="{esc(image_url(n))}" alt="{esc(content["charts"][n]["alt"])}" '
             'loading="lazy" style="max-width:100%;height:auto;display:block;margin:0 auto;"></div>'
             for n in names]
    return ('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));'
            'gap:16px;margin-bottom:24px;">\n' + "\n".join(cells) + '\n</div>')


def render_page(content, headline, forecast_html, spill_html, graphs_html, history_html,
                graph_start: date) -> str:
    start = graph_start.strftime("%d %B %Y").lstrip("0")
    block = lambda inner: f'<div style="{BLOCK}">\n{inner}\n</div>'  # noqa: E731
    return "\n".join([
        '<div style="font-family:Arial,sans-serif;max-width:900px;margin:0 auto;color:#222222;">',
        '<div style="text-align:center;margin-bottom:24px;">'
        f'<img src="{esc(content["logo_url"])}" alt="{esc(content["logo_alt"])}" '
        'style="max-width:240px;width:100%;height:auto;"></div>',
        block(paragraphs(content["announcement"])),
        headline,
        block(paragraphs(content["intro"]) + render_status_key(content)),
        block(paragraphs([content["forecast_intro"]])),
        forecast_html,
        f'<div style="margin-bottom:24px;">\n{spill_html}\n</div>',
        block(paragraphs([content["graphs_intro"].replace("{start}", start)])),
        graphs_html,
        block(paragraphs([content["history_intro"]])),
        history_html,
        block(paragraphs([content["disclaimer"]] + content["end"])),
        '</div>',
    ])


def wrap_document(body: str, title: str) -> str:
    return ('<!doctype html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{esc(title)}</title>\n</head>\n<body>\n{body}\n</body>\n</html>\n')


# --------------------------------------------------------------------------
# Recent-days box and spill status (each written to its own file)
# --------------------------------------------------------------------------
STATUS_ORDER = ["EXCELLENT", "GOOD", "SUFFICIENT", "POOR", "SPILLING"]
CARD = ("border:2px solid #333333;border-radius:8px;padding:14px 16px;max-width:420px;margin:0 auto;"
        "font-family:Arial,sans-serif;line-height:1.5;font-size:15px;color:#222222;")


def chip(status: str, big: bool = False) -> str:
    bg, fg = STATUS_STYLES.get(status, STATUS_STYLES["UNAVAILABLE"])
    size = "font-size:22px;padding:6px 16px;" if big else "min-width:110px;padding:3px 10px;"
    return (f'<span style="display:inline-block;text-align:center;border-radius:4px;font-weight:bold;'
            f'{size}background-color:{bg};color:{fg};">{esc(status)}</span>')


def day_row(label: str, status: str) -> str:
    """One line of a card: the day on the left, its status chip on the right."""
    return ('<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;'
            'padding:6px 0;border-top:1px solid #dddddd;">'
            f'<span>{esc(label)}</span>{chip(status)}</div>')


def render_recent_summary(content, observed: list[Row], today: date, n: int) -> str:
    """The last n modelled days, starting from yesterday and working backwards."""
    c = content["recent_summary"]
    rows = [r for r in observed if r.date < today][-n:][::-1]
    out = [f'<div style="{CARD}">',
           f'<p style="margin:0 0 2px 0;font-size:18px;font-weight:bold;">{esc(c["title"].format(n=n))}</p>',
           f'<p style="margin:0 0 10px 0;font-size:13px;color:#555555;">{esc(c["subtitle"])}</p>']
    if not rows:
        out.append(banner(c["none"]))
    else:
        if rows[0].date != today - timedelta(1):
            out.append(banner(c["late_note"].format(date=fmt_day(rows[0].date))))
        out += [day_row(fmt_day(r.date), r.overall) for r in rows]
        counts = [f"{sum(r.overall == s for r in rows)} {s}" for s in STATUS_ORDER
                  if any(r.overall == s for r in rows)]
        out.append('<p style="margin:10px 0 0 0;font-size:13px;color:#555555;">'
                   + " &middot; ".join(esc(x) for x in counts) + '</p>')
    out.append('</div>')
    return "\n".join(out)


QUALITY_RANK = ["EXCELLENT", "GOOD", "SUFFICIENT", "POOR"]


def quality_status(row: Row) -> str:
    """The water-quality grade alone: the worse of the E. coli and Enterococcus grades. Unlike
    row.overall it is never SPILLING - the spill status box is the up-to-date source for that."""
    try:
        return max(row.ec, row.ie, key=QUALITY_RANK.index)
    except ValueError:                       # an unexpected status text: fall back rather than crash
        return row.overall


def fmt_long_date(d: date) -> str:
    return f"{d:%A} {d.day} {d:%B %Y}"          # Monday 21 December 2026 (no leading zero)


def render_forecast_box(content, forecast: list[Row], issued: date) -> str:
    """The forecast days, soonest first, in the same card style as the recent summary. The title
    says when the forecast was issued; with no forecast to show it falls back to a plain title,
    since an issue date would be misleading."""
    c = content["forecast_box"]
    title = c["title"].format(date=fmt_long_date(issued)) if forecast else c["title_unavailable"]
    out = [f'<div style="{CARD}">',
           f'<p style="margin:0 0 2px 0;font-size:18px;font-weight:bold;">{esc(title)}</p>']
    if not forecast:
        out.append(banner(c["none"]))
    else:
        out.append(f'<p style="margin:0 0 10px 0;font-size:13px;color:#555555;">{esc(c["subtitle"])}</p>')
        out += [day_row(fmt_day(r.date), quality_status(r)) for r in forecast]
    out.append('</div>')
    return "\n".join(out)


def local_tz():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("Europe/London")
    except Exception:  # no tz database: fall back to UTC (and say so via %Z)
        return UTC


def fmt_dt(dt: datetime) -> str:
    return dt.astimezone(local_tz()).strftime("%A %d %B %Y at %H:%M %Z")


def fmt_duration(td: timedelta) -> str:
    """Two largest non-zero units, e.g. '3 hours 20 minutes', '1 day 4 hours'."""
    minutes = int(td.total_seconds() // 60)
    if minutes < 1:
        return "less than a minute"
    parts = []
    for unit, size in (("day", 1440), ("hour", 60), ("minute", 1)):
        count, minutes = divmod(minutes, size)
        if count:
            parts.append(f"{count} {unit}{'s' if count != 1 else ''}")
    return " ".join(parts[:2])


class SpillInfo(NamedTuple):
    state: str                                   # "spilling" | "clear" | "unknown"
    start: datetime | None                       # start of the current spill, if known
    last: tuple[datetime, datetime] | None       # latest completed spill (start, end)


def summary_is_fresh(summary: dict) -> bool:
    try:
        generated = datetime.fromisoformat(summary["generated_at"])
        return (datetime.now(UTC) - generated).total_seconds() <= cfg.STALE_AFTER_HOURS * 3600
    except (KeyError, ValueError, TypeError):
        return False


def spill_info_from(spilling: bool, start: datetime | None,
                    events: list[tuple[datetime, datetime]]) -> SpillInfo:
    """What the spill box shows for a known state. While spilling, 'previous' is the latest
    event that ended before this spill began (the in-progress event is not 'previous')."""
    if spilling:
        before = [e for e in events if start is None or e[1] < start]
        return SpillInfo("spilling", start, max(before, key=lambda e: e[1]) if before else None)
    return SpillInfo("clear", None, max(events, key=lambda e: e[1]) if events else None)


def spill_info(summary: dict, events: list[tuple[datetime, datetime]]) -> SpillInfo:
    """Never claims 'not spilling' unless the overflow status was actually read recently."""
    start = None
    if summary.get("spill_start"):
        try:
            start = datetime.fromisoformat(summary["spill_start"])
        except ValueError:
            pass
    if summary_is_fresh(summary) and summary.get("spill_status_ok", False):
        return spill_info_from(bool(summary.get("spilling_now")), start, events)
    completed = sorted((e for e in events if e[0] != start), key=lambda e: e[1])
    return SpillInfo("unknown", None, completed[-1] if completed else None)


def render_spill_status(content, info: SpillInfo, history_known: bool,
                        checked: datetime | None = None) -> str:
    """Absolute times only (no '3 hours ago'), so the text stays correct until the status
    changes. `checked` is when the overflow status was last read; it is shown only when a
    status was actually read (never on STATUS UNAVAILABLE)."""
    c = content["spill"]

    def describe(template: str) -> str:
        s, e = info.last
        return c[template].format(start=fmt_dt(s), end=fmt_dt(e), duration=fmt_duration(e - s))

    if info.state == "spilling":
        label, (bg, fg) = c["headline_spilling"], STATUS_STYLES["SPILLING"]
        lines = [c["spilling_since"].format(subject=c["subject"], start=fmt_dt(info.start))
                 if info.start else c["spilling_no_start"].format(subject=c["subject"])]
        if info.last:
            lines.append(describe("previous_spill"))
    elif info.state == "clear":
        label, (bg, fg) = c["headline_clear"], ("#f2f2f2", "#222222")
        lines = [c["not_spilling"].format(subject=c["subject"])]
        lines.append(describe("last_spill") if info.last
                     else c["no_spills"] if history_known else c["no_history"])
    else:
        label, (bg, fg) = c["headline_unknown"], STATUS_STYLES["UNAVAILABLE"]
        lines = [c["unknown"]] + ([describe("last_recorded")] if info.last else [])

    return "\n".join([
        f'<div style="{CARD}">',
        f'<p style="margin:0 0 10px 0;font-size:18px;font-weight:bold;">{esc(c["title"])}</p>',
        f'<p style="margin:0 0 12px 0;text-align:center;"><span style="display:inline-block;padding:6px 16px;'
        f'border-radius:6px;font-size:22px;font-weight:bold;background-color:{bg};color:{fg};'
        f'border:1px solid #333333;">{esc(label)}</span></p>',
        *[f'<p style="margin:0 0 8px 0;">{esc(line)}</p>' for line in lines],
        *([f'<p style="margin:12px 0 0 0;font-size:13px;color:#555555;">'
           f'{esc(c["checked"].format(when=fmt_dt(checked)))}</p>']
          if checked and info.state != "unknown" else []),
        '</div>',
    ])


# --------------------------------------------------------------------------
# Graphs
# --------------------------------------------------------------------------
def draw_chart(path, title: str, obs: list[tuple[date, float]], fc: list[tuple[date, float]],
               thresholds: tuple[float, ...], kind: str) -> None:
    """kind 'p95': bands for Excellent / Good. kind 'p90': the Sufficient/Poor limit."""
    import matplotlib                     # imported here, not at the top, so that importing this
    matplotlib.use("Agg")                 # module (e.g. from stormlog.py) does not need matplotlib
    import matplotlib.pyplot as plt
    from matplotlib.ticker import NullFormatter, ScalarFormatter

    fig, ax = plt.subplots(figsize=(8, 4.5))
    top = max([v for _, v in obs + fc] + list(thresholds)) * 1.6
    bottom = 1.0 if cfg.LOG_SCALE else 0.0
    if kind == "p95":
        low, high = thresholds
        spans = [(bottom, low, STATUS_STYLES["EXCELLENT"][0], "Excellent"),
                 (low, high, STATUS_STYLES["GOOD"][0], "Good"),
                 (high, top, "#e2e3e5", "Sufficient or Poor (see 90th percentile)")]
    else:
        (limit,) = thresholds
        spans = [(bottom, limit, STATUS_STYLES["SUFFICIENT"][0], "Sufficient or better"),
                 (limit, top, STATUS_STYLES["POOR"][0], "Poor")]
    for lo, hi, colour, label in spans:
        ax.axhspan(lo, hi, color=colour, label=label, zorder=0)
    for t in thresholds:
        ax.axhline(t, color="#555555", linestyle=":", linewidth=1)

    ax.plot([d for d, _ in obs], [v for _, v in obs], color="#1f4e79", linewidth=1.6,
            label="Modelled", zorder=3)
    if fc:  # dashed continuation from the last observed day
        joined = [obs[-1]] + fc
        ax.plot([d for d, _ in joined], [v for _, v in joined], "--o", color="#1f4e79",
                markersize=4, linewidth=1.4, label="Forecast", zorder=3)

    if cfg.LOG_SCALE:
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(ScalarFormatter())
        ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_ylim(bottom, top)
    ax.set_title(title, fontsize=11)
    ax.set_ylabel("Colony forming units per 100 ml")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=3, fontsize=8, frameon=False)
    fig.autofmt_xdate()

    tmp = f"{path}.tmp"
    fig.savefig(tmp, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    os.replace(tmp, path)


def draw_charts(content, observed: list[Row], forecast: list[Row]) -> list[str]:
    observed = observed[-cfg.GRAPH_DAYS:]
    if not observed:
        return []
    bands = cfg.BANDS[cfg.BATHING_WATER_TYPE]
    specs = [("ecoli_95th", "ec95", "ecoli", "p95"), ("ie_95th", "ie95", "ie", "p95"),
             ("ecoli_90th", "ec90", "ecoli", "p90"), ("ie_90th", "ie90", "ie", "p90")]
    cfg.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    for name, field, key, kind in specs:
        b = bands[key]
        thresholds = (b.excellent, b.good) if kind == "p95" else (b.sufficient,)
        draw_chart(cfg.REPORT_DIR / f"{name}.png", content["charts"][name]["title"],
                   [(r.date, max(getattr(r, field), 1.0)) for r in observed],
                   [(r.date, max(getattr(r, field), 1.0)) for r in forecast],
                   thresholds, kind)
    return [s[0] for s in specs]


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def build(today: date, full_page: bool = False, charts: bool = True,
          recent_days: int | None = None) -> None:
    with open(cfg.CONTENT_JSON, encoding="utf-8") as f:
        content = json.load(f)
    summary = storage.read_summary(cfg.SUMMARY_JSON)
    observed = read_status(cfg.STATUS_CSV)
    forecast = ([r for r in read_status(cfg.STATUS_FUTURE_CSV) if r.date >= today]
                if summary.get("forecast_ok") else [])

    status, label_date, notes = choose_headline(today, summary, observed, forecast)
    try:   # the forecast was produced by main.py on this date (normally today)
        issued = date.fromisoformat(summary["today"])
    except (KeyError, ValueError, TypeError):
        issued = today
    log.info("headline: %s (%s)%s", status, label_date, f" notes: {notes}" if notes else "")

    try:
        from zoneinfo import ZoneInfo
        local = datetime.fromisoformat(summary["generated_at"]).astimezone(ZoneInfo("Europe/London"))
        updated = "Last updated: " + local.strftime("%d %b %Y, %H:%M")
    except Exception:  # missing summary, bad timestamp or no tz database
        updated = "Last updated: unknown"

    names = draw_charts(content, observed, forecast) if charts else list(content["charts"])
    headline = render_headline(content, status, label_date, notes, updated)
    history = render_history(content, observed) if observed else ""
    graphs = render_graphs(content, names) if names else ""

    now = datetime.now(UTC)
    box = render_recent_summary(content, observed, today, recent_days or cfg.RECENT_SUMMARY_DAYS)
    try:   # when main.py last read the live overflow status
        checked = datetime.fromisoformat(summary["generated_at"])
    except (KeyError, ValueError, TypeError):
        checked = None
    spill = render_spill_status(content, spill_info(summary, storage.read_overflow_events(cfg.STORM_CSV)),
                                history_known=cfg.STORM_CSV.exists(), checked=checked)
    graph_start = observed[-cfg.GRAPH_DAYS:][0].date if observed else cfg.REPORTING_START

    page = render_page(content, headline, render_forecast(content, forecast, False, issued),
                       spill, graphs, history, graph_start)
    if full_page:
        page = wrap_document(page, "WET - Waterhead water quality")
    standalone = (lambda body, title: wrap_document(body, title)) if full_page else (lambda body, title: body)

    files = {
        "recent_summary.html": standalone(box, "WET - recent water quality"),
        "spill_status.html": standalone(spill, "WET - storm overflow status"),
        "status_report.html": page,
        "headline.html": headline,
        "history_table.html": f'<div style="font-family:Arial,sans-serif;max-width:900px;margin:0 auto;">{history}</div>',
        "forecast_table.html": standalone(render_forecast(content, forecast, False, issued),
                                          "WET - water quality forecast"),
        "forecast_detail.html": f'<div style="font-family:Arial,sans-serif;max-width:900px;margin:0 auto;">'
                                f'{render_forecast(content, forecast, detail=True)}</div>',
    }
    for name, text in files.items():
        storage.atomic_write(cfg.REPORT_DIR / name, text)
    log.info("wrote %d files to %s", len(files) + len(names), cfg.REPORT_DIR)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--full-page", action="store_true", help="wrap status_report.html as a complete document")
    parser.add_argument("--no-charts", action="store_true", help="skip regenerating the graphs")
    parser.add_argument("--recent-days", type=int, default=None,
                        help="days in the recent-summary box (default from config)")
    parser.add_argument("--today", type=date.fromisoformat, default=None, help="override today's date (testing)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    build(args.today or date.today(), full_page=args.full_page, charts=not args.no_charts,
          recent_days=args.recent_days)
