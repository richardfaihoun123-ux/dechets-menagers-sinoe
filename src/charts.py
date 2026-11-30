"""Fonctions de construction des graphiques Plotly. Une palette cohérente dans toute l'app."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .data import INDICATORS

# Couleurs catégorielles : ordre fixe, une couleur par flux, jamais selon le rang
STREAM_COLORS = {
    "Ordures résiduelles (OMR)": "#257de0",
    "Emballages & papiers": "#f47230",
    "Verre": "#00b894",
    "Biodéchets alimentaires": "#f2a600",
}
STREAM_ORDER = list(STREAM_COLORS)
SEQ_BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
SEQ_RED = ["#fde0de", "#f9b4ae", "#f3837a", "#ec4647", "#c42f33", "#97202a", "#6b1520"]
DIVERGING = [[0, "#1757ac"], [0.5, "#efefef"], [1, "#c42f33"]]
HIGHLIGHT = "#ec4647"
NEUTRAL = "#9c9c9c"
BENCH = "#191919"

LAYOUT = dict(
    font=dict(family="Inter, Segoe UI, sans-serif", size=13),
    margin=dict(l=10, r=10, t=60, b=10),
    hoverlabel=dict(font_size=12),
    legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="left", x=0, title=None),
)


def _style(fig: go.Figure, title: str | None = None, height: int = 420) -> go.Figure:
    fig.update_layout(**LAYOUT, height=height, title=dict(text=title, x=0, font=dict(size=15)) if title else None)
    fig.update_xaxes(showgrid=False, linecolor="rgba(128,128,128,.4)")
    fig.update_yaxes(gridcolor="rgba(128,128,128,.15)", zeroline=False)
    return fig


def label(ind: str) -> str:
    return INDICATORS[ind][0]


def choropleth(df: pd.DataFrame, geo: dict, ind: str, title: str) -> go.Figure:
    higher_better = INDICATORS[ind][1]
    scale = SEQ_BLUE if higher_better else SEQ_RED
    if ind.endswith("_chg_prev") or ind.endswith("_chg_2009"):
        lim = max(abs(df[ind].min()), abs(df[ind].max()))
        fig = px.choropleth(df, geojson=geo, locations="dept_code", featureidkey="properties.code",
                            color=ind, color_continuous_scale=DIVERGING, range_color=(-lim, lim),
                            hover_name="dept", hover_data={"dept_code": False, "region": True, ind: ":.1f"},
                            labels={ind: label(ind), "region": "Région"})
    else:
        fig = px.choropleth(df, geojson=geo, locations="dept_code", featureidkey="properties.code",
                            color=ind, color_continuous_scale=scale,
                            hover_name="dept",
                            hover_data={"dept_code": False, "region": True, ind: ":.1f",
                                        "omr_kg": ":.0f", "sep_rate": ":.1f"},
                            labels={ind: label(ind), "omr_kg": "OMR kg/hab", "sep_rate": "Taux de collecte séparée %",
                                    "region": "Région"})
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_traces(marker_line_color="white", marker_line_width=0.5)
    fig = _style(fig, title, height=560)
    fig.update_layout(coloraxis_colorbar=dict(title=None, thickness=12, len=0.8, orientation="h", y=-0.02, yanchor="top"),
                      margin=dict(l=0, r=0, t=50, b=40))
    fig.update_geos(projection_type="mercator")
    return fig


def ranking_bar(df: pd.DataFrame, ind: str, benchmark: float, n: int, title: str) -> go.Figure:
    higher_better = INDICATORS[ind][1]
    d = df.dropna(subset=[ind]).sort_values(ind, ascending=not higher_better)
    best = d.head(n).assign(group=f"Top {n}")
    worst = d.tail(n).assign(group=f"Flop {n}")
    d = pd.concat([best, worst]).drop_duplicates("dept_code")
    d = d.sort_values(ind)
    colors = {f"Top {n}": "#257de0", f"Flop {n}": HIGHLIGHT}
    fig = px.bar(d, x=ind, y="dept", color="group", orientation="h", color_discrete_map=colors,
                 hover_data={"region": True, ind: ":.1f", "group": False}, labels={ind: label(ind), "dept": "", "region": "Région", "group": "Groupe"},
                 text=d[ind].map(lambda v: f"{v:.0f}" if abs(v) >= 10 else f"{v:.1f}"))
    fig.add_vline(x=benchmark, line_dash="dash", line_color=NEUTRAL,
                  annotation_text=f"Référence {benchmark:.1f}", annotation_position="top")
    fig.update_traces(textposition="outside", cliponaxis=False, marker_line_width=0)
    lo, hi = min(d[ind].min(), benchmark, 0), max(d[ind].max(), benchmark, 0)
    fig.update_xaxes(range=[lo * 1.15, hi * 1.15])
    fig = _style(fig, title, height=max(380, 26 * len(d) + 80))
    fig.update_layout(bargap=0.25)
    return fig


def region_bar(reg: pd.DataFrame, ind: str, national: float, title: str) -> go.Figure:
    higher_better = INDICATORS[ind][1]
    d = reg.sort_values(ind, ascending=True)
    d = d.assign(vs=["Mieux que la référence" if ((v > national) == higher_better) else "Moins bien que la référence"
                     for v in d[ind]])
    fig = px.bar(d, x=ind, y="region", orientation="h", color="vs",
                 color_discrete_map={"Mieux que la référence": "#257de0", "Moins bien que la référence": HIGHLIGHT},
                 text=d[ind].map(lambda v: f"{v:.1f}"), labels={ind: label(ind), "region": "", "n_depts": "Nb de départements", "vs": "Position"},
                 hover_data={"n_depts": True, "vs": False})
    fig.update_traces(textposition="inside", insidetextanchor="end", textfont_color="white")
    fig.add_vline(x=national, line_dash="dash", line_color=NEUTRAL,
                  annotation_text=f"National {national:.1f}", annotation_position="top")
    fig.update_xaxes(range=[0, max(d[ind].max(), national) * 1.05])
    return _style(fig, title, height=460)


def distribution_box(w: pd.DataFrame, ind: str, title: str) -> go.Figure:
    fig = px.box(w, x="year", y=ind, points="outliers", hover_name="dept",
                 labels={ind: label(ind), "year": "Année d'enquête"}, color_discrete_sequence=["#257de0"])
    fig.update_xaxes(type="category")
    return _style(fig, title, height=420)


def stacked_area(nat: pd.DataFrame, title: str) -> go.Figure:
    long = nat.melt(id_vars="year", value_vars=["omr_kg", "pack_kg", "glass_kg", "food_kg"],
                    var_name="s", value_name="kg")
    long["stream"] = long["s"].map({"omr_kg": STREAM_ORDER[0], "pack_kg": STREAM_ORDER[1],
                                    "glass_kg": STREAM_ORDER[2], "food_kg": STREAM_ORDER[3]})
    fig = px.bar(long, x="year", y="kg", color="stream", color_discrete_map=STREAM_COLORS,
                 category_orders={"stream": STREAM_ORDER}, labels={"kg": "kg / habitant / an", "year": "", "stream": "Flux"},
                 hover_data={"kg": ":.1f", "s": False})
    fig.update_xaxes(type="category")
    fig.update_traces(marker_line_color="white", marker_line_width=1.5)
    tot = nat.set_index("year")["oma_kg"]
    fig.add_trace(go.Scatter(x=tot.index.astype(str), y=tot.values + 12, mode="text",
                             text=[f"{v:.0f}" for v in tot.values], showlegend=False, hoverinfo="skip"))
    return _style(fig, title, height=430)


def indexed_lines(nat: pd.DataFrame, title: str) -> go.Figure:
    base = nat.iloc[0]
    d = pd.DataFrame({"year": nat["year"]})
    for col, name in zip(["omr_kg", "pack_kg", "glass_kg"], STREAM_ORDER[:3]):
        d[name] = 100 * nat[col] / base[col]
    long = d.melt(id_vars="year", var_name="stream", value_name="index")
    fig = px.line(long, x="year", y="index", color="stream", color_discrete_map=STREAM_COLORS, markers=True,
                  labels={"index": f"Indice ({int(base['year'])} = 100)", "year": "", "stream": "Flux"},
                  hover_data={"index": ":.1f"})
    fig.add_hline(y=100, line_color=NEUTRAL, line_dash="dot")
    fig.update_traces(line_width=2, marker_size=8)
    fig.update_xaxes(type="category")
    return _style(fig, title, height=430)


def region_lines(reg_year: pd.DataFrame, ind: str, nat_year: pd.DataFrame, highlight: list[str], title: str):
    fig = go.Figure()
    hl_colors = ["#f47230", "#00b894", "#6a4ce2", "#ee7fac", "#f2a600", "#008a17", "#ec4647"]
    color_of = {r: hl_colors[i % len(hl_colors)] for i, r in enumerate(highlight)}
    for r, g in reg_year.groupby("region"):
        on = r in highlight
        fig.add_trace(go.Scatter(x=g["year"], y=g[ind], name=r, mode="lines+markers" if on else "lines",
                                 line=dict(width=2.5 if on else 1, color=color_of.get(r, "rgba(150,150,150,.45)")),
                                 hovertemplate=f"<b>{r}</b><br>%{{x}}: %{{y:.1f}}<extra></extra>",
                                 showlegend=on))
    fig.add_trace(go.Scatter(x=nat_year["year"], y=nat_year[ind], name="National", mode="lines+markers",
                             line=dict(width=3, color="#257de0"),
                             hovertemplate="<b>National</b><br>%{x}: %{y:.1f}<extra></extra>"))
    fig.update_yaxes(title=label(ind))
    fig.update_xaxes(type="category")
    return _style(fig, title, height=430)


def heatmap(w: pd.DataFrame, ind: str, title: str) -> go.Figure:
    p = w.pivot_table(index="region", columns="year", values=ind)
    p = p.loc[p.iloc[:, -1].sort_values(ascending=INDICATORS[ind][1]).index]
    p.columns = [str(c) for c in p.columns]
    fig = px.imshow(p, aspect="auto", text_auto=".0f",
                    color_continuous_scale=SEQ_BLUE if INDICATORS[ind][1] else SEQ_RED,
                    labels=dict(color=label(ind), x="", y=""))
    fig.update_xaxes(type="category", side="bottom", tickangle=0)
    fig = _style(fig, title, height=480)
    fig.update_layout(coloraxis_colorbar=dict(title=None, thickness=12))
    return fig


def quadrant(df: pd.DataFrame, x_ref: float, y_ref: float, title: str, selected: str | None = None) -> go.Figure:
    d = df.copy()
    d["quadrant"] = "Autres"
    d.loc[(d["omr_kg"] > y_ref) & (d["sep_rate"] < x_ref), "quadrant"] = "Prioritaires : OMR élevées, tri faible"
    d.loc[(d["omr_kg"] <= y_ref) & (d["sep_rate"] >= x_ref), "quadrant"] = "Leaders : OMR faibles, tri élevé"
    cmap = {"Prioritaires : OMR élevées, tri faible": HIGHLIGHT, "Leaders : OMR faibles, tri élevé": "#257de0",
            "Autres": NEUTRAL}
    fig = px.scatter(d, x="sep_rate", y="omr_kg", color="quadrant", color_discrete_map=cmap,
                     size="population", size_max=34, hover_name="dept",
                     hover_data={"region": True, "population": ":,", "omr_kg": ":.0f", "sep_rate": ":.1f",
                                 "quadrant": False},
                     labels={"sep_rate": "Taux de collecte séparée (% des OMA)", "region": "Région",
                             "population": "Population", "quadrant": "Segment",
                             "omr_kg": "Ordures résiduelles OMR (kg/habitant)"})
    fig.update_traces(marker=dict(line=dict(color="white", width=1.5), opacity=0.85))
    fig.add_vline(x=x_ref, line_dash="dash", line_color=NEUTRAL)
    fig.add_hline(y=y_ref, line_dash="dash", line_color=NEUTRAL)
    if selected is not None and selected in set(d["dept"]):
        s = d[d["dept"] == selected].iloc[0]
        fig.add_annotation(x=s["sep_rate"], y=s["omr_kg"], text=selected, showarrow=True, arrowhead=2, ax=30, ay=-30)
    for _, s in d.nlargest(3, "omr_kg").iterrows():
        if s["dept"] != selected:
            fig.add_annotation(x=s["sep_rate"], y=s["omr_kg"], text=s["dept"], showarrow=False, yshift=14,
                               font=dict(size=11))
    return _style(fig, title, height=520)


def dept_vs_bench(dept_ts: pd.DataFrame, reg_ts: pd.DataFrame, nat_ts: pd.DataFrame, ind: str, dept: str,
                  region: str, title: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=nat_ts["year"], y=nat_ts[ind], name="National", mode="lines+markers",
                             line=dict(color=NEUTRAL, width=2, dash="dash")))
    fig.add_trace(go.Scatter(x=reg_ts["year"], y=reg_ts[ind], name=f"Région : {region}", mode="lines+markers",
                             line=dict(color="#f47230", width=2)))
    fig.add_trace(go.Scatter(x=dept_ts["year"], y=dept_ts[ind], name=dept, mode="lines+markers+text",
                             line=dict(color="#257de0", width=3), text=[f"{v:.0f}" for v in dept_ts[ind]],
                             textposition="top center"))
    fig.update_yaxes(title=label(ind))
    fig.update_xaxes(type="category")
    return _style(fig, title, height=430)


def composition_bar(rows: pd.DataFrame, title: str) -> go.Figure:
    """rows: columns entity, omr_kg, pack_kg, glass_kg, food_kg."""
    long = rows.melt(id_vars="entity", value_vars=["omr_kg", "pack_kg", "glass_kg", "food_kg"], var_name="s",
                     value_name="kg")
    long["stream"] = long["s"].map(dict(zip(["omr_kg", "pack_kg", "glass_kg", "food_kg"], STREAM_ORDER)))
    fig = px.bar(long, y="entity", x="kg", color="stream", orientation="h", color_discrete_map=STREAM_COLORS,
                 category_orders={"stream": STREAM_ORDER}, labels={"kg": "kg / habitant", "entity": "", "stream": "Flux"},
                 hover_data={"kg": ":.1f", "s": False})
    fig.update_traces(marker_line_color="white", marker_line_width=1.5)
    fig = _style(fig, title, height=340)
    fig.update_layout(legend=dict(y=-0.3))
    return fig


def score_bar(sc: pd.DataFrame, title: str, n: int = 15) -> go.Figure:
    d = pd.concat([sc.head(n).assign(g="Top"), sc.tail(n).assign(g="Flop")]).drop_duplicates("dept")
    d = d.sort_values("score")
    fig = px.bar(d, x="score", y="dept", orientation="h", color="g",
                 color_discrete_map={"Top": "#257de0", "Flop": HIGHLIGHT},
                 text=d["score"].map(lambda v: f"{v:.0f}"), labels={"score": "Score composite (0-100)", "dept": "", "region": "Région", "g": "Groupe"},
                 hover_data={"region": True, "g": False})
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_xaxes(range=[0, 112])
    return _style(fig, title, height=max(400, 22 * len(d) + 80))


def whatif_bar(before: dict, after: dict, title: str) -> go.Figure:
    rows = []
    for k, lbl in [("omr_kg", "Ordures résiduelles (kg/hab)"), ("sep_rate", "Taux de collecte séparée (%)")]:
        rows += [dict(metric=lbl, scenario="Observé", value=before[k]),
                 dict(metric=lbl, scenario="Simulé", value=after[k])]
    d = pd.DataFrame(rows)
    fig = px.bar(d, x="scenario", y="value", color="scenario", facet_col="metric", text=d["value"].round(1),
                 color_discrete_map={"Observé": NEUTRAL, "Simulé": "#257de0"})
    fig.update_yaxes(matches=None, showticklabels=True, title=None)
    fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(showlegend=False)
    fig.update_xaxes(title=None)
    return _style(fig, title, height=380)
