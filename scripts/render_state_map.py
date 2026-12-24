"""State choropleth of DC fast potential access (25 km) from result tables and Census cartographic boundaries."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shapefile  # pyshp
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon

import _bootstrap  # noqa: F401
from evresilience.config import fail, repo_root
from evresilience.viz.publication_plots import apply_style, save_figure

FIPS = {"01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC", "12": "FL", "13": "GA",
        "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD", "25": "MA",
        "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY",
        "37": "NC", "38": "ND", "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX",
        "49": "UT", "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY"}


INSET = {"AK": (-98.0, -84.0, 17.0, 24.0), "HI": (-80.0, -72.0, 18.0, 22.5)}


def proj(pts, lat0, scale=1.0, dx=0.0, dy=0.0):
    p = np.asarray(pts, dtype=float)
    x = p[:, 0] * np.cos(np.radians(lat0))
    return np.column_stack([x * scale + dx, p[:, 1] * scale + dy])


def main() -> int:
    root = repo_root()
    shp = root / "data" / "raw" / "census_boundaries" / "shp" / "cb_2020_us_state_20m.shp"
    tab = root / "paper" / "tables" / "coverage_by_state.csv"
    for p in (shp, tab):
        if not p.exists():
            fail(f"{p.relative_to(root)} missing.")
    d = pd.read_csv(tab)
    d = d[d.scenario == "dc_any"].set_index("state")["share_pop_within_25km"]
    apply_style()
    r = shapefile.Reader(str(shp))
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    cmap = plt.get_cmap("Blues")
    norm = plt.Normalize(0.65, 1.0)
    polys, vals = [], []
    for sr in r.shapeRecords():
        st = FIPS.get(sr.record["STATEFP"])
        if st is None or st not in d.index:
            continue
        shp_ = sr.shape
        parts = list(shp_.parts) + [len(shp_.points)]
        for a, b in zip(parts[:-1], parts[1:]):
            pts = np.asarray(shp_.points[a:b], dtype=float)
            if st == "AK":
                pts[:, 0] = np.where(pts[:, 0] > 0, pts[:, 0] - 360, pts[:, 0])
            xy = proj(pts, {"AK": 60, "HI": 20}.get(st, 38))
            if st in INSET:
                allp = np.vstack([np.asarray(shp_.points, dtype=float)])
                if st == "AK":
                    allp[:, 0] = np.where(allp[:, 0] > 0, allp[:, 0] - 360, allp[:, 0])
                ap = proj(allp, {"AK": 60, "HI": 20}[st])
                x0, x1, y0, y1 = INSET[st]
                k = min((x1 - x0) / np.ptp(ap[:, 0]), (y1 - y0) / np.ptp(ap[:, 1]))
                xy = (xy - ap.min(axis=0)) * k + np.array([x0, y0])
            polys.append(Polygon(xy, closed=True)); vals.append(d[st])
    pc = PatchCollection(polys, cmap=cmap, norm=norm, edgecolor="#FFFFFF", linewidth=0.4)
    pc.set_array(np.array(vals))
    ax.add_collection(pc)
    ax.autoscale_view(); ax.set_aspect("equal"); ax.axis("off")
    cb = fig.colorbar(pc, ax=ax, shrink=0.6, pad=0.01)
    cb.set_label("Share of state population within 25 km")
    ax.set_title("Potential DC fast charging access by state (Alaska and Hawaii repositioned)")
    save_figure(fig, "fig7_state_map_dc_fast_access", root / "paper" / "figures", root / "paper" / "exhibit_notes",
                caption="Share of each state's 2020 population within 25 km straight-line of an eligible DC fast station (reported inventory, modeled "
                        "distance). Alaska and Hawaii are repositioned and rescaled for display and are not to scale. State boundaries: Census 2020 "
                        "cartographic boundary file, 20 m.",
                evidence_class="modeled (inventory-based potential accessibility)", source_files=[tab, shp])
    print("rendered fig7")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
