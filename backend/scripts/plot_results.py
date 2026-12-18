from __future__ import annotations

import argparse
import json
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

RESULTS_DIR = Path(__file__).resolve().parents[2] / "eval" / "results"
METRICS = (
    ("hit@1", "Hit@1"),
    ("hit@3", "Hit@3"),
    ("unanswerable_abstention_rate", "Unanswerable Abstention"),
    ("citation_presence_rate", "Citation Presence"),
    ("numeric_grounding_rate", "Numeric Grounding"),
    ("avg_fact_coverage", "Mean Fact Coverage"),
    ("reliability_pass_rate", "Reliability Passes"),
)
STYLES = """
:root { color-scheme: light; font: 15px system-ui, sans-serif; color: #16263a;
        background: #f1f5f9; }
body { margin: 0; }
main { max-width: 1200px; margin: auto; padding: clamp(14px, 3vw, 36px); }
h1 { margin-bottom: .4rem; }
p { line-height: 1.55; color: #40526b; }
.chart { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr));
         gap: 16px; }
.metric, .summary { background: #fff; border: 1px solid #d7e0ea; border-radius: 10px;
                    padding: 16px; }
.metric h2 { font-size: 1rem; margin: 0 0 12px; }
.axis, .bar-row { display: grid; grid-template-columns: 2rem minmax(0, 1fr) 4.65rem;
                  align-items: center; gap: 6px; }
.axis { color: #475569; font-size: .72rem; margin-bottom: 4px; }
.ticks { display: flex; justify-content: space-between; }
.bar-row { font: .75rem ui-monospace, monospace; padding: 2px 0; }
.track { height: 12px; position: relative; border-right: 1px solid #d9e2ec;
         background: repeating-linear-gradient(to right, #d9e2ec 0 1px,
                     transparent 1px 25%); }
.fill { display: block; height: 100%; border-radius: 0 3px 3px 0; }
.bar-row:focus-visible { outline: 2px solid #2058a3; }
.value { text-align: right; }
.summary { margin-top: 20px; overflow-x: auto; }
table { width: 100%; border-collapse: collapse; text-align: left; }
th, td { padding: 9px 10px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }
td a { color: #2058a3; }
.hash { overflow-wrap: anywhere; }
small { display: block; color: #475569; }
"""


def legacy_count(
    rows: list[dict[str, Any]], metric: str
) -> tuple[int | float, int] | None:
    if metric.startswith("hit@"):
        eligible = [row for row in rows if row.get("answerable") is True]
        field = metric
    elif metric == "unanswerable_abstention_rate":
        eligible = [row for row in rows if row.get("answerable") is False]
        field = "abstained"
    elif metric == "reliability_pass_rate":
        eligible, field = rows, "reliable"
    else:
        eligible = [row for row in rows if row.get("answerable") is True
                    and row.get("abstained") is False]
        field = {
            "citation_presence_rate": "citation_present",
            "numeric_grounding_rate": "numeric_grounded",
            "avg_fact_coverage": "fact_coverage",
        }[metric]
    if any(field not in row for row in eligible):
        return None
    if field == "fact_coverage":
        values = [row[field] for row in eligible if row[field] is not None]
        return round(sum(values), 8), len(values)
    return sum(row[field] is True for row in eligible), len(eligible)


def metric_value(run: dict[str, Any], key: str) -> tuple[float | None, str]:
    value = run.get(key, run.get("summary", {}).get(key))
    saved_count = (run.get("metric_counts") or {}).get(key)
    count = ((saved_count["numerator"], saved_count["denominator"])
             if saved_count is not None else legacy_count(run.get("results", []), key))
    if count is None:
        return value, "count unavailable"
    numerator, denominator = count
    if value is None and denominator:
        value = numerator / denominator
    if value is None and saved_count is None:
        return None, "not recorded" if key not in run else "0/0"
    return value, f"{numerator:g}/{denominator}"


def render_metric(key: str, label: str, runs: list[tuple[Path, dict[str, Any]]]) -> str:
    bars = []
    for index, (path, run) in enumerate(runs, 1):
        value, count = metric_value(run, key)
        percent = f"{value:.2%}" if value is not None else "n/a"
        detail = escape(f"{path.stem} | {label} | {percent} ({count})", quote=True)
        fill = ""
        if value is not None:
            width = max(0, min(1, value))
            color = (index * 137) % 360
            fill = f'<span class="fill" style="width:{width:.6%};background:hsl({color} 55% 40%)"></span>'
        bars.append(
            f'<div class="bar-row" tabindex="0" title="{detail}" aria-label="{detail}">'
            f'<span>R{index}</span><span class="track">{fill}</span>'
            f'<span class="value">{percent}</span></div>'
        )
    return (
        f'<section class="metric"><h2>{label}</h2><div class="axis" aria-hidden="true">'
        '<span></span><div class="ticks"><span>0%</span><span>25%</span><span>50%</span>'
        '<span>75%</span><span>100%</span></div></div>' + "".join(bars) + "</section>"
    )


def generate_dashboard(results_dir: Path = RESULTS_DIR) -> Path:
    runs = [
        (path, json.loads(path.read_text(encoding="utf-8")))
        for path in sorted(results_dir.glob("eval_*.json"))
        if not path.name.endswith(".evidence.local.json")
    ]
    charts = "".join(render_metric(key, title, runs) for key, title in METRICS)
    rows = []
    for index, (path, run) in enumerate(runs, 1):
        metadata = {**run.get("summary", {}), **run}
        stamp = str(metadata.get("timestamp_utc") or "Unrecorded")
        configured = str(metadata.get("llm_model") or "Unrecorded")
        actual = ", ".join(f"{name} ({count})" for name, count in (run.get("models_used") or {}).items())
        replay = run.get("rescored_from")
        note = f"<small>Replay of {escape(replay)}</small>" if replay else ""
        if run.get("complete") is False:
            note += "<small>Partial run</small>"
        question_count = metadata.get("total_questions", len(run.get("results", [])))
        prompt_hash = str(run.get("prompt_sha256") or "Unrecorded")
        used = f"<small>Used: {escape(actual)}</small>" if actual else ""
        rows.append(
            f'<tr><th scope="row">R{index}</th><td><a href="{escape(path.name, quote=True)}">'
            f'{escape(stamp)}</a>{note}</td><td>{question_count}</td>'
            f'<td><code class="hash">{escape(prompt_hash)}</code></td>'
            f'<td>{escape(configured)}{used}</td></tr>'
        )
    output = results_dir / "metrics_comparison.html"
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SupportIQ evaluation metrics</title>
<style>{STYLES}</style>
</head>
<body><main>
<h1>SupportIQ evaluation metrics</h1>
<p>Each metric groups {len(runs)} saved runs on the same 0–100% scale. Hover over a row
for counts and match its run ID to the table. Runs may cover different questions or
use different citation rules. Mean fact coverage is the sum of per-answer coverage
divided by the number of scored answers.</p>
<div class="chart">{charts}</div>
<section class="summary"><h2>Runs</h2>
<table><thead><tr><th>Run</th><th>Timestamp (UTC)</th><th>Questions</th>
<th>Prompt SHA-256</th><th>Model</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
</section></main></body></html>
"""
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=results_dir, delete=False, suffix=".tmp"
    ) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(html)
            handle.close()
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate the offline evaluation dashboard.")
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    print(f"Saved dashboard to: {generate_dashboard(args.results_dir)}")
