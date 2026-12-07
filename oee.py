#!/usr/bin/env python3
"""OEE shift report.

Turns a shift-level CSV into availability, performance, quality and OEE,
plus a plain-text read on where the biggest loss sits. Standard library only.

Usage:
    python3 oee.py sample_shift.csv
    python3 oee.py sample_shift.csv --csv report.csv
    python3 oee.py sample_shift.csv --json
    python3 oee.py --selftest
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from dataclasses import dataclass

DEMO_CSV = """date,shift,line,planned_minutes,downtime_minutes,ideal_cycle_seconds,units_produced,units_rejected
2026-11-23,A,Extrusion-1,480,64,14,1685,38
2026-11-23,B,Extrusion-1,480,41,14,1792,22
2026-11-24,A,Extrusion-1,480,88,14,1541,47
2026-11-24,B,Extrusion-1,480,35,14,1826,19
2026-11-25,A,Extrusion-1,480,52,14,1758,29
2026-11-25,B,Extrusion-1,480,29,14,1864,17
"""

REQUIRED = [
    "date",
    "shift",
    "planned_minutes",
    "downtime_minutes",
    "ideal_cycle_seconds",
    "units_produced",
    "units_rejected",
]


@dataclass
class Shift:
    date: str
    shift: str
    line: str
    planned: float
    downtime: float
    ideal_cycle: float
    produced: float
    rejected: float

    @property
    def run_time(self) -> float:
        return max(self.planned - self.downtime, 0.0)

    @property
    def good(self) -> float:
        return max(self.produced - self.rejected, 0.0)

    @property
    def availability(self) -> float:
        return self.run_time / self.planned if self.planned else 0.0

    @property
    def performance(self) -> float:
        ideal_minutes = self.ideal_cycle * self.produced / 60.0
        return ideal_minutes / self.run_time if self.run_time else 0.0

    @property
    def quality(self) -> float:
        return self.good / self.produced if self.produced else 0.0

    @property
    def oee(self) -> float:
        return self.availability * self.performance * self.quality


def load_stream(handle, label: str) -> list[Shift]:
    shifts: list[Shift] = []
    if True:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        missing = [name for name in REQUIRED if name not in fields]
        if missing:
            raise SystemExit("missing column(s): " + ", ".join(missing))
        for row in reader:
            shifts.append(
                Shift(
                    date=(row.get("date") or "").strip(),
                    shift=(row.get("shift") or "").strip(),
                    line=(row.get("line") or "").strip(),
                    planned=float(row["planned_minutes"]),
                    downtime=float(row["downtime_minutes"]),
                    ideal_cycle=float(row["ideal_cycle_seconds"]),
                    produced=float(row["units_produced"]),
                    rejected=float(row["units_rejected"]),
                )
            )
    if not shifts:
        raise SystemExit("no data rows in " + label)
    return shifts


def load(path: str) -> list[Shift]:
    with open(path, newline="", encoding="utf-8") as handle:
        return load_stream(handle, path)


def warnings_for(shift: Shift) -> list[str]:
    notes: list[str] = []
    label = f"{shift.date} {shift.shift}".strip()
    if shift.planned <= 0:
        notes.append(f"{label}: planned minutes are zero, availability cannot be read")
    if shift.downtime > shift.planned:
        notes.append(f"{label}: downtime exceeds planned time")
    if shift.rejected > shift.produced:
        notes.append(f"{label}: rejected units exceed units produced")
    if shift.performance > 1.0:
        notes.append(
            f"{label}: performance above 100%, the ideal cycle time is probably too short"
        )
    if shift.oee > 0.95:
        notes.append(f"{label}: OEE above 95%, check that the inputs are real measurements")
    return notes


def totals(shifts: list[Shift]) -> dict[str, float]:
    planned = sum(s.planned for s in shifts)
    downtime = sum(s.downtime for s in shifts)
    run = sum(s.run_time for s in shifts)
    produced = sum(s.produced for s in shifts)
    rejected = sum(s.rejected for s in shifts)
    good = sum(s.good for s in shifts)
    ideal_minutes = sum(s.ideal_cycle * s.produced / 60.0 for s in shifts)

    availability = run / planned if planned else 0.0
    performance = ideal_minutes / run if run else 0.0
    quality = good / produced if produced else 0.0
    cycle_minutes = ideal_minutes / produced if produced else 0.0

    return {
        "planned_minutes": planned,
        "downtime_minutes": downtime,
        "run_minutes": run,
        "units_produced": produced,
        "units_rejected": rejected,
        "units_good": good,
        "ideal_minutes": ideal_minutes,
        "availability": availability,
        "performance": performance,
        "quality": quality,
        "oee": availability * performance * quality,
        "availability_loss_minutes": downtime,
        "performance_loss_minutes": max(run - ideal_minutes, 0.0),
        "quality_loss_minutes": rejected * cycle_minutes,
    }


def verdict(t: dict[str, float]) -> str:
    losses = {
        "availability": t["availability_loss_minutes"],
        "performance": t["performance_loss_minutes"],
        "quality": t["quality_loss_minutes"],
    }
    worst = max(losses, key=losses.get)
    share = losses[worst] / t["planned_minutes"] * 100 if t["planned_minutes"] else 0.0
    if losses[worst] < 1:
        return "Losses are negligible across the period."
    if worst == "availability":
        return (
            f"Biggest loss is availability: {losses[worst]:.0f} min of stoppage, "
            f"{share:.1f}% of planned time. Start with the top downtime reason."
        )
    if worst == "performance":
        return (
            f"Biggest loss is performance: {losses[worst]:.0f} min of speed loss, "
            f"{share:.1f}% of planned time. Check micro-stops and cycle-time creep."
        )
    return (
        f"Biggest loss is quality: {losses[worst]:.0f} min of scrap, "
        f"{share:.1f}% of planned time. Start with the top defect mode."
    )


def render(shifts: list[Shift]) -> str:
    header = (
        f"{'Date':<12}{'Shift':<7}{'Line':<13}{'Plan':>6}{'Down':>6}{'Run':>6}"
        f"{'Prod':>7}{'Rej':>6}{'A%':>7}{'P%':>7}{'Q%':>7}{'OEE%':>7}"
    )
    lines = [header, "-" * len(header)]
    for s in shifts:
        lines.append(
            f"{s.date:<12}{s.shift:<7}{s.line:<13}{s.planned:>6.0f}{s.downtime:>6.0f}"
            f"{s.run_time:>6.0f}{s.produced:>7.0f}{s.rejected:>6.0f}"
            f"{s.availability * 100:>7.1f}{s.performance * 100:>7.1f}"
            f"{s.quality * 100:>7.1f}{s.oee * 100:>7.1f}"
        )

    t = totals(shifts)
    lines.append("")
    lines.append(f"Period: {len(shifts)} shift(s)")
    lines.append(
        f"  Availability {t['availability'] * 100:5.1f}%   "
        f"Performance {t['performance'] * 100:5.1f}%   "
        f"Quality {t['quality'] * 100:5.1f}%"
    )
    lines.append(f"  OEE {t['oee'] * 100:5.1f}%")
    lines.append(
        f"  Good units {t['units_good']:.0f} of {t['units_produced']:.0f}   "
        f"rejected {t['units_rejected']:.0f}"
    )
    lines.append("")
    lines.append("Losses against planned time:")
    lines.append(f"  availability {t['availability_loss_minutes']:7.0f} min")
    lines.append(f"  performance  {t['performance_loss_minutes']:7.0f} min")
    lines.append(f"  quality      {t['quality_loss_minutes']:7.0f} min")
    lines.append("")
    lines.append(verdict(t))

    notes: list[str] = []
    for s in shifts:
        notes.extend(warnings_for(s))
    if notes:
        lines.append("")
        lines.append("Checks:")
        lines.extend("  - " + note for note in notes)
    return "\n".join(lines)


def selftest() -> None:
    base = Shift("2026-01-01", "A", "L1", 480, 60, 12, 1800, 90)
    assert abs(base.availability - 0.875) < 1e-9
    assert abs(base.performance - 0.857142857) < 1e-6
    assert abs(base.quality - 0.95) < 1e-9
    assert abs(base.oee - 0.7125) < 1e-6

    clean = Shift("2026-01-02", "A", "L1", 480, 0, 12, 2400, 0)
    assert abs(clean.oee - 1.0) < 1e-9
    assert any("95%" in note for note in warnings_for(clean))

    fast = Shift("2026-01-03", "A", "L1", 480, 0, 10, 3000, 0)
    assert fast.performance > 1.0
    assert any("above 100%" in note for note in warnings_for(fast))

    demo = load_stream(io.StringIO(DEMO_CSV), "demo")
    assert len(demo) == 6
    assert abs(totals(demo)["oee"] - 0.8340046296296296) < 1e-9

    print("selftest ok")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Shift-level OEE report")
    parser.add_argument("csv_path", nargs="?", help="shift data CSV")
    parser.add_argument("--demo", action="store_true", help="run against the built-in demo rows")
    parser.add_argument("--csv", dest="out_csv", help="also write the per-shift figures to this CSV")
    parser.add_argument("--json", action="store_true", help="print the period figures as JSON")
    parser.add_argument("--selftest", action="store_true", help="run the built-in checks and exit")
    args = parser.parse_args(argv)

    if args.selftest:
        selftest()
        return 0
    if args.demo:
        shifts = load_stream(io.StringIO(DEMO_CSV), "built-in demo data")
    elif args.csv_path:
        shifts = load(args.csv_path)
    else:
        parser.error("give a CSV path, or --demo, or --selftest")

    if args.json:
        payload = totals(shifts)
        payload["shifts"] = [
            {
                "date": s.date,
                "shift": s.shift,
                "line": s.line,
                "availability": round(s.availability, 4),
                "performance": round(s.performance, 4),
                "quality": round(s.quality, 4),
                "oee": round(s.oee, 4),
            }
            for s in shifts
        ]
        print(json.dumps(payload, indent=2))
    else:
        print(render(shifts))

    if args.out_csv:
        with open(args.out_csv, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                ["date", "shift", "line", "availability", "performance", "quality", "oee"]
            )
            for s in shifts:
                writer.writerow(
                    [
                        s.date,
                        s.shift,
                        s.line,
                        f"{s.availability:.4f}",
                        f"{s.performance:.4f}",
                        f"{s.quality:.4f}",
                        f"{s.oee:.4f}",
                    ]
                )
    return 0


if __name__ == "__main__":
    sys.exit(main())
