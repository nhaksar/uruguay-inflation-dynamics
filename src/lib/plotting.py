"""Shared matplotlib style: reference categorical palette in fixed order, thin lines, recessive axes."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from .common import ROOT  # noqa: E402
from .derived import load_regimes  # noqa: E402

FIGURES = ROOT / "report" / "figures"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, TEXT_2, GRID, BAND = "#191919", "#666666", "#e6e6e6", "#f1f1f1"
BAND_FILL = "#9c9c9c"


def apply_style() -> None:
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 160, "font.size": 9, "axes.titlesize": 10,
        "axes.edgecolor": GRID, "axes.labelcolor": TEXT_2, "axes.titlecolor": TEXT,
        "xtick.color": TEXT_2, "ytick.color": TEXT_2, "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
        "lines.linewidth": 1.6, "legend.frameon": False, "legend.fontsize": 8,
        "figure.constrained_layout.use": True,
    })


def shade_rate_regimes(ax, start: str = "2005-01-01") -> None:
    """Grey bands mark money-aggregate regimes; unshaded periods use the rate instrument."""
    for regime in load_regimes():
        if regime.get("policy_instrument") != "aggregates":
            continue
        left = max(pd.Timestamp(regime["start"]), pd.Timestamp(start))
        right = pd.Timestamp(regime["end"]) if regime.get("end") else pd.Timestamp.today()
        ax.axvspan(left, right, color=BAND_FILL, alpha=0.12, lw=0)


def line_panel(ax, frame: pd.DataFrame, title: str, ylabel: str, regimes: bool = True, zero: bool = False) -> None:
    if regimes:
        shade_rate_regimes(ax, str(frame.index.min()))
    for slot, column in enumerate(frame.columns):
        series = frame[column].dropna()
        ax.plot(series.index, series.values, color=SERIES[slot], label=column)
    if zero:
        ax.axhline(0, color=TEXT_2, lw=0.8)
    ax.set_title(title, loc="left")
    ax.set_ylabel(ylabel)
    if frame.shape[1] > 1:
        ax.legend(loc="upper left", ncol=min(frame.shape[1], 4))


def save(fig, name: str) -> str:
    FIGURES.mkdir(parents=True, exist_ok=True)
    path = FIGURES / name
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return str(path.relative_to(ROOT))
