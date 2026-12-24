"""Run stages 01-06 (manifest collection and checks), then render Figure 1 (stage 07)."""
from __future__ import annotations

import importlib
import sys

from . import stage_07_render_fig1
from .common import ROOT

STAGES = ["stage_01_ingest", "stage_02_funnel_and_qc", "stage_03_observability", "stage_04_accessibility",
          "stage_05_cross_check", "stage_06_counterfactuals"]


def main() -> int:
    for name in STAGES:
        mod = importlib.import_module(f"pipelines.ev_access_pipeline.{name}")
        m = mod.run(ROOT)
        path = m.write()
        failed = [k for k, v in m.checks.items() if not v]
        print(f"{m.stage}: wrote {path.relative_to(ROOT)}; failed checks: {failed or 'none'}")
        if failed:
            return 1
    print("07_render_fig1: wrote", stage_07_render_fig1.run(ROOT).relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
