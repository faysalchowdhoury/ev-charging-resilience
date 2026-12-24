"""Publication figures generated only from result files, with caption/notes sidecars."""

from __future__ import annotations

import warnings
from datetime import UTC, datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402

from evresilience.provenance import sha256_file  # noqa: E402

PREFERRED_FONT = "Times New Roman"
FALLBACK_FONT = "DejaVu Serif"


def resolve_font() -> tuple[str, bool]:
    """Return (family, used_fallback). Warns, rather than silently substituting."""
    try:
        font_manager.findfont(PREFERRED_FONT, fallback_to_default=False)
        return PREFERRED_FONT, False
    except ValueError:
        warnings.warn(
            f"{PREFERRED_FONT} not installed; using serif fallback {FALLBACK_FONT}. "
            "Install Times New Roman for submission-quality figures.",
            stacklevel=2,
        )
        return FALLBACK_FONT, True


def apply_style() -> bool:
    family, fallback = resolve_font()
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF", "savefig.facecolor": "#FFFFFF",
        "font.family": "serif", "font.serif": [family], "font.size": 9,
        "axes.titlesize": 10, "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8,
        "legend.fontsize": 8, "axes.spines.top": False, "axes.spines.right": False,
        "svg.fonttype": "none", "pdf.fonttype": 42, "figure.constrained_layout.use": True,
    })
    return fallback


def save_figure(
    fig, stem: str, out_dir: Path, notes_dir: Path, *, caption: str, evidence_class: str,
    source_files: list[Path], dpi: int = 300, extra_notes: str = "",
) -> list[Path]:
    """PNG + TIFF at 300 dpi, PDF + SVG vector, and a notes sidecar that records the source
    result files (with SHA-256) the figure was generated from."""
    out_dir.mkdir(parents=True, exist_ok=True)
    notes_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for ext in ("png", "tiff", "pdf", "svg"):
        p = out_dir / f"{stem}.{ext}"
        fig.savefig(p, dpi=dpi, facecolor="#FFFFFF", bbox_inches="tight")
        written.append(p)
    lines = [f"# {stem}", "", f"**Caption:** {caption}", "",
             f"**Evidence class:** {evidence_class}", "", "**Generated from:**"]
    lines += [f"- `{s.name}` sha256 `{sha256_file(s)}`" for s in source_files]
    lines += ["", f"**Generated (UTC):** {datetime.now(UTC).isoformat()}"]
    if extra_notes:
        lines += ["", extra_notes]
    note = notes_dir / f"{stem}.md"
    note.write_text("\n".join(lines) + "\n", encoding="utf-8")
    plt.close(fig)
    return [*written, note]


def mark_simulated(ax, label: str = "SIMULATED (not observed)") -> None:
    ax.text(0.98, 0.98, label, transform=ax.transAxes, ha="right", va="top", fontsize=8,
            color="#8B0000", bbox={"boxstyle": "round", "fc": "#FFFFFF", "ec": "#8B0000"})


def bar_by_group(df: pd.DataFrame, x: str, y: str, *, ylabel: str, title: str,
                 simulated: bool = False, xlabel: str | None = None):
    apply_style()
    fig, ax = plt.subplots(figsize=(4.5, 3.0))
    ax.bar(df[x].astype(str), df[y], color="#4C566A")
    if xlabel:
        ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    if simulated:
        mark_simulated(ax)
    return fig


def distribution(df: pd.DataFrame, col: str, *, xlabel: str, title: str, simulated: bool = False):
    apply_style()
    fig, ax = plt.subplots(figsize=(4.5, 3.0))
    ax.hist(df[col].dropna(), bins=20, color="#4C566A", edgecolor="#FFFFFF")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Count")
    ax.set_title(title)
    if simulated:
        mark_simulated(ax)
    return fig


def barh_sorted(df: pd.DataFrame, label: str, value: str, *, xlabel: str, title: str, top: int | None = None):
    apply_style()
    d = df.sort_values(value, ascending=True)
    if top:
        d = d.head(top)
    fig, ax = plt.subplots(figsize=(4.5, max(3.0, 0.14 * len(d) + 0.8)))
    ax.barh(d[label].astype(str), d[value], color="#4C566A")
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.tick_params(axis="y", labelsize=6)
    return fig


def interval_plot(df: pd.DataFrame, label: str, value: str, lo: str, hi: str, *, ylabel: str, title: str,
                  hue: str | None = None):
    apply_style()
    fig, ax = plt.subplots(figsize=(4.5, 3.0))
    groups = [(None, df)] if hue is None else list(df.groupby(hue))
    n = len(groups)
    cats = list(dict.fromkeys(df[label].astype(str)))
    for i, (k, g) in enumerate(groups):
        x = [cats.index(str(v)) + (i - (n - 1) / 2) * 0.18 for v in g[label]]
        ax.errorbar(x, g[value], yerr=[g[value] - g[lo], g[hi] - g[value]], fmt="o", ms=3, capsize=2,
                    label=None if k is None else str(k))
    ax.set_xticks(range(len(cats)), cats)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    if hue is not None:
        ax.legend(frameon=False)
    return fig


def state_strip(states: pd.DataFrame, national: pd.DataFrame, *, group: str, value: str, nat_value: str,
                ylabel: str, title: str):
    """Distribution of state-level values per group, with the national population-weighted value marked.
    No interval is drawn: the states are the whole study area."""
    apply_style()
    fig, ax = plt.subplots(figsize=(4.5, 3.2))
    cats = list(dict.fromkeys(states[group].astype(str)))
    for i, c in enumerate(cats):
        v = states.loc[states[group].astype(str) == c, value].sort_values().to_numpy()
        x = i + (pd.Series(range(len(v))).rank().to_numpy() / max(len(v), 1) - 0.5) * 0.5
        ax.scatter(x, v, s=7, color="#8FA1B3", alpha=0.9, linewidths=0, label="state" if i == 0 else None)
        ax.hlines(float(pd.Series(v).median()), i - 0.28, i + 0.28, color="#4C566A", lw=1.2,
                  label="state median" if i == 0 else None)
        nv = national.loc[national[group].astype(str) == c, nat_value].iloc[0]
        ax.scatter([i], [nv], marker="D", s=22, color="#8B0000", zorder=3,
                   label="national (population-weighted)" if i == 0 else None)
    ax.set_xticks(range(len(cats)), cats)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.legend(frameon=False, loc="lower left", fontsize=7)
    return fig
