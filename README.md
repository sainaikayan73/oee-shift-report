# OEE Shift Report

A small Python tool that turns shift-level production data into an OEE reading you can act on:
availability, performance, quality, and where the biggest loss in the period actually sits.

No dependencies. One file. Standard library only.

## Why it exists

Most OEE numbers on a shop floor live in a spreadsheet nobody trusts twice, and the number alone
rarely says what to fix. This tool takes a plain CSV of shifts and answers three questions in one
run:

- What was OEE for the period, and how did each shift do?
- Which of the three losses (stoppage, speed, scrap) is eating the most planned time?
- Does the input data look sane, or is a cycle time or a rejection count wrong?

## Quick start

```bash
git clone https://github.com/sainaikayan73/oee-shift-report.git
cd oee-shift-report
python3 oee.py --demo
```

`--demo` runs against six built-in rows so you can see the output shape before touching your own
data. Point it at a real file the same way:

```bash
python3 oee.py my_shifts.csv
```

Other options:

```bash
python3 oee.py my_shifts.csv --json          # period figures as JSON
python3 oee.py my_shifts.csv --csv out.csv   # per-shift figures to a CSV
python3 oee.py --selftest                    # built-in checks
```

Requires Python 3.9 or newer.

## Input format

One row per shift. Column names are fixed; `line` is optional and used to separate assets.

| Column | Meaning |
| --- | --- |
| `date` | Shift date, `YYYY-MM-DD` |
| `shift` | Shift label, for example `A` or `B` |
| `line` | Asset or line name (optional) |
| `planned_minutes` | Planned production time for the shift |
| `downtime_minutes` | Stoppage time inside the planned time |
| `ideal_cycle_seconds` | Ideal seconds per unit at nameplate speed |
| `units_produced` | Total units made, good plus rejected |
| `units_rejected` | Units scrapped or reworked |

```csv
date,shift,line,planned_minutes,downtime_minutes,ideal_cycle_seconds,units_produced,units_rejected
2026-11-23,A,Extrusion-1,480,64,14,1685,38
```

## How it calculates

Per shift:

- Run time = planned time - downtime
- Availability = run time / planned time
- Performance = (ideal cycle x units produced) / run time
- Quality = good units / units produced
- OEE = availability x performance x quality

Period totals are weighted by real minutes and units rather than averaged across shifts, so a short
shift cannot distort the period figure. Losses are converted to minutes so the three are comparable:

- Availability loss = downtime minutes
- Performance loss = run time - ideal minutes for what was produced
- Quality loss = rejected units x average ideal cycle

## Example output

`python3 oee.py --demo`:

```
Date        Shift  Line           Plan  Down   Run   Prod   Rej     A%     P%     Q%   OEE%
-------------------------------------------------------------------------------------------
2026-11-23  A      Extrusion-1     480    64   416   1685    38   86.7   94.5   97.7   80.1
2026-11-23  B      Extrusion-1     480    41   439   1792    22   91.5   95.2   98.8   86.0
2026-11-24  A      Extrusion-1     480    88   392   1541    47   81.7   91.7   97.0   72.6
2026-11-24  B      Extrusion-1     480    35   445   1826    19   92.7   95.7   99.0   87.8
2026-11-25  A      Extrusion-1     480    52   428   1758    29   89.2   95.8   98.4   84.0
2026-11-25  B      Extrusion-1     480    29   451   1864    17   94.0   96.4   99.1   89.8

Period: 6 shift(s)
  Availability  89.3%   Performance  95.0%   Quality  98.4%
  OEE  83.4%
  Good units 10294 of 10466   rejected 172

Losses against planned time:
  availability     309 min
  performance      129 min
  quality           40 min

Biggest loss is availability: 309 min of stoppage, 10.7% of planned time. Start with the top downtime reason.
```

## Sanity checks

The tool flags inputs that usually mean the data is wrong rather than the plant is excellent:
performance above 100% (ideal cycle too short), OEE above 95% (suspect measurements), downtime
greater than planned time, rejected above produced. It prints them under `Checks:` instead of
quietly producing a confident number.

## Note on the demo data

The rows behind `--demo` are invented to show the output shape. They are not measurements from any
real plant.

## ملخص بالعربية

أداة صغيرة بلغة بايثون تحوّل بيانات الورديات في ملف CSV إلى تقرير OEE واضح: الجاهزية والأداء
والجودة، مع تحديد أكبر خسارة في الفترة (توقفات أم سرعة أم تالف) محسوبة بالدقائق. تعمل بدون أي
مكتبات خارجية، وتنبّه إذا كانت المدخلات غير منطقية مثل أداء أعلى من 100%. أمر `--demo` يعرض
النتيجة على بيانات توضيحية فقط، وليست قياسات حقيقية.

## License

MIT. See [LICENSE](LICENSE).
