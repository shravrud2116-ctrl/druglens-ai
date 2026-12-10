"""Charts for DrugLens AI.

One rule: a chart only draws numbers that were passed in from RDKit, PubChem or
the trained model. Nothing is drawn from a constant in this file.

Colours come from utils.ui.THEMES so light and dark stay consistent.
"""

from __future__ import annotations

import plotly.graph_objects as go

from utils.ui import THEMES

PLOTLY_CONFIG = {
    "displayModeBar": False,   # a clean chart; downloads are explicit buttons
    "responsive": True,
}

ANIMATION = {"duration": 450, "easing": "cubic-in-out"}


def _theme(theme: str) -> dict:
    return THEMES[theme]


def _base_layout(theme: str, height: int = 380, title: str | None = None) -> dict:
    t = _theme(theme)
    return {
        "height": height,
        "margin": {"l": 12, "r": 12, "t": 54 if title else 24, "b": 12},
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": "Inter, system-ui, sans-serif", "size": 13, "color": t["text"]},
        "title": (
            {"text": title, "font": {"family": "Sora, sans-serif", "size": 16}, "x": 0, "xanchor": "left"}
            if title
            else None
        ),
        "hoverlabel": {
            "bgcolor": t["card"],
            "font": {"family": "Inter, sans-serif", "color": t["text"], "size": 12},
            "bordercolor": t["border"],
        },
        "transition": ANIMATION,
        "legend": {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "x": 0,
            "font": {"size": 12},
        },
    }


def _axes(fig: go.Figure, theme: str, x_title: str = "", y_title: str = "") -> None:
    t = _theme(theme)
    fig.update_xaxes(
        title_text=x_title,
        gridcolor=t["grid"],
        zerolinecolor=t["grid"],
        linecolor=t["grid"],
        tickfont={"size": 12},
        title_font={"size": 12, "color": t["muted"]},
    )
    fig.update_yaxes(
        title_text=y_title,
        gridcolor=t["grid"],
        zerolinecolor=t["grid"],
        linecolor=t["grid"],
        tickfont={"size": 12},
        title_font={"size": 12, "color": t["muted"]},
    )


# ---------------------------------------------------------------------------
# Molecule properties
# ---------------------------------------------------------------------------
# Two-word axis names are split so the radar labels stay readable on a phone.
RADAR_LABELS = {
    "Molecular weight": "Molecular<br>weight",
    "H-bond donors": "H-bond<br>donors",
    "H-bond acceptors": "H-bond<br>acceptors",
    "Rotatable bonds": "Rotatable<br>bonds",
    "QED score": "QED<br>score",
}


def _radar_labels(labels: list[str]) -> list[str]:
    return [RADAR_LABELS.get(label, label) for label in labels]


def druglikeness_radar(scores: dict[str, float], theme: str, height: int = 360) -> go.Figure:
    """Radar of normalised drug-likeness scores (1.0 = inside the guideline)."""
    t = _theme(theme)
    labels = list(scores.keys())
    values = [scores[label] for label in labels]
    theta = _radar_labels(labels)

    fig = go.Figure(
        go.Scatterpolar(
            r=values + [values[0]],
            theta=theta + [theta[0]],
            fill="toself",
            fillcolor="rgba(46,196,182,0.20)",
            line={"color": t["brand"], "width": 2},
            marker={"size": 6, "color": t["accent"]},
            hovertemplate="%{theta}: %{r:.2f}<extra></extra>",
        )
    )
    layout = _base_layout(theme, height)
    layout["margin"] = {"l": 44, "r": 44, "t": 20, "b": 20}
    layout["polar"] = {
        "bgcolor": "rgba(0,0,0,0)",
        "radialaxis": {
            "visible": True,
            "range": [0, 1],
            "tickvals": [0.25, 0.5, 0.75, 1.0],
            "gridcolor": t["grid"],
            "tickfont": {"size": 10, "color": t["muted"]},
        },
        "angularaxis": {
            "gridcolor": t["grid"],
            "tickfont": {"size": 11, "color": t["text"]},
        },
    }
    fig.update_layout(**layout, showlegend=False)
    return fig


def multi_radar(scores_by_molecule: dict[str, dict[str, float]], theme: str) -> go.Figure:
    """Overlay 2–4 molecules on one radar to compare their profiles."""
    t = _theme(theme)
    fig = go.Figure()
    palette = [t["brand"], t["accent"], t["amber"], t["coral"]]
    for index, (name, scores) in enumerate(scores_by_molecule.items()):
        labels = list(scores.keys())
        values = [scores[label] for label in labels]
        fig.add_trace(
            go.Scatterpolar(
                r=values + [values[0]],
                theta=_radar_labels(labels) + [_radar_labels(labels)[0]],
                name=name,
                fill="toself",
                fillcolor=f"rgba(46,196,182,{0.10 + 0.04 * index})",
                line={"color": palette[index % len(palette)], "width": 2},
                hovertemplate=f"<b>{name}</b><br>%{{theta}}: %{{r:.2f}}<extra></extra>",
            )
        )
    layout = _base_layout(theme, 440)
    layout["margin"] = {"l": 44, "r": 44, "t": 20, "b": 20}
    layout["polar"] = {
        "radialaxis": {"range": [0, 1], "gridcolor": t["grid"], "visible": True,
                       "tickfont": {"size": 10, "color": t["muted"]}},
        "angularaxis": {"gridcolor": t["grid"], "tickfont": {"size": 11, "color": t["text"]}},
    }
    fig.update_layout(**layout)
    return fig


def property_bars(rows: dict[str, dict[str, float]], key: str, label: str, unit: str, theme: str) -> go.Figure:
    """Bar chart of one property across the compared molecules."""
    t = _theme(theme)
    names = list(rows.keys())
    values = [rows[name][key] for name in names]
    fig = go.Figure(
        go.Bar(
            x=names,
            y=values,
            marker={"color": t["brand"], "line": {"width": 0}},
            text=[f"{value:.2f}" if isinstance(value, float) else str(value) for value in values],
            textposition="outside",
            hovertemplate="%{x}: %{y}<extra></extra>",
        )
    )
    fig.update_layout(**_base_layout(theme, 300, label))
    _axes(fig, theme, y_title=unit)
    fig.update_yaxes(rangemode="tozero")
    return fig


# ---------------------------------------------------------------------------
# Model performance
# ---------------------------------------------------------------------------
def roc_curves(curves: dict[str, dict], theme: str, title: str = "ROC curves") -> go.Figure:
    """One line per endpoint; the diagonal is the 'random guessing' baseline."""
    t = _theme(theme)
    fig = go.Figure()
    palette = [
        "#0E7C86", "#2EC4B6", "#2E9E6B", "#F2A541", "#E4572E", "#4A6673",
        "#7C5CBF", "#1B9AAA", "#9AB87A", "#C46A9B", "#5B8DEF", "#B08968",
    ]
    for index, (endpoint, payload) in enumerate(curves.items()):
        if not payload.get("fpr"):
            continue
        auc = payload.get("auc")
        label = endpoint if auc is None else f"{endpoint} (AUC {auc:.3f})"
        fig.add_trace(
            go.Scatter(
                x=payload["fpr"],
                y=payload["tpr"],
                mode="lines",
                name=label,
                line={"color": palette[index % len(palette)], "width": 2},
                hovertemplate="False positive rate %{x:.2f}<br>True positive rate %{y:.2f}<extra></extra>",
            )
        )
    fig.add_trace(
        go.Scatter(
            x=[0, 1],
            y=[0, 1],
            mode="lines",
            name="Random guessing",
            line={"color": t["grid"], "width": 1, "dash": "dash"},
            hoverinfo="skip",
        )
    )
    layout = _base_layout(theme, 460, title)
    fig.update_layout(**layout)
    _axes(fig, theme, "False positive rate", "True positive rate")
    fig.update_xaxes(range=[0, 1])
    fig.update_yaxes(range=[0, 1])
    return fig


def confusion_matrix_heatmap(matrix: list[list[int]], theme: str, title: str) -> go.Figure:
    """2x2 grid of counts measured on the test split."""
    t = _theme(theme)
    labels = ["Inactive (0)", "Active (1)"]
    text = [[str(matrix[0][0]), str(matrix[0][1])], [str(matrix[1][0]), str(matrix[1][1])]]
    fig = go.Figure(
        go.Heatmap(
            z=matrix,
            x=labels,
            y=labels,
            text=text,
            texttemplate="%{text}",
            textfont={"size": 18, "family": "Sora, sans-serif"},
            colorscale=[[0, t["card_alt"]], [1, t["brand"]]],
            showscale=False,
            hovertemplate="Predicted %{x}<br>Actual %{y}<br>%{text} molecules<extra></extra>",
        )
    )
    layout = _base_layout(theme, 340, title)
    fig.update_layout(**layout)
    fig.update_xaxes(title_text="Model predicted", side="bottom", tickfont={"size": 12})
    fig.update_yaxes(title_text="True label", autorange="reversed", tickfont={"size": 12})
    return fig


def feature_importance_bars(table, theme: str, title: str) -> go.Figure:
    """Top inputs by mean decrease in impurity, coloured by feature family."""
    t = _theme(theme)
    ordered = table.sort_values("importance", ascending=True)
    colours = [
        t["accent"] if str(feature).startswith("morgan_") else t["amber"]
        for feature in ordered["feature"]
    ]
    fig = go.Figure(
        go.Bar(
            x=ordered["importance"],
            y=ordered["feature"],
            orientation="h",
            marker={"color": colours},
            hovertemplate="%{y}: %{x:.4f}<extra></extra>",
        )
    )
    layout = _base_layout(theme, 420, title)
    fig.update_layout(**layout, showlegend=False)
    _axes(fig, theme, "Importance (mean decrease in impurity)", "")
    fig.update_yaxes(tickfont={"size": 11})
    return fig


def reliability_plot(points: list[dict], theme: str, title: str = "Reliability diagram") -> go.Figure:
    """Mean predicted probability versus observed active rate, per bin.

    Points come from the saved test probabilities. The dashed diagonal is a
    perfectly calibrated model.
    """
    t = _theme(theme)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[0, 1], y=[0, 1], mode="lines", name="Perfect calibration",
            line={"color": t["grid"], "width": 1, "dash": "dash"}, hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[point["mean_predicted"] for point in points],
            y=[point["observed_rate"] for point in points],
            mode="lines+markers",
            name="Measured",
            line={"color": t["brand"], "width": 2},
            marker={"size": 8, "color": t["accent"]},
            customdata=[[point["count"]] for point in points],
            hovertemplate="Predicted %{x:.2f}<br>Observed %{y:.2f}<br>%{customdata[0]} molecules<extra></extra>",
        )
    )
    layout = _base_layout(theme, 380, title)
    fig.update_layout(**layout)
    _axes(fig, theme, "Mean predicted probability", "Observed active share")
    fig.update_xaxes(range=[0, 1])
    fig.update_yaxes(range=[0, 1])
    return fig


def model_comparison_bars(comparison, theme: str) -> go.Figure:
    """Mean test score per model, for AUC / accuracy / F1."""
    t = _theme(theme)
    fig = go.Figure()
    for key, label, colour in (
        ("mean_roc_auc", "ROC-AUC", t["brand"]),
        ("mean_accuracy", "Accuracy", t["accent"]),
        ("mean_f1", "F1", t["amber"]),
    ):
        fig.add_trace(
            go.Bar(
                x=comparison["model"],
                y=comparison[key],
                name=label,
                marker={"color": colour},
                hovertemplate=f"%{{x}}<br>{label} %{{y:.3f}}<extra></extra>",
            )
        )
    layout = _base_layout(theme, 360, "Mean score per model (test split)")
    fig.update_layout(**layout, barmode="group")
    _axes(fig, theme, y_title="Score")
    fig.update_yaxes(range=[0, 1])
    return fig


def endpoint_balance_chart(balance: dict, theme: str) -> go.Figure:
    """Share of active molecules per endpoint, straight from the dataset file."""
    t = _theme(theme)
    endpoints = list(balance.keys())
    rates = [(balance[name]["positive_rate"] or 0) * 100 for name in endpoints]
    fig = go.Figure(
        go.Bar(
            x=endpoints,
            y=rates,
            marker={"color": t["brand"]},
            hovertemplate="%{x}<br>%{y:.1f}% active<extra></extra>",
        )
    )
    layout = _base_layout(theme, 360, "How rare are actives? (whole dataset)")
    fig.update_layout(**layout)
    _axes(fig, theme, y_title="Active share (%)")
    return fig


# ---------------------------------------------------------------------------
# Batch and comparison heatmaps
# ---------------------------------------------------------------------------
def toxicity_heatmap(probabilities: dict[str, dict[str, float]], theme: str) -> go.Figure:
    """Molecules (rows) x endpoints (columns) of predicted probability."""
    t = _theme(theme)
    names = list(probabilities.keys())
    endpoints = list(next(iter(probabilities.values())).keys())
    z = [[probabilities[name][endpoint] for endpoint in endpoints] for name in names]

    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=endpoints,
            y=names,
            zmin=0,
            zmax=1,
            colorscale=[
                [0.0, t["green_bg"]],
                [0.3, t["mint"]],
                [0.7, t["amber"]],
                [1.0, t["coral"]],
            ],
            colorbar={"title": {"text": "Probability"}, "tickfont": {"size": 11}, "thickness": 12},
            hovertemplate="%{y}<br>%{x}: %{z:.3f}<extra></extra>",
        )
    )
    layout = _base_layout(theme, 150 + 42 * len(names))
    layout["margin"] = {"l": 12, "r": 12, "t": 24, "b": 64}
    fig.update_layout(**layout)
    fig.update_xaxes(tickfont={"size": 10}, tickangle=-35)
    fig.update_yaxes(tickfont={"size": 11})
    return fig
