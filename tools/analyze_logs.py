#!/usr/bin/env python3
"""Analyze Stitch observability logs to find slow / frequent queries.

Reads the structured JSON events emitted by the Stitch observability loggers —
request summaries on ``stitch.core.observability.request`` and slow-query events on
``stitch.api.observability.query`` (one JSON object per line) — and prints two
reports:

  * QUERIES  - grouped by SQL statement: how often each runs and how much total
               time it costs. The query at the top of the "total time" ranking
               is the one to optimize first (slow x frequent).
  * ROUTES   - grouped by endpoint: request latency plus how many DB queries
               each request fires (a high average is an N+1 smell).

Input is tolerant: it accepts a clean ``.jsonl`` file, raw ``docker compose
logs`` output (the ``api-1 | `` prefix is stripped), or stdin. Non-JSON lines
are ignored, so you can point it straight at mixed log output.

Tag traffic with an ``X-Stitch-Perf-Scenario: <label>`` request header to compare
variants (data volume, query params, ...) with ``--group-by scenario``.

Examples:
    python3 tools/analyze_logs.py /tmp/stitch-events.jsonl
    docker compose logs --no-log-prefix api | python3 tools/analyze_logs.py -
    python3 tools/analyze_logs.py dump.jsonl --top 25 --sort count
    python3 tools/analyze_logs.py dump.jsonl --group-by scenario --baseline vol=1k
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field

# Strips a leading docker-compose service prefix like "api-1  | " or "api | ".
_DOCKER_PREFIX = re.compile(r"^[a-zA-Z0-9._-]+\s*\|\s*")


def _percentile(values: list[float], pct: float) -> float:
    """Nearest-rank percentile (pct in 0..100). values need not be sorted.

    Uses the textbook nearest-rank method: the smallest value at or below which
    at least ``pct`` percent of the data falls (rank = ceil(pct/100 * n)).
    """
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = math.ceil((pct / 100.0) * len(ordered))
    rank = min(max(rank, 1), len(ordered))
    return ordered[rank - 1]


def parse_events(lines) -> list[dict]:
    events: list[dict] = []
    for raw in lines:
        line = _DOCKER_PREFIX.sub("", raw.strip())
        if not line or not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("logger"), str):
            events.append(obj)
    return events


@dataclass
class Stat:
    key: str
    durations: list[float] = field(default_factory=list)
    # route-only extras
    db_counts: list[int] = field(default_factory=list)
    db_times: list[float] = field(default_factory=list)
    statuses: list[int] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.durations)

    @property
    def total(self) -> float:
        return sum(self.durations)

    @property
    def mean(self) -> float:
        return self.total / self.count if self.count else 0.0

    @property
    def p95(self) -> float:
        return _percentile(self.durations, 95)

    @property
    def maximum(self) -> float:
        return max(self.durations) if self.durations else 0.0


def _truncate(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


def _bar(value: float, peak: float, width: int = 24) -> str:
    if peak <= 0:
        return ""
    filled = int(round((value / peak) * width))
    return "█" * filled + "·" * (width - filled)


def _print_header(title: str) -> None:
    print(f"\n{title}")
    print("=" * len(title))


def report_queries(events: list[dict], top: int, sort_key: str, width: int) -> None:
    stats: dict[str, Stat] = {}
    for e in events:
        if not e.get("logger", "").endswith(".query"):
            continue
        stmt = e.get("statement", "<none>")
        dur = float(e.get("duration_ms") or 0.0)
        stats.setdefault(stmt, Stat(stmt)).durations.append(dur)

    if not stats:
        print(
            "\n(no query events found — run with LOG_ALL_QUERIES=true or a "
            "lower SLOW_QUERY_MS to capture queries)"
        )
        return

    sorters = {
        "total": lambda s: s.total,
        "count": lambda s: s.count,
        "p95": lambda s: s.p95,
        "max": lambda s: s.maximum,
        "mean": lambda s: s.mean,
    }
    # 'queries' (avg DB queries/request) is routes-only; fall back to total.
    effective = sort_key if sort_key in sorters else "total"
    ranked = sorted(stats.values(), key=sorters[effective], reverse=True)
    peak_total = ranked[0].total

    _print_header(f"QUERIES — top {min(top, len(ranked))} by {effective}")
    print(
        f"{'count':>7} {'total_ms':>11} {'mean':>8} {'p95':>8} {'max':>8}  "
        f"{'share':<24}  statement"
    )
    print("-" * (7 + 11 + 8 + 8 + 8 + 24 + 20))
    for s in ranked[:top]:
        print(
            f"{s.count:>7} {s.total:>11.1f} {s.mean:>8.1f} {s.p95:>8.1f} "
            f"{s.maximum:>8.1f}  {_bar(s.total, peak_total):<24}  "
            f"{_truncate(s.key, width)}"
        )


def report_routes(events: list[dict], top: int, sort_key: str, width: int) -> None:
    stats: dict[str, Stat] = {}
    for e in events:
        if not e.get("logger", "").endswith(".request"):
            continue
        route = e.get("route", "<none>")
        s = stats.setdefault(route, Stat(route))
        s.durations.append(float(e.get("duration_ms") or 0.0))
        s.db_counts.append(int(e.get("db_query_count") or 0))
        s.db_times.append(float(e.get("db_time_ms") or 0.0))
        s.statuses.append(int(e.get("status_code") or 0))

    if not stats:
        print("\n(no request events found)")
        return

    def avg_db(s: Stat) -> float:
        return sum(s.db_counts) / s.count if s.count else 0.0

    sorters = {
        "total": lambda s: s.total,
        "count": lambda s: s.count,
        "p95": lambda s: s.p95,
        "max": lambda s: s.maximum,
        "mean": lambda s: s.mean,
        "queries": avg_db,
    }
    key = sorters.get(sort_key, sorters["total"])
    ranked = sorted(stats.values(), key=key, reverse=True)

    _print_header(
        f"ROUTES — top {min(top, len(ranked))} by "
        f"{sort_key if sort_key in sorters else 'total'}"
    )
    print(
        f"{'reqs':>6} {'mean_ms':>8} {'p95_ms':>8} {'max_ms':>8} "
        f"{'avg_q':>6} {'max_q':>6} {'err%':>6}  route"
    )
    print("-" * (6 + 8 + 8 + 8 + 6 + 6 + 6 + 40))
    for s in ranked[:top]:
        flag = "  ⚠ N+1?" if avg_db(s) >= 10 else ""
        print(
            f"{s.count:>6} {s.mean:>8.1f} {s.p95:>8.1f} {s.maximum:>8.1f} "
            f"{avg_db(s):>6.1f} {max(s.db_counts, default=0):>6} {_error_rate(s):>5.1f}%  "
            f"{_truncate(s.key, width)}{flag}"
        )


def _scenario_of(event: dict) -> str:
    return event.get("scenario") or "(none)"


def _grouped_stats(
    events: list[dict], suffix: str, key_field: str
) -> dict[str, dict[str, Stat]]:
    """Bucket events as {primary_key: {scenario: Stat}}."""
    grouped: dict[str, dict[str, Stat]] = {}
    for e in events:
        if not e.get("logger", "").endswith(suffix):
            continue
        primary = e.get(key_field, "<none>")
        scenario = _scenario_of(e)
        by_scenario = grouped.setdefault(primary, {})
        stat = by_scenario.setdefault(scenario, Stat(scenario))
        stat.durations.append(float(e.get("duration_ms") or 0.0))
        stat.db_counts.append(int(e.get("db_query_count") or 0))
        stat.statuses.append(int(e.get("status_code") or 0))
    return grouped


def _error_rate(stat: Stat) -> float:
    """Percentage of requests that failed (status >= 400, incl. 401/403)."""
    failures = sum(1 for c in stat.statuses if c >= 400)
    return 100.0 * failures / stat.count if stat.count else 0.0


def _baseline_scenario(by_scenario: dict[str, Stat], baseline: str | None) -> str:
    if baseline and baseline in by_scenario:
        return baseline
    # Default: the fastest variant, so deltas read as "N× slower than best".
    return min(by_scenario.values(), key=lambda s: s.mean).key


def report_by_scenario(
    events: list[dict],
    *,
    suffix: str,
    key_field: str,
    label: str,
    top: int,
    width: int,
    baseline: str | None,
    show_db: bool,
) -> None:
    grouped = _grouped_stats(events, suffix, key_field)
    if not grouped:
        print(f"\n(no {label.lower()} events found)")
        return

    scenarios = {sc for sm in grouped.values() for sc in sm}
    if scenarios == {"(none)"}:
        print(
            f"\n{label}: no scenarios tagged — send requests with an "
            "'X-Stitch-Perf-Scenario: <label>' header to compare variants."
        )
        return

    ranked = sorted(
        grouped.items(),
        key=lambda kv: sum(s.total for s in kv[1].values()),
        reverse=True,
    )[:top]

    baseline_desc = (
        f"baseline = {baseline}" if baseline else "baseline = fastest variant"
    )
    _print_header(f"{label} by scenario — top {len(ranked)} ({baseline_desc})")
    for primary, by_scenario in ranked:
        print(f"\n{_truncate(primary, width)}")
        base = _baseline_scenario(by_scenario, baseline)
        base_mean = by_scenario[base].mean
        extra = f" {'avg_q':>6} {'err%':>6}" if show_db else ""
        print(
            f"  {'scenario':<24} {'count':>7} {'mean':>8} {'p95':>8} "
            f"{'total_ms':>10}{extra} {'vs base':>9}"
        )
        for sc in sorted(by_scenario):
            s = by_scenario[sc]
            ratio = (s.mean / base_mean) if base_mean else 0.0
            avg_q = (sum(s.db_counts) / s.count) if (show_db and s.count) else 0.0
            extra_val = f" {avg_q:>6.1f} {_error_rate(s):>5.1f}%" if show_db else ""
            tag = "  ← base" if sc == base else ""
            print(
                f"  {_truncate(sc, 24):<24} {s.count:>7} {s.mean:>8.1f} "
                f"{s.p95:>8.1f} {s.total:>10.1f}{extra_val} {ratio:>7.2f}×{tag}"
            )


def summarize(events: list[dict]) -> None:
    reqs = [e for e in events if e.get("logger", "").endswith(".request")]
    queries = [e for e in events if e.get("logger", "").endswith(".query")]
    times = sorted(e["ts"] for e in events if e.get("ts"))
    _print_header("SUMMARY")
    print(f"events parsed : {len(events)}")
    print(f"requests      : {len(reqs)}")
    print(f"queries logged: {len(queries)}")
    if times:
        print(f"time range    : {times[0]}  ->  {times[-1]}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("path", help="JSONL file, or '-' for stdin")
    parser.add_argument("--top", type=int, default=15, help="rows per report")
    parser.add_argument(
        "--sort",
        default="total",
        choices=["total", "count", "p95", "max", "mean", "queries"],
        help="ranking metric (queries=avg DB queries/request, routes only)",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=90,
        help="max characters for statement/route column",
    )
    parser.add_argument("--queries-only", action="store_true")
    parser.add_argument("--routes-only", action="store_true")
    parser.add_argument(
        "--group-by",
        choices=["scenario"],
        help="compare variants tagged via the X-Stitch-Perf-Scenario header, "
        "broken down per query/route",
    )
    parser.add_argument(
        "--baseline",
        help="scenario to use as the 1.0× baseline (default: fastest variant)",
    )
    args = parser.parse_args(argv)

    if args.path == "-":
        events = parse_events(sys.stdin)
    else:
        with open(args.path, encoding="utf-8") as fh:
            events = parse_events(fh)

    if not events:
        print("No events found. Is this a stitch observability log?", file=sys.stderr)
        return 1

    summarize(events)
    if args.group_by == "scenario":
        if not args.routes_only:
            report_by_scenario(
                events,
                suffix=".query",
                key_field="statement",
                label="QUERIES",
                top=args.top,
                width=args.width,
                baseline=args.baseline,
                show_db=False,
            )
        if not args.queries_only:
            report_by_scenario(
                events,
                suffix=".request",
                key_field="route",
                label="ROUTES",
                top=args.top,
                width=args.width,
                baseline=args.baseline,
                show_db=True,
            )
    else:
        if not args.routes_only:
            report_queries(events, args.top, args.sort, args.width)
        if not args.queries_only:
            report_routes(events, args.top, args.sort, args.width)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
