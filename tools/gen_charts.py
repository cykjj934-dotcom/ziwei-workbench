"""Render synthetic aggregate SVG charts from the raw benchmark JSONs.

No plotting dependency is required: bars are drawn as plain SVG from the measured
numbers in docs/benchmark-*.json. The underlying benchmarks run against synthetic
date ranges only; these charts carry no real subject information.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = DOCS / "charts"

PALETTE = {"daily": "#2f6f9f", "hourly": "#c0732f", "bar": "#3f7d5b", "grid": "#d8dee6"}


def load(name):
    return json.loads((DOCS / name).read_text(encoding="utf-8"))


def bar_chart(path, title, groups, series, unit, value_fmt, max_value=None):
    """groups: list[str]; series: list[(label, color, [values])]."""
    width, height = 720, 380
    left, top, bottom = 120, 60, 60
    plot_w = width - left - 40
    plot_h = height - top - bottom
    max_value = max_value or max(max(vs) for _, _, vs in series)
    n_groups = len(groups)
    group_w = plot_w / n_groups
    bar_w = group_w / (len(series) + 1)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Helvetica, Arial, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{left}" y="30" font-size="18" font-weight="600">{title}</text>',
        f'<text x="{left}" y="48" font-size="11" fill="#555">unit: {unit}; synthetic aggregate</text>',
    ]
    for grid in range(5):
        y = top + plot_h * grid / 4
        v = max_value * (1 - grid / 4)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-40}" y2="{y:.1f}" stroke="{PALETTE["grid"]}"/>')
        parts.append(f'<text x="{left-8}" y="{y+4:.1f}" font-size="10" text-anchor="end" fill="#555">{value_fmt(v)}</text>')
    for gi, group in enumerate(groups):
        gx = left + gi * group_w
        parts.append(f'<text x="{gx+group_w/2:.1f}" y="{height-32}" font-size="11" text-anchor="middle">{group}</text>')
        for si, (label, color, values) in enumerate(series):
            value = values[gi]
            h = plot_h * (value / max_value) if max_value else 0
            x = gx + bar_w * (si + 0.5)
            y = top + plot_h - h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w-6:.1f}" height="{h:.1f}" fill="{color}"/>')
            parts.append(f'<text x="{x+(bar_w-6)/2:.1f}" y="{y-4:.1f}" font-size="9" text-anchor="middle" fill="#333">{value_fmt(value)}</text>')
    legend_x = left
    for label, color, _ in series:
        parts.append(f'<rect x="{legend_x}" y="{height-18}" width="12" height="12" fill="{color}"/>')
        parts.append(f'<text x="{legend_x+16}" y="{height-8}" font-size="11">{label}</text>')
        legend_x += 110
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")
    print(f"written {path.relative_to(ROOT)}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    daily = load("benchmark-daily.json")
    hourly = load("benchmark-hourly.json")
    phases = load("benchmark-phases.json")

    def p95(d, key):
        return d["indexed_query_ms"][key]

    bar_chart(
        OUT / "chart-latency.svg",
        "Indexed query latency (ms)",
        ["p50", "p95", "max"],
        [
            ("daily", PALETTE["daily"], [p95(daily, "p50"), p95(daily, "p95"), p95(daily, "max")]),
            ("hourly", PALETTE["hourly"], [p95(hourly, "p50"), p95(hourly, "p95"), p95(hourly, "max")]),
        ],
        "ms", lambda v: f"{v:.2f}",
    )

    stages = [
        ("serialization", phases["timings"]["json_serialization"]["seconds"]),
        ("atomic rules", phases["timings"]["atomic_rules"]["seconds"]),
        ("compositions", phases["timings"]["compositions"]["seconds"]),
        ("explanation", phases["timings"]["structured_explanation"]["seconds"]),
        ("narrative", phases["timings"]["narrative"]["seconds"]),
        ("proof", phases["timings"]["proof"]["seconds"]),
    ]
    bar_chart(
        OUT / "chart-phase-timings.svg",
        "Phase stage timings (4745 slots, seconds)",
        [s[0] for s in stages],
        [("stage", PALETTE["bar"], [s[1] for s in stages])],
        "seconds", lambda v: f"{v:.2f}",
    )

    bar_chart(
        OUT / "chart-resource.svg",
        "Peak RSS and stored rows",
        ["peak RSS (MiB)", "rows (x10k)"],
        [
            ("daily", PALETTE["daily"], [daily["peak_rss_bytes"] / 1048576, daily["rows"] / 10000]),
            ("hourly", PALETTE["hourly"], [hourly["peak_rss_bytes"] / 1048576, hourly["rows"] / 10000]),
        ],
        "mixed", lambda v: f"{v:.1f}",
    )


if __name__ == "__main__":
    main()
