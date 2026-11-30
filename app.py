"""Projet individuel BDML3 - Performance de collecte des déchets ménagers (SINOE / ADEME).

Lancement : streamlit run app.py
"""
import streamlit as st

from src import views
from src.data import INDICATORS, dept_year, filter_scope, years_available

st.set_page_config(page_title="Collecte des déchets ménagers · Tableau de bord SINOE", page_icon="♻️", layout="wide")

SECTIONS = {
    "1 · Pourquoi c'est important": views.hook,
    "2 · Vue exécutive": views.executive,
    "3 · Où ? Carte et classement": views.territorial,
    "4 · Quand ? Tendances": views.trends,
    "5 · Benchmark département": views.benchmark,
    "6 · Zones d'attention": views.attention,
    "7 · Simulation": views.whatif,
    "8 · Données et qualité": views.explorer,
    "9 · Aide à la décision": views.decision,
}

w_full = dept_year()

with st.sidebar:
    st.markdown("## ♻️ Déchets ménagers\n**performance de collecte**")
    section = st.radio("Naviguer dans l'histoire", list(SECTIONS), index=1, label_visibility="collapsed")
    st.markdown("---")
    st.markdown("### Filtres")
    include_overseas = st.checkbox("Inclure l'outre-mer", value=False,
                                   help="La couverture de l'outre-mer est irrégulière selon les enquêtes (voir Données et qualité).")
    scope = filter_scope(w_full, include_overseas, None)
    years = years_available(scope)
    year = st.select_slider("Année d'enquête", options=years, value=years[-1])
    regions = st.multiselect("Régions", sorted(scope["region"].unique()), placeholder="Toutes les régions")
    ind = st.selectbox("Indicateur (carte, classement, tendances)", list(INDICATORS),
                       format_func=lambda k: INDICATORS[k][0])
    st.markdown("---")
    st.caption("Source : ADEME, SINOE® *Performance de collecte OMA par type de déchet et par département*, "
               "data.gouv.fr (Licence Ouverte). Enquêtes 2009-2021.")

prev = [y for y in years if y < year]
ctx = views.Ctx(
    w_all=scope,
    w=filter_scope(w_full, include_overseas, regions),
    year=year,
    prev_year=prev[-1] if prev else None,
    years=years,
    ind=ind,
    include_overseas=include_overseas,
    regions=regions,
)
SECTIONS[section](ctx)
