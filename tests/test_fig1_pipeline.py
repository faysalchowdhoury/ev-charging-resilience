"""Figure 1 is generated from stage manifests; these tests keep the drawing and the data in step."""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipelines.ev_access_pipeline import stage_07_render_fig1 as r7  # noqa: E402
from pipelines.ev_access_pipeline.common import load_manifest  # noqa: E402

STAGES = ["stage_01_ingest", "stage_02_funnel_and_qc", "stage_03_observability", "stage_04_accessibility",
          "stage_05_cross_check", "stage_06_counterfactuals"]
needed = [ROOT / "paper" / "tables" / "station_funnel.csv", ROOT / "paper" / "tables" / "road_validation_pairs.csv"]
pytestmark = pytest.mark.skipif(not all(p.exists() for p in needed), reason="result tables absent")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("pipe")
    manifests = {}
    for name in STAGES:
        m = importlib.import_module(f"pipelines.ev_access_pipeline.{name}").run(ROOT)
        assert all(m.checks.values()), (name, m.checks)
        m.write(out)
        manifests[m.stage] = load_manifest(m.stage, out)
    spec = r7.resolve(manifests)
    return manifests, spec, r7.edge_paths(), out


def test_every_binding_matches_its_manifest(built):
    manifests, spec, _, _ = built
    for box in spec:
        joined = " ".join(box["text"])
        for b in box["bindings"]:
            live = manifests[b["stage"]]["counts"][b["key"]]
            assert live == b["value"]
            assert r7.fmt_value(live, b["fmt"]) in joined, (box["id"], b)


def test_no_box_carries_an_unbound_number(built):
    import re
    _, spec, _, _ = built
    for box in spec:
        for template, _binds in next(b for b in r7.BOXES if b.id == box["id"]).lines:
            assert not re.search(r"\d", template.replace("{}", "").replace("Census 2020", "Census")), f"hard-coded digit in {box['id']}: {template!r}"


def test_funnel_conserves_records(built):
    m = built[0]["02_funnel_and_qc"]["counts"]
    assert m["total"] - m["excluded"] == m["final"]
    assert m["unaccounted"] == 0


def test_legend_swatches_match_rendered_style_classes(built):
    _, spec, _, _ = built
    used = {b["cls"] for b in spec}
    assert used <= set(r7.STYLES)
    assert set(r7.STYLES) == {"reported", "modeled", "simulated", "absent"}
    for st in r7.STYLES.values():
        assert {"fc", "ec", "ls", "label"} <= set(st)
    assert r7.STYLES["absent"]["ls"] == "--"


def test_edges_are_orthogonal_and_clear_of_boxes(built):
    _, spec, edges, _ = built
    for e in edges:
        pts = e["points"]
        for p, q in zip(pts[:-1], pts[1:], strict=False):
            assert abs(p[0] - q[0]) < 1e-9 or abs(p[1] - q[1]) < 1e-9, f"diagonal segment on {e['src']}->{e['dst']}"
    eps = 1e-6
    for e in edges:
        pts = e["points"]
        for p, q in zip(pts[:-1], pts[1:], strict=False):
            for b in spec:
                x0, x1, y0, y1 = b["x"] + eps, b["x"] + b["w"] - eps, b["y"] + eps, b["y"] + b["h"] - eps
                sx0, sx1, sy0, sy1 = min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1])
                inside = sx1 > x0 and sx0 < x1 and sy1 > y0 and sy0 < y1
                assert not inside, f"edge {e['src']}->{e['dst']} crosses box {b['id']}"


def test_simulated_boxes_use_simulated_manifests(built):
    manifests, spec, _, _ = built
    for b in spec:
        stages = {x["stage"] for x in b["bindings"]}
        if "06_counterfactuals" in stages:
            assert b["cls"] == "simulated"
    assert manifests["06_counterfactuals"]["evidence_class"] == "simulated"


def test_uptime_gate_closed_without_telemetry(built):
    c = built[0]["03_observability"]["counts"]
    assert c["telemetry_available"] is False and c["uptime_computed"] is False
    gate = next(b for b in r7.BOXES if b.id == "gate")
    assert gate.cls == "absent"


def test_committed_spec_matches_manifests():
    """The sidecar written with the figure must agree with the current stage manifests."""
    side = ROOT / "paper" / "figures" / "fig1_pipeline_spec.json"
    mdir = ROOT / "reports" / "pipeline"
    if not side.exists() or not mdir.exists():
        pytest.skip("figure sidecar or pipeline manifests not generated")
    spec = json.loads(side.read_text(encoding="utf-8"))
    for box in spec["boxes"]:
        for b in box["bindings"]:
            assert load_manifest(b["stage"], mdir)["counts"][b["key"]] == b["value"], (box["id"], b["key"])
