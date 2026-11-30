"""Une fonction par section du tableau de bord. Chaque section répond à une question analytique."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import streamlit as st

from . import charts as C
from .data import INDICATORS, RAW_URL, SOURCE_URL, aggregate, clean_long, load_geojson


@dataclass
class Ctx:
    """Tout ce dont les sections ont besoin, calculé une fois à partir des filtres de la barre latérale."""
    w_all: pd.DataFrame        # tous les départements, toutes les années (périmètre appliqué, SANS filtre région)
    w: pd.DataFrame            # périmètre + filtre région, toutes les années
    year: int
    prev_year: int | None
    years: list[int]
    ind: str
    include_overseas: bool
    regions: list[str]

    @property
    def cur(self) -> pd.DataFrame:
        return self.w[self.w["year"] == self.year]

    @property
    def nat(self) -> pd.DataFrame:
        """Agrégat national (périmètre) par année : la référence."""
        return aggregate(self.w_all, ["year"])

    def nat_val(self, col: str, year: int | None = None) -> float:
        n = self.nat
        return float(n.loc[n["year"] == (year or self.year), col].iloc[0])

    @property
    def scope_label(self) -> str:
        s = "France y compris outre-mer" if self.include_overseas else "France métropolitaine"
        return s + (f" · {len(self.regions)} région(s) sélectionnée(s)" if self.regions else "")


def _fmt(v: float, d: int = 1) -> str:
    return f"{v:,.{d}f}".replace(",", " ")


def _benchmark_value(ctx: Ctx, ind: str) -> float:
    if ind in ("omr_chg_prev", "omr_chg_2009"):
        return float(ctx.w_all.loc[ctx.w_all["year"] == ctx.year, ind].median())
    return ctx.nat_val(ind)


# ---------------------------------------------------------------- 1. Accroche & contexte
def hook(ctx: Ctx) -> None:
    st.title("Où les ordures ménagères résiduelles restent-elles trop élevées, et où faut-il agir ?")
    st.markdown(
        """
**Le problème.** Chaque année, le service public collecte plusieurs centaines de kilos de déchets ménagers par
habitant. La part qui n'est *pas* triée, les **ordures ménagères résiduelles (OMR)**, est incinérée ou enfouie :
c'est le flux le plus coûteux et le plus polluant. La loi AGEC (2020) fixe un objectif de réduction des déchets
ménagers par habitant et, depuis le **1er janvier 2024**, les collectivités doivent proposer le **tri à la source des
biodéchets**. Savoir *quels territoires sont en retard* et *à quel rythme ils progressent* est le point de départ pour
cibler les financements et l'accompagnement.
"""
    )
    c1, c2 = st.columns([1.15, 1])
    with c1:
        st.subheader("Pour qui est ce tableau de bord ?")
        st.markdown(
            """
**Un chargé de mission prévention et planification des déchets** en Région (Conseil régional, qui pilote le
*PRPGD*, le plan régional de prévention et de gestion des déchets) ou à la direction régionale de l'ADEME.
Ce tableau de bord l'aide à décider :
- **où** cibler les subventions et l'accompagnement technique (départements du quadrant *prioritaire*) ;
- **quoi** pousser : davantage de tri des emballages et du verre, ou le déploiement de la collecte des biodéchets ;
- **de quels pairs** s'inspirer (départements à faibles OMR dans des régions comparables) ;
- **quoi surveiller** lors de la prochaine enquête (anomalies, ralentissement des progrès).
"""
        )
        st.subheader("Questions métier")
        st.markdown(
            """
1. **Comment la collecte a-t-elle évolué depuis 2009**, et les progrès accélèrent-ils ou ralentissent-ils ? *(Tendances)*
2. **Quelles régions et quels départements sont les plus et les moins performants**, et quel est l'écart ? *(Carte et classement)*
3. **Comment un département se situe-t-il** par rapport à sa région et à la moyenne nationale ? *(Benchmark)*
4. **Quels territoires demandent une attention particulière** (OMR élevées *et* tri faible), et où sont les anomalies ? *(Scorecard)*
5. **Quels flux expliquent le résultat**, et que changerait la collecte des biodéchets ? *(Composition et simulation)*
"""
        )
    with c2:
        st.subheader("Les données")
        long, rep = clean_long()
        st.markdown(
            f"""
**SINOE® - Performance de collecte OMA par type de déchet et par département** (ADEME), publié sur
[data.gouv.fr]({SOURCE_URL}).

- **{rep['clean_rows']:,} lignes** · une ligne = année d'enquête × département × type de déchet
- **Années d'enquête :** {', '.join(map(str, rep['years']))} (enquête nationale *Collecte*, tous les deux ans)
- **{long['dept_code'].nunique()} territoires** (96 départements métropolitains + outre-mer)
- **4 flux :** ordures résiduelles (OMR), emballages et papiers, verre, biodéchets alimentaires
- **Mesures :** tonnages collectés, population résidente, kg par habitant
""".replace(",", " ").replace("  ", ", ")
        )
        st.info(
            "**OMA** (ordures ménagères et assimilées) = OMR + collectes séparées (emballages et papiers, verre, "
            "biodéchets) assurées par le service public. Elles **excluent les déchèteries** : ce n'est donc pas la "
            "totalité des déchets produits par les ménages."
        )
        st.caption(f"Fichier brut utilisé : {RAW_URL}")
    st.markdown("---")
    st.markdown("**Fil de l'histoire :** Pourquoi c'est important → KPI exécutifs → Où → Quand → Benchmark → "
                "Zones d'attention → Simulation → Qualité des données → **Aide à la décision**. "
                "Utilisez la barre latérale pour naviguer et filtrer.")


# ---------------------------------------------------------------- 2. Vue exécutive
def executive(ctx: Ctx) -> None:
    st.title("Vue exécutive")
    st.caption(f"{ctx.scope_label} · enquête {ctx.year}" + (f" · écarts vs {ctx.prev_year}" if ctx.prev_year else ""))
    cur = ctx.cur
    if cur.empty:
        st.warning("Aucune donnée pour cette sélection.")
        return
    agg = aggregate(cur, ["year"]).iloc[0]
    prev = ctx.w[ctx.w["year"] == ctx.prev_year] if ctx.prev_year else pd.DataFrame()
    pagg = aggregate(prev, ["year"]).iloc[0] if not prev.empty else None
    first = ctx.w[ctx.w["year"] == ctx.years[0]]
    fagg = aggregate(first, ["year"]).iloc[0]

    def delta(col, unit=""):
        if pagg is None:
            return None
        return f"{agg[col] - pagg[col]:+.1f}{unit}"

    food_ok = int((cur["food_kg"] >= 1).sum())
    k = st.columns(5)
    k[0].metric("Déchets collectés (OMA)", f"{agg['oma_kg']:.0f} kg/hab", delta("oma_kg", " kg"),
                delta_color="inverse", help="Tonnage total OMA / population résidente (pondéré par la population).")
    k[1].metric("Ordures résiduelles (OMR)", f"{agg['omr_kg']:.0f} kg/hab", delta("omr_kg", " kg"),
                delta_color="inverse", help="La poubelle non triée : le flux à réduire en priorité.")
    k[2].metric("Taux de collecte séparée", f"{agg['sep_rate']:.1f} %", delta("sep_rate", " pts"),
                help="(Emballages et papiers + verre + biodéchets) / OMA.")
    k[3].metric("Emballages + verre triés", f"{agg['pack_kg'] + agg['glass_kg']:.0f} kg/hab",
                None if pagg is None else f"{(agg['pack_kg'] + agg['glass_kg']) - (pagg['pack_kg'] + pagg['glass_kg']):+.1f} kg")
    k[4].metric("Couverture biodéchets", f"{food_ok} / {len(cur)} dép.",
                help="Départements qui collectent séparément au moins 1 kg de biodéchets par habitant.")

    best = cur.nsmallest(1, "omr_kg").iloc[0]
    worst = cur.nlargest(1, "omr_kg").iloc[0]
    k2 = st.columns(5)
    chg = 100 * (agg["omr_kg"] / fagg["omr_kg"] - 1)
    k2[0].metric(f"OMR vs {ctx.years[0]}", f"{chg:+.1f} %",
                 help="OMR en kg/hab, pondérées par la population.")
    k2[1].metric("Meilleur département", f"{best['omr_kg']:.0f} kg/hab",
                 help="Département aux ordures résiduelles par habitant les plus basses.")
    k2[1].caption(f"🟦 {best['dept']}")
    k2[2].metric("Plus en retard", f"{worst['omr_kg']:.0f} kg/hab",
                 help="Département aux ordures résiduelles par habitant les plus élevées.")
    k2[2].caption(f"🟥 {worst['dept']}")
    k2[3].metric("Écart pire / meilleur", f"× {worst['omr_kg'] / best['omr_kg']:.1f}",
                 help="Rapport entre les OMR par habitant les plus élevées et les plus basses.")
    k2[4].metric(f"Population couverte ({len(cur)} dép.)", f"{agg['population'] / 1e6:.1f} M")

    # Phrase de synthèse générée à partir des données
    nat = aggregate(ctx.w, ["year"])
    pace = nat.set_index("year")["omr_kg"].diff().dropna()
    last_pace = pace.iloc[-1] / 2 if len(pace) else np.nan
    first_pace = pace.iloc[0] / 2 if len(pace) else np.nan
    st.success(
        f"**En {ctx.year}, chaque habitant a produit {agg['omr_kg']:.0f} kg d'ordures résiduelles "
        f"({chg:+.0f} % vs {ctx.years[0]}).** Seuls {agg['sep_rate']:.0f} % des déchets collectés ont été triés. "
        f"L'évolution annuelle est passée de {first_pace:+.1f} kg/an ({ctx.years[0]}-{ctx.years[1]}) à "
        f"{last_pace:+.1f} kg/an sur la dernière période : "
        f"**{'les progrès ralentissent' if last_pace > first_pace else 'les progrès se maintiennent'}**. "
        f"{worst['dept']} produit × {worst['omr_kg'] / best['omr_kg']:.1f} plus d'ordures résiduelles par habitant "
        f"que {best['dept']}."
    )
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(C.stacked_area(nat, "Ce qui est collecté par habitant, par flux (kg/hab/an)"),
                        width="stretch")
    with c2:
        reg = aggregate(cur, ["region"])
        st.plotly_chart(C.region_bar(reg, "omr_kg", ctx.nat_val("omr_kg"),
                                     f"Ordures résiduelles par région en {ctx.year} vs national"),
                        width="stretch")


# ---------------------------------------------------------------- 3. Où ?
def territorial(ctx: Ctx) -> None:
    st.title("Où ? Performance des territoires")
    st.caption(f"Q2 · Quels territoires sont les plus et les moins performants ? · {ctx.scope_label} · {ctx.year}")
    ind = ctx.ind
    cur = ctx.cur.dropna(subset=[ind])
    if cur.empty:
        st.warning("Aucune donnée pour cet indicateur / cette sélection (les indicateurs d'évolution "
                   "nécessitent deux enquêtes).")
        return
    bench = _benchmark_value(ctx, ind)
    higher_better = INDICATORS[ind][1]
    best = cur.sort_values(ind, ascending=not higher_better).iloc[0]
    worst = cur.sort_values(ind, ascending=higher_better).iloc[0]
    m = st.columns(4)
    m[0].metric("Référence nationale", _fmt(bench))
    m[1].metric("Département médian", _fmt(cur[ind].median()))
    m[2].metric("Meilleur département", _fmt(best[ind]))
    m[2].caption(f"🟦 {best['dept']}")
    m[3].metric("Moins bon département", _fmt(worst[ind]))
    m[3].caption(f"🟥 {worst['dept']}")

    c1, c2 = st.columns([1.1, 1])
    with c1:
        metro = cur[~cur["is_overseas"]]
        st.plotly_chart(C.choropleth(metro, load_geojson(), ind, f"{C.label(ind)} · {ctx.year}"),
                        width="stretch")
        if ctx.include_overseas and cur["is_overseas"].any():
            st.caption("Territoires d'outre-mer (absents de la carte) :")
            st.dataframe(cur[cur["is_overseas"]][["dept", ind]].round(1)
                         .rename(columns={"dept": "Territoire", ind: C.label(ind)}),
                         hide_index=True, width="stretch")
    with c2:
        n = st.slider("Top / Flop N", 3, 15, 8, key="topn")
        st.plotly_chart(C.ranking_bar(cur, ind, bench, n, f"Les {n} meilleurs et les {n} moins bons départements"),
                        width="stretch")
    c3, c4 = st.columns(2)
    with c3:
        reg = aggregate(cur, ["region"])
        if ind in reg.columns:
            st.plotly_chart(C.region_bar(reg, ind, bench, "Régions vs référence nationale"),
                            width="stretch")
        else:
            st.info("L'agrégation régionale n'est pas définie pour les indicateurs d'évolution : "
                    "voir la carte et le classement.")
    with c4:
        st.plotly_chart(C.distribution_box(ctx.w.dropna(subset=[ind]), ind,
                                           "Distribution des départements par enquête (points = valeurs atypiques)"),
                        width="stretch")
    st.markdown(
        "**Lecture :** la carte montre une nette **fracture entre l'Ouest/Est et l'arc méditerranéen**. L'Ouest et "
        "l'Est (Pays de la Loire, Bretagne, Bourgogne-Franche-Comté, Grand Est) combinent faibles OMR et tri élevé, "
        "tandis que l'arc méditerranéen (PACA, Corse, une partie de l'Occitanie) et l'Île-de-France sont à l'opposé."
    )


# ---------------------------------------------------------------- 4. Quand ?
def trends(ctx: Ctx) -> None:
    st.title("Quand ? Tendances et composition")
    st.caption(f"Q1 et Q5 · Comment la collecte a-t-elle évolué, et quels flux l'expliquent ? · {ctx.scope_label}")
    nat = aggregate(ctx.w, ["year"])
    first, last = nat.iloc[0], nat.iloc[-1]
    m = st.columns(4)
    for col, (c, lbl, unit) in zip(m, [("omr_kg", "Ordures résiduelles", "kg"),
                                        ("pack_kg", "Emballages & papiers", "kg"),
                                        ("glass_kg", "Verre", "kg"), ("sep_rate", "Taux de tri", "pts")]):
        diff = last[c] - first[c]
        col.metric(f"{lbl} {int(first['year'])} → {int(last['year'])}",
                   f"{last[c]:.1f}", f"{diff:+.1f} {unit} ({100 * diff / first[c]:+.0f} %)",
                   delta_color="inverse" if c == "omr_kg" else "normal")
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(C.stacked_area(nat, "Déchets collectés par habitant, par flux"), width="stretch")
    with c2:
        st.plotly_chart(C.indexed_lines(nat, "Évolution en indice : les OMR baissent, le tri progresse"),
                        width="stretch")
    ind = ctx.ind if ctx.ind in ("omr_kg", "oma_kg", "sep_rate", "pack_kg", "glass_kg", "food_kg") else "omr_kg"
    reg_year = aggregate(ctx.w, ["region", "year"])
    regions = sorted(reg_year["region"].unique())
    default = [r for r in ["Provence-Alpes-Côte d'Azur", "Pays de la Loire"] if r in regions]
    hl = st.multiselect("Régions à mettre en évidence", regions, default=default, key="hl_regions")
    c3, c4 = st.columns(2)
    with c3:
        st.plotly_chart(C.region_lines(reg_year, ind, aggregate(ctx.w_all, ["year"]), hl,
                                       f"{C.label(ind)} : régions vs national"), width="stretch")
    with c4:
        st.plotly_chart(C.heatmap(reg_year, ind, f"{C.label(ind)} par région et par enquête"), width="stretch")
    pace = nat.set_index("year")["omr_kg"].diff() / 2
    st.markdown(
        f"**Lecture :** les ordures résiduelles ont baissé de **{first['omr_kg'] - last['omr_kg']:.0f} kg/hab** entre "
        f"{int(first['year'])} et {int(last['year'])}, pendant que le tri des emballages et du verre progressait. "
        f"Mais le rythme annuel de baisse est passé de **{-pace.iloc[1]:.1f} kg/an** à **{-pace.iloc[-1]:.1f} kg/an**, "
        f"et la collecte des biodéchets reste marginale (**{last['food_kg']:.1f} kg/hab**)."
    )


# ---------------------------------------------------------------- 5. Benchmark
def benchmark(ctx: Ctx) -> None:
    st.title("Benchmark d'un département")
    st.caption("Q3 · Comment un département se situe-t-il par rapport à sa région et à la moyenne nationale ? "
               "Exploration : France → Région → Département")
    regions = sorted(ctx.w_all["region"].unique())
    c1, c2, c3 = st.columns(3)
    default_r = ctx.regions[0] if ctx.regions else "Provence-Alpes-Côte d'Azur"
    region = c1.selectbox("Région", regions, index=regions.index(default_r) if default_r in regions else 0)
    depts = sorted(ctx.w_all.loc[ctx.w_all["region"] == region, "dept"].unique())
    dept = c2.selectbox("Département", depts)
    years = sorted(ctx.w_all.loc[ctx.w_all["dept"] == dept, "year"].unique())
    year = c3.selectbox("Année d'enquête", years[::-1],
                        index=0 if ctx.year not in years else years[::-1].index(ctx.year))

    d_ts = ctx.w_all[ctx.w_all["dept"] == dept].sort_values("year")
    r_ts = aggregate(ctx.w_all[ctx.w_all["region"] == region], ["year"])
    n_ts = aggregate(ctx.w_all, ["year"])
    d = d_ts[d_ts["year"] == year].iloc[0]
    r = r_ts[r_ts["year"] == year].iloc[0]
    n = n_ts[n_ts["year"] == year].iloc[0]

    rows = []
    for col, lbl, hb in [("omr_kg", "Ordures résiduelles OMR (kg/hab)", False),
                         ("oma_kg", "Total OMA (kg/hab)", False),
                         ("sep_rate", "Taux de collecte séparée (%)", True),
                         ("pack_kg", "Emballages & papiers (kg/hab)", True),
                         ("glass_kg", "Verre (kg/hab)", True),
                         ("food_kg", "Biodéchets alimentaires (kg/hab)", True)]:
        diff = d[col] - n[col]
        rows.append({"Indicateur": lbl, "Département": d[col], "Région": r[col], "National": n[col],
                     "Écart vs national": diff,
                     "% vs national": 100 * diff / n[col] if n[col] else np.nan,
                     "Statut": "✅ mieux" if (diff > 0) == hb or diff == 0 else "⚠️ moins bien"})
    tab = pd.DataFrame(rows)
    st.subheader(f"{dept} · {year} : valeur réelle vs référence")
    st.dataframe(tab.style.format({"Département": "{:.1f}", "Région": "{:.1f}", "National": "{:.1f}",
                                   "Écart vs national": "{:+.1f}", "% vs national": "{:+.1f} %"}),
                 hide_index=True, width="stretch")
    rank = ctx.w_all[ctx.w_all["year"] == year]["omr_kg"].rank().loc[d.name] if d.name in ctx.w_all.index else None
    tot = (ctx.w_all["year"] == year).sum()
    if rank is not None:
        st.caption(f"Rang sur les ordures résiduelles (1 = les plus basses) : **{int(rank)} / {tot}**"
                   + (f" · évolution vs {int(d['prev_year'])} : {d['omr_chg_prev']:+.1f} %"
                      if pd.notna(d["prev_year"]) else ""))
    c1, c2 = st.columns([1.3, 1])
    ind = ctx.ind if ctx.ind in ("omr_kg", "oma_kg", "sep_rate", "pack_kg", "glass_kg", "food_kg") else "omr_kg"
    with c1:
        st.plotly_chart(C.dept_vs_bench(d_ts, r_ts, n_ts, ind, dept, region,
                                        f"{C.label(ind)} : {dept} vs région vs national"), width="stretch")
    with c2:
        comp = pd.DataFrame([{"entity": dept, **{c: d[c] for c in ["omr_kg", "pack_kg", "glass_kg", "food_kg"]}},
                             {"entity": region, **{c: r[c] for c in ["omr_kg", "pack_kg", "glass_kg", "food_kg"]}},
                             {"entity": "National", **{c: n[c] for c in ["omr_kg", "pack_kg", "glass_kg", "food_kg"]}}])
        st.plotly_chart(C.composition_bar(comp, f"Ce qui est collecté ({year})"), width="stretch")
        peers = ctx.w_all[(ctx.w_all["year"] == year) & (ctx.w_all["region"] == region)]
        bestpeer = peers.nsmallest(1, "omr_kg").iloc[0]
        if bestpeer["dept"] != dept:
            st.info(f"**Département pair dont s'inspirer dans la région :** {bestpeer['dept']} "
                    f"({bestpeer['omr_kg']:.0f} kg/hab d'OMR, {bestpeer['sep_rate']:.0f} % trié).")
        else:
            st.success(f"{dept} est le meilleur département de sa région sur les ordures résiduelles.")


# ---------------------------------------------------------------- 6. Zones d'attention & scorecard
def compute_score(cur: pd.DataFrame, w_omr: float, w_sep: float, w_trend: float) -> pd.DataFrame:
    d = cur.dropna(subset=["omr_kg", "sep_rate"]).copy()
    d["omr_chg_2009"] = d["omr_chg_2009"].fillna(d["omr_chg_2009"].median())

    def mm(s, higher_better):
        rng = s.max() - s.min()
        x = (s - s.min()) / rng if rng else s * 0 + 0.5
        return 100 * (x if higher_better else 1 - x)

    d["s_omr"] = mm(d["omr_kg"], False)
    d["s_sep"] = mm(d["sep_rate"], True)
    d["s_trend"] = mm(d["omr_chg_2009"], False)
    tot = w_omr + w_sep + w_trend or 1
    d["score"] = (w_omr * d["s_omr"] + w_sep * d["s_sep"] + w_trend * d["s_trend"]) / tot
    return d.sort_values("score", ascending=False)


def attention(ctx: Ctx) -> None:
    st.title("Quels territoires demandent une attention particulière ?")
    st.caption(f"Q4 · Segmentation, scorecard et anomalies · {ctx.scope_label} · {ctx.year}")
    cur = ctx.cur
    if cur.empty:
        st.warning("Aucune donnée pour cette sélection.")
        return
    x_ref, y_ref = ctx.nat_val("sep_rate"), ctx.nat_val("omr_kg")
    st.plotly_chart(C.quadrant(cur, x_ref, y_ref, "Ordures résiduelles vs effort de tri (bulle = population ; "
                                                  "pointillés = moyennes nationales)"), width="stretch")
    prio = cur[(cur["omr_kg"] > y_ref) & (cur["sep_rate"] < x_ref)].sort_values("omr_kg", ascending=False)
    corr = cur[["omr_kg", "sep_rate"]].corr().iloc[0, 1]
    st.markdown(
        f"**{len(prio)} départements** sont dans le **quadrant prioritaire** (OMR supérieures à la moyenne *et* tri "
        f"inférieur à la moyenne), soit **{prio['population'].sum() / 1e6:.1f} M d'habitants**. "
        f"Entre départements, taux de tri et ordures résiduelles sont fortement liés (corrélation r = {corr:.2f}) : "
        "c'est une association, pas une preuve de causalité."
    )
    with st.expander(f"Liste des départements prioritaires ({len(prio)})", expanded=False):
        st.dataframe(prio[["dept", "region", "omr_kg", "sep_rate", "food_kg", "population"]].round(1)
                     .rename(columns={"dept": "Département", "region": "Région", "omr_kg": "OMR kg/hab",
                                      "sep_rate": "Taux de tri %", "food_kg": "Biodéchets kg/hab",
                                      "population": "Population"}),
                     hide_index=True, width="stretch")

    st.subheader("Scorecard de performance composite")
    st.markdown(
        "Score (0-100) = moyenne pondérée de trois sous-scores **normalisés min-max** sur les départements de la "
        "sélection : **faibles ordures résiduelles** (OMR kg/hab), **tri élevé** (taux de collecte séparée), "
        "**forte amélioration** (évolution des OMR depuis la première enquête). "
        "⚠️ *Les poids sont un choix de modélisation, pas une vérité objective : modifiez-les et vérifiez si le "
        "classement tient.*"
    )
    c = st.columns(3)
    w1 = c[0].slider("Poids : niveau d'ordures résiduelles", 0, 100, 40, 5)
    w2 = c[1].slider("Poids : taux de tri", 0, 100, 30, 5)
    w3 = c[2].slider("Poids : amélioration depuis la première enquête", 0, 100, 30, 5)
    sc = compute_score(cur, w1, w2, w3)
    c1, c2 = st.columns([1, 1])
    with c1:
        st.plotly_chart(C.score_bar(sc, "Meilleurs et moins bons scores composites", n=10), width="stretch")
    with c2:
        st.markdown("**Anomalies à investiguer**")
        out = cur[cur["outlier_omr"]][["dept", "region", "omr_kg"]].assign(
            motif="Valeur atypique (Tukey 1,5×IQR) sur les OMR kg/hab").rename(
            columns={"dept": "Département", "region": "Région", "omr_kg": "OMR kg/hab"})
        jumps = ctx.w[ctx.w["jump_flag"]][["dept", "region", "year", "omr_kg_prev", "omr_kg", "omr_chg_prev"]].rename(
            columns={"dept": "Département", "region": "Région", "year": "Année", "omr_kg_prev": "OMR enquête préc.",
                     "omr_kg": "OMR kg/hab", "omr_chg_prev": "Évolution %"})
        st.dataframe(out.round(1), hide_index=True, width="stretch")
        st.caption("Sauts de plus de ±20 % entre deux enquêtes (toutes années) : changements probables de "
                   "périmètre ou de déclaration, à vérifier avant de conclure.")
        st.dataframe(jumps.round(1), hide_index=True, width="stretch")
    st.session_state["score_table"] = sc


# ---------------------------------------------------------------- 7. Simulation
def whatif(ctx: Ctx) -> None:
    st.title("Simulation : que changerait davantage de tri ?")
    st.warning("🧪 **SIMULATION** : les valeurs ci-dessous sont des scénarios calculés à partir de vos hypothèses, "
               "**pas des résultats observés**.")
    cur = ctx.cur
    scope_choice = st.radio("Appliquer à", ["Sélection actuelle", "Un département"], horizontal=True)
    if scope_choice == "Un département":
        dept = st.selectbox("Département", sorted(cur["dept"].unique()))
        cur = cur[cur["dept"] == dept]
    a = aggregate(cur, ["year"]).iloc[0]
    c = st.columns(2)
    food_share = c[0].slider("Part des OMR détournée vers la collecte des biodéchets (%)", 0, 40, 10,
                             help="Les campagnes de caractérisation de l'ADEME (MODECOM) montrent que les biodéchets "
                                  "représentent une part importante de la poubelle résiduelle ; le taux de captage "
                                  "choisi ici est une hypothèse.")
    recy_gain = c[1].slider("Hausse du tri des emballages et du verre (%)", 0, 50, 15,
                            help="On suppose que les tonnes triées en plus sortent de la poubelle résiduelle.")
    before = {"omr_kg": a["omr_kg"], "sep_rate": a["sep_rate"]}
    diverted_food = a["omr_kg"] * food_share / 100
    extra_recy = (a["pack_kg"] + a["glass_kg"]) * recy_gain / 100
    omr_new = max(a["omr_kg"] - diverted_food - extra_recy, 0)
    sep_new = 100 * (a["oma_kg"] - omr_new) / a["oma_kg"]
    after = {"omr_kg": omr_new, "sep_rate": sep_new}
    m = st.columns(3)
    m[0].metric("Ordures résiduelles simulées", f"{omr_new:.0f} kg/hab", f"{omr_new - a['omr_kg']:+.0f} kg",
                delta_color="inverse")
    m[1].metric("Taux de collecte séparée simulé", f"{sep_new:.1f} %", f"{sep_new - a['sep_rate']:+.1f} pts")
    m[2].metric("Tonnes sorties de la poubelle résiduelle",
                f"{(a['omr_kg'] - omr_new) * a['population'] / 1e6:,.0f} kt".replace(",", " "))
    st.plotly_chart(C.whatif_bar(before, after, "Observé vs simulé"), width="stretch")
    best = ctx.w_all[ctx.w_all["year"] == ctx.year]["omr_kg"].quantile(0.25)
    st.caption(f"Hypothèses : le total des OMA reste constant ; les tonnes détournées passent des OMR vers les "
               f"collectes séparées. Pour comparaison, le meilleur quart des départements a déjà des OMR "
               f"inférieures à {best:.0f} kg/hab.")


# ---------------------------------------------------------------- 8. Explorateur & qualité
def explorer(ctx: Ctx) -> None:
    st.title("Explorateur de données et qualité des données")
    long, rep = clean_long()
    t1, t2 = st.tabs(["Tableau interactif et export", "Rapport qualité et transformations"])
    with t1:
        cols = {"year": "Année", "region": "Région", "dept_code": "Code", "dept": "Département",
                "population": "Population", "omr_kg": "OMR kg/hab", "pack_kg": "Emballages kg/hab",
                "glass_kg": "Verre kg/hab", "food_kg": "Biodéchets kg/hab", "oma_kg": "OMA kg/hab",
                "sep_rate": "Taux de tri %", "omr_chg_prev": "OMR Δ vs préc. %", "outlier_omr": "Atypique",
                "jump_flag": "Saut >20 %"}
        q = st.text_input("Rechercher un département ou une région", "")
        yrs = st.multiselect("Années", ctx.years, default=[ctx.year])
        t = ctx.w[ctx.w["year"].isin(yrs)] if yrs else ctx.w
        if q:
            t = t[t["dept"].str.contains(q, case=False) | t["region"].str.contains(q, case=False)]
        t = t[list(cols)].rename(columns=cols).round(2)
        st.dataframe(t, hide_index=True, width="stretch", height=420,
                     column_config={"Taux de tri %": st.column_config.ProgressColumn(
                         "Taux de tri %", min_value=0, max_value=60, format="%.1f")})
        st.download_button("⬇️ Télécharger ce tableau (CSV)", t.to_csv(index=False, sep=";", decimal=",")
                           .encode("utf-8-sig"), file_name="sinoe_oma_filtre.csv", mime="text/csv")
        if "score_table" in st.session_state:
            sc = st.session_state["score_table"][["dept", "region", "score", "s_omr", "s_sep", "s_trend"]].round(1)
            st.download_button("⬇️ Télécharger le dernier scorecard (CSV)",
                               sc.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                               file_name="sinoe_scorecard.csv", mime="text/csv")
    with t2:
        c = st.columns(4)
        c[0].metric("Lignes brutes", rep["raw_rows"])
        c[1].metric("Valeurs manquantes", rep["missing_values"])
        c[2].metric("Doublons", rep["duplicates"])
        c[3].metric("Ratios incohérents", rep["ratio_mismatches"],
                    help=f"kg/hab recalculés vs ratio publié, écart max {rep['ratio_max_abs_gap']:.3f} kg (arrondi).")
        cov = long.pivot_table(index="stream", columns="year", values="dept_code", aggfunc="nunique")
        cov.index.name = "Flux"
        st.markdown("**Couverture : nombre de territoires déclarant chaque flux**")
        st.dataframe(cov, width="stretch")
        st.markdown(
            f"""
**Étapes de nettoyage et de transformation**
1. Lecture du CSV en texte ; conversion des virgules décimales (`134208,68`) en nombres ; codes département
   conservés en texte (`01`, `2A`, `971`).
2. Contrôles : valeurs manquantes ({rep['missing_values']}), doublons année × département × flux
   ({rep['duplicates']}), tonnages négatifs ({rep['negative_rows']}), codes de flux inconnus
   ({len(rep['unknown_stream_codes'])}), population cohérente entre les flux ({rep['inconsistent_population']}
   incohérence).
3. **Validation :** kg/hab recalculés (tonnes × 1000 / population) et comparés au ratio publié :
   {rep['ratio_mismatches']} écart supérieur à 0,01 kg.
4. Pivot en une ligne par département × année ; calcul des OMA, du taux de tri, de l'évolution vs enquête
   précédente et vs première enquête.
5. **Tous les agrégats sont pondérés par la population** (somme des tonnes / somme des populations), jamais une
   moyenne de ratios.
6. Détection d'anomalies : valeurs atypiques de Tukey sur les OMR par année, et sauts de plus de ±20 % entre deux
   enquêtes.

**Hypothèses documentées**
- Un flux biodéchets **non déclaré** pour un département-année est compté à **0 t** (pas de collecte séparée
  déclarée). Les biodéchets ne sont déclarés que par 13 territoires en 2009 et 52 en 2021.
- **{len(rep['zero_tonnage_rows'])} lignes à 0 t** (surtout emballages/verre en outre-mer) : conservées, car il
  s'agit d'absences de service plausibles.
- Les **territoires d'outre-mer** sont exclus par défaut : couverture irrégulière (Mayotte, Saint-Barthélemy,
  Saint-Martin, Polynésie, Nouvelle-Calédonie n'apparaissent que dans certaines enquêtes) et absents de la carte.
  Cochez l'option dans la barre latérale pour les inclure. Les **96 départements métropolitains sont présents dans
  les 7 enquêtes**.
- Les ratios par habitant utilisent la population **résidente** : les départements touristiques (Corse, Var,
  Alpes-Maritimes, Savoie...) sont mécaniquement pénalisés.
"""
        )


# ---------------------------------------------------------------- 9. Aide à la décision
def decision(ctx: Ctx) -> None:
    st.title("Aide à la décision / Recommandations")
    st.caption("Preuves calculées sur les 96 départements métropolitains, toutes enquêtes, indépendamment des "
               "filtres de la barre latérale.")
    from .data import dept_year, filter_scope
    m = filter_scope(dept_year(), False, None)
    nat = aggregate(m, ["year"]).set_index("year")
    y0, y1 = nat.index.min(), nat.index.max()
    cur = m[m["year"] == y1]
    reg = aggregate(cur, ["region"]).set_index("region")
    pace = nat["omr_kg"].diff() / 2
    best, worst = cur.nsmallest(1, "omr_kg").iloc[0], cur.nlargest(1, "omr_kg").iloc[0]
    prio = cur[(cur["omr_kg"] > nat.loc[y1, "omr_kg"]) & (cur["sep_rate"] < nat.loc[y1, "sep_rate"])]
    food_ok = int((cur["food_kg"] >= 1).sum())
    improving = int((cur["omr_chg_2009"] < 0).sum())
    PACA = "Provence-Alpes-Côte d'Azur"
    PDL = "Pays de la Loire"

    st.header("🔎 Trois enseignements clés")
    c = st.columns(3)
    c[0].markdown(
        f"#### 1. De vrais progrès, mais qui ralentissent\n"
        f"Les ordures résiduelles sont passées de **{nat.loc[y0, 'omr_kg']:.0f} à {nat.loc[y1, 'omr_kg']:.0f} kg/hab** "
        f"({100 * (nat.loc[y1, 'omr_kg'] / nat.loc[y0, 'omr_kg'] - 1):+.0f} %) entre {y0} et {y1}, et "
        f"**{improving} départements sur 96** ont progressé. Mais la baisse annuelle est passée de "
        f"**{-pace.iloc[1]:.1f} kg/an** ({y0}-{y0 + 2}) à **{-pace.iloc[-1]:.1f} kg/an** ({y1 - 2}-{y1}), et le total "
        f"des OMA est reparti à la hausse en {y1} ({nat.loc[y1, 'oma_kg'] - nat.loc[y1 - 2, 'oma_kg']:+.1f} kg).\n\n"
        f"*Preuves : Vue exécutive, Tendances.*")
    c[1].markdown(
        f"#### 2. Une forte fracture territoriale\n"
        f"En {y1}, {worst['dept']} produisait **{worst['omr_kg']:.0f} kg/hab** d'ordures résiduelles contre "
        f"**{best['omr_kg']:.0f}** en {best['dept']} (× {worst['omr_kg'] / best['omr_kg']:.1f}). "
        f"Pays de la Loire ({reg.loc[PDL, 'omr_kg']:.0f} kg, {reg.loc[PDL, 'sep_rate']:.0f} % trié) contre "
        f"PACA ({reg.loc[PACA, 'omr_kg']:.0f} kg, {reg.loc[PACA, 'sep_rate']:.0f} %). **{len(prio)} départements** "
        f"({prio['population'].sum() / 1e6:.0f} M d'habitants) cumulent OMR élevées et tri faible.\n\n"
        f"*Preuves : Carte, Classement, Quadrant d'attention.*")
    c[2].markdown(
        f"#### 3. La collecte des biodéchets reste marginale\n"
        f"Seulement **{nat.loc[y1, 'food_kg']:.1f} kg/hab** de biodéchets alimentaires collectés séparément en {y1}, "
        f"et seuls **{food_ok} départements sur 96** dépassent 1 kg/hab. Or le tri à la source des biodéchets est "
        f"obligatoire depuis le 1er janvier 2024 : c'est le principal levier inexploité pour réduire les OMR.\n\n"
        f"*Preuves : Tendances (barres empilées), composition du Benchmark, couverture dans Qualité des données.*")

    st.header("✅ Deux recommandations")
    r = st.columns(2)
    top_prio = ", ".join(prio.nlargest(5, "population")["dept"].tolist())
    r[0].markdown(
        f"#### 1. Concentrer l'accompagnement sur le quadrant prioritaire\n"
        f"Cibler les subventions et l'appui technique sur les {len(prio)} départements aux OMR supérieures à la "
        f"moyenne et au tri inférieur à la moyenne, en commençant par les plus peuplés ({top_prio}), où chaque "
        f"kg/hab évité pèse le plus en tonnes. Associer chacun à un **département pair** du quadrant des leaders "
        f"(par exemple {best['dept']}, Vendée, Mayenne) et **analyser ce qui explique leurs résultats** (tarification "
        f"incitative, fréquence de collecte, taille des bacs) avant de le reproduire.")
    r[1].markdown(
        "#### 2. Faire du déploiement des biodéchets le KPI prioritaire suivi\n"
        "Fixer des objectifs départementaux en kg/hab de biodéchets et les suivre lors des prochaines enquêtes "
        "SINOE (2023, 2025). La page **Simulation** permet d'en mesurer l'effet : détourner 10 % des OMR vers la "
        f"collecte des biodéchets réduirait les OMR d'environ **{0.1 * nat.loc[y1, 'omr_kg']:.0f} kg/hab**, soit "
        "plus que la baisse obtenue sur les quatre dernières années. S'inspirer des départements déjà au-dessus de "
        "10 kg/hab (Haut-Rhin, Nièvre, Moselle, Morbihan).")

    st.header("⚠️ Une limite : ce qu'il ne faut PAS conclure")
    st.error(
        "**Ces chiffres ne sont pas un classement de la « vertu » des habitants.** Les ratios utilisent la population "
        "*résidente* : les départements touristiques (Corse, Var, Alpes-Maritimes) collectent les déchets de nombreux "
        "non-résidents et sont mécaniquement pénalisés. Les OMA **excluent aussi les déchèteries** : un département "
        "peut paraître performant en y reportant des déchets. Le lien entre tri et faibles OMR est une **corrélation, "
        "pas une causalité démontrée**, et les dernières données datent de **2021**, avant l'obligation de 2024 : la "
        "situation actuelle peut déjà être différente."
    )
    st.caption("Les éléments de contexte réglementaire (loi AGEC 2020, obligation biodéchets au 1er janvier 2024) "
               "sont extérieurs au jeu de données. Les poids du scorecard et les paramètres de simulation sont des "
               "hypothèses de l'auteure.")
