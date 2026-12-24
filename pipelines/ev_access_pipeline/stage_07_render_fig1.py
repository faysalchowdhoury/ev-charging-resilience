"""07_render_fig1: draw Figure 1 from the stage manifests only (no hard-coded counts).

Every number in a box label is a binding to a manifest key. The renderer writes a spec sidecar
(box text, bindings, style classes, edge polylines) that the tests re-check against the manifests.
Edges are orthogonal polylines by construction; the tests assert that no segment is diagonal and
that none crosses a box interior.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from .common import ROOT, load_manifest  # noqa: E402

STAGE = "07_render_fig1"
FIG_STEM = "fig1_pipeline"

# Okabe-Ito accents with pale fills; slate for the absent class.
STYLES = {
    "reported": {"fc": "#D6EAF8", "ec": "#0072B2", "ls": "-", "label": "reported"},
    "modeled": {"fc": "#D5EFE6", "ec": "#009E73", "ls": "-", "label": "modeled"},
    "simulated": {"fc": "#FBE3B8", "ec": "#D55E00", "ls": "-", "label": "simulated"},
    "absent": {"fc": "#E5E8EC", "ec": "#4C566A", "ls": "--", "label": "absent"},
}
TEXT = "#1F2933"
SLATE = "#4C566A"
FMT = {
    "int": lambda v: f"{int(v):,}",
    "pct1": lambda v: f"{100 * float(v):.1f}%",
    "pct0": lambda v: f"{100 * float(v):.0f}%",
    "millions1": lambda v: f"{float(v) / 1e6:.1f}M",
    "str": str,
}
COLX = [0.0, 20.625, 41.25, 61.875, 82.5]
W = 17.5
LANE = {"top": (65.0, 10.0), "core": (47.0, 12.5), "two": (29.0, 12.5), "three": (10.5, 12.5)}


@dataclass
class Box:
    id: str
    cls: str
    col: int
    lane: str
    stage: str
    lines: list[tuple[str, list[tuple[str, str, str]]]]
    x: float = field(init=False)
    y: float = field(init=False)
    w: float = field(init=False)
    h: float = field(init=False)

    def __post_init__(self) -> None:
        self.x, self.w = COLX[self.col], W
        self.y, self.h = LANE[self.lane]

    def port(self, side: str, offset: float | None = None) -> tuple[float, float]:
        if side == "l":
            return (self.x, self.y + self.h / 2)
        if side == "r":
            return (self.x + self.w, self.y + self.h / 2)
        cx = self.x + self.w / 2 if offset is None else offset
        return (cx, self.y + self.h) if side == "t" else (cx, self.y)


def _b(stage: str, key: str, fmt: str = "int") -> tuple[str, str, str]:
    return (stage, key, fmt)


BOXES = [
    Box("afdc", "reported", 0, "core", "01", [
        ("AFDC station registry", []), ("{} electric records", [_b("01_ingest", "afdc_rows")]),
        ("snapshot {}", [_b("01_ingest", "afdc_snapshot_date", "str")])]),
    Box("census", "reported", 2, "top", "01", [
        ("Census 2020 tracts", []), ("{} tracts", [_b("01_ingest", "tracts")]),
        ("{} residents", [_b("01_ingest", "population", "millions1")])]),
    Box("osm", "reported", 3, "three", "01", [
        ("OSM Overpass extract", []), ("{} elements", [_b("01_ingest", "osm_elements")])]),
    Box("funnel", "reported", 1, "core", "02", [
        ("Eligibility funnel", []),
        ("{} to {} stations", [_b("02_funnel_and_qc", "total"), _b("02_funnel_and_qc", "final")]),
        ("{} excluded, conserved", [_b("02_funnel_and_qc", "excluded")])]),
    Box("obs", "reported", 1, "two", "03", [
        ("Registry observability", []), ("{} DC fast records", [_b("03_observability", "dc_fast_records")]),
        ("stale {} to {}", [_b("03_observability", "stale_largest_network", "pct1"), _b("03_observability", "stale_non_networked", "pct1")])]),
    Box("access", "modeled", 2, "core", "04", [
        ("Straight-line access", []), ("{} within {} km", [_b("04_accessibility", "straight_10km", "pct1"), _b("04_accessibility", "threshold_short_km")]),
        ("{} within {} km", [_b("04_accessibility", "straight_25km", "pct1"), _b("04_accessibility", "threshold_long_km")])]),
    Box("road", "modeled", 3, "core", "04", [
        ("Road validation (OSRM)", []),
        ("{} draws, {} routes", [_b("04_accessibility", "road_draws"), _b("04_accessibility", "road_routes")]),
        ("road share {}, {}", [_b("04_accessibility", "road_10km", "pct1"), _b("04_accessibility", "road_25km", "pct1")])]),
    Box("results", "modeled", 4, "core", "04", [
        ("Access tables and maps", []), ("state, density, connector", [])]),
    Box("counter", "simulated", 2, "two", "06", [
        ("Counterfactual removals", []), ("random {}%", [_b("06_counterfactuals", "random_pct", "list")]),
        ("{} events at {} km", [_b("06_counterfactuals", "events_per_radius"), _b("06_counterfactuals", "radii_km", "list")])]),
    Box("xcheck", "modeled", 3, "two", "05", [
        ("OSM cross-check", []),
        ("{} sites, {} matched", [_b("05_cross_check", "osm_sites"), _b("05_cross_check", "matched_share", "pct1")]),
        ("{} unmatched added", [_b("05_cross_check", "unmatched_added")])]),
    Box("simout", "simulated", 2, "three", "06", [("Lost reach, added distance", [])]),
    Box("absent_in", "absent", 0, "three", "03", [("Port status, attempts", []), ("absent", [])]),
    Box("gate", "absent", 1, "three", "03", [("Uptime, reliability", []), ("not computed", [])]),
]
BY_ID = {b.id: b for b in BOXES}
# (source id, source port, source offset, destination id, destination port, destination offset, dashed, via)
EDGES = [
    ("afdc", "r", None, "funnel", "l", None, False, None),
    ("funnel", "r", None, "access", "l", None, False, None),
    ("census", "b", None, "access", "t", None, False, None),
    ("access", "r", None, "road", "l", None, False, None),
    ("road", "r", None, "results", "l", None, False, None),
    ("funnel", "b", None, "obs", "t", None, False, None),
    ("access", "b", 45.5, "counter", "t", 45.5, False, None),
    ("access", "b", 54.0, "xcheck", "t", None, False, 44.25),
    ("osm", "t", None, "xcheck", "b", None, False, None),
    ("counter", "b", None, "simout", "t", None, False, None),
    ("absent_in", "r", None, "gate", "l", None, True, None),
    ("obs", "b", None, "gate", "t", None, True, None),
]


def fmt_value(v, fmt: str) -> str:
    if fmt == "list":
        return ", ".join(str(x) for x in v)
    return FMT[fmt](v)


def resolve(manifests: dict[str, dict]) -> list[dict]:
    spec = []
    for b in BOXES:
        text, bindings = [], []
        for template, binds in b.lines:
            vals = []
            for stage, key, fmt in binds:
                raw = manifests[stage]["counts"][key]
                vals.append(fmt_value(raw, fmt))
                bindings.append({"stage": stage, "key": key, "fmt": fmt, "value": raw, "text": vals[-1]})
            text.append(template.format(*vals))
        spec.append({"id": b.id, "cls": b.cls, "stage": b.stage, "text": text, "bindings": bindings,
                     "x": b.x, "y": b.y, "w": b.w, "h": b.h})
    return spec


def edge_paths() -> list[dict]:
    out = []
    for sid, sp, so, did, dp, do, dashed, via in EDGES:
        s, d = BY_ID[sid].port(sp, so), BY_ID[did].port(dp, do)
        if sp in "lr" and dp in "lr":
            pts = [s, d] if abs(s[1] - d[1]) < 1e-9 else [s, ((s[0] + d[0]) / 2, s[1]), ((s[0] + d[0]) / 2, d[1]), d]
        elif via is not None:
            pts = [s, (s[0], via), (d[0], via), d]
        else:
            pts = [s, d] if abs(s[0] - d[0]) < 1e-9 else [s, (s[0], (s[1] + d[1]) / 2), (d[0], (s[1] + d[1]) / 2), d]
        out.append({"src": sid, "dst": did, "dashed": dashed, "points": [list(p) for p in pts]})
    return out


def draw(spec: list[dict], edges: list[dict], out_stem: Path) -> list[Path]:
    from evresilience.viz.publication_plots import apply_style
    apply_style()
    plt.rcParams["figure.constrained_layout.use"] = False
    fig = plt.figure(figsize=(7.2, 5.0))
    ax = fig.add_axes([0.005, 0.005, 0.99, 0.99])
    ax.set_xlim(-0.5, 100.5)
    ax.set_ylim(-1.0, 76.0)
    ax.axis("off")

    def patch(x, y, w, h, cls, lw=1.1):
        st = STYLES[cls]
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.0", fc=st["fc"], ec=st["ec"],
                                    lw=lw, ls=st["ls"], zorder=2))

    for b in spec:
        patch(b["x"], b["y"], b["w"], b["h"], b["cls"])
        n = len(b["text"])
        ys = [b["y"] + b["h"] / 2 + 1.0 + (n - 1) * 1.45 - 2.9 * i for i in range(n)]
        for i, (line, yy) in enumerate(zip(b["text"], ys, strict=True)):
            ax.text(b["x"] + b["w"] / 2, yy, line, ha="center", va="center", fontsize=7.4, color=TEXT,
                    fontweight="bold" if i == 0 else "normal", zorder=3)
        ax.text(b["x"] + 0.9, b["y"] + 0.8, b["stage"], ha="left", va="bottom", fontsize=5.8, color=SLATE, zorder=3)
    for e in edges:
        pts = e["points"]
        ls = "--" if e["dashed"] else "-"
        for p, q in zip(pts[:-2], pts[1:-1], strict=True):
            ax.plot([p[0], q[0]], [p[1], q[1]], color=SLATE, lw=1.0, ls=ls, solid_capstyle="butt", zorder=1)
        ax.annotate("", xy=tuple(pts[-1]), xytext=tuple(pts[-2]), zorder=1,
                    arrowprops={"arrowstyle": "-|>", "color": SLATE, "lw": 1.0, "ls": ls, "shrinkA": 0, "shrinkB": 0,
                                "mutation_scale": 7})
    # legend: same patch function as the boxes, so swatch and canvas styles cannot drift apart
    ax.text(0.0, 3.3, "Evidence class", fontsize=7.2, va="center", color=TEXT, fontweight="bold")
    for i, cls in enumerate(STYLES):
        x0 = 20.0 + 19.0 * i
        patch(x0, 1.6, 5.0, 3.4, cls, lw=1.0)
        ax.text(x0 + 6.2, 3.3, STYLES[cls]["label"], fontsize=7.2, va="center", color=TEXT)
    ax.text(100.0, 3.3, "numbers: stage manifests", fontsize=6.2, va="center", ha="right", color=SLATE, style="italic")
    written = []
    for ext in ("pdf", "svg", "png"):
        p = out_stem.with_suffix(f".{ext}")
        fig.savefig(p, dpi=300, facecolor="#FFFFFF")
        written.append(p)
    plt.close(fig)
    return written


def run(root: Path = ROOT) -> Path:
    manifests = {s: load_manifest(s, root / "reports" / "pipeline") for s in (
        "01_ingest", "02_funnel_and_qc", "03_observability", "04_accessibility", "05_cross_check", "06_counterfactuals")}
    spec = resolve(manifests)
    edges = edge_paths()
    fdir = root / "paper" / "figures"
    fdir.mkdir(parents=True, exist_ok=True)
    draw(spec, edges, fdir / FIG_STEM)
    sidecar = fdir / f"{FIG_STEM}_spec.json"
    sidecar.write_text(json.dumps({"boxes": spec, "edges": edges, "legend_classes": list(STYLES),
                                   "styles": STYLES}, indent=2), encoding="utf-8")
    notes = root / "paper" / "exhibit_notes"
    notes.mkdir(parents=True, exist_ok=True)
    (notes / f"{FIG_STEM}.md").write_text(
        "# Figure 1 notes\n\n"
        "Generated by `pipelines/ev_access_pipeline/stage_07_render_fig1.py` from `reports/pipeline/*.json`; "
        "every number in a box is bound to a stage-manifest key (see `paper/figures/fig1_pipeline_spec.json`).\n\n"
        "Caveats kept out of the box labels:\n"
        "- Stages 01-06 read the result tables written by the analysis scripts; they do not recompute them.\n"
        "- Road shares are sample-based estimates (difference estimator with a stratified bootstrap) from a "
        "population-weighted tract sample routed on OpenStreetMap roads at free flow, not a full routed analysis.\n"
        "- The OSM extract is sparse; the cross-check supports robustness to added sites, not registry completeness.\n"
        "- Counterfactual removals are simulated scenarios, not forecasts or observed outages.\n"
        "- The registry has no port-status history, so the dashed branch is absent and uptime is not computed.\n"
        "- Stale shares are the share of records not confirmed in 365 days: the largest network and non-networked "
        "stations. Record age is not station quality.\n", encoding="utf-8")
    return sidecar


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
