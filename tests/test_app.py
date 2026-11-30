"""Tests de fumée : chaque section s'affiche sans erreur avec plusieurs combinaisons de filtres.
Lancement : python tests/test_app.py"""
from streamlit.testing.v1 import AppTest

SECTIONS = ["1 · Pourquoi c'est important", "2 · Vue exécutive", "3 · Où ? Carte et classement",
            "4 · Quand ? Tendances", "5 · Benchmark département", "6 · Zones d'attention",
            "7 · Simulation", "8 · Données et qualité", "9 · Aide à la décision"]


def run(section, overseas=False, year=None, regions=None, ind=None):
    at = AppTest.from_file("../app.py", default_timeout=60).run()
    at.sidebar.radio[0].set_value(section)
    at.sidebar.checkbox[0].set_value(overseas)
    if year:
        at.sidebar.select_slider[0].set_value(year)
    if regions:
        at.sidebar.multiselect[0].set_value(regions)
    if ind:
        at.sidebar.selectbox[0].set_value(ind)
    at.run()
    assert not at.exception, f"{section} {overseas} {year} {regions} {ind}: {at.exception}"


def test_all():
    for s in SECTIONS:
        run(s)
        run(s, overseas=True, year=2015, regions=["Bretagne", "Corse"], ind="sep_rate")
        run(s, year=2009, ind="omr_chg_prev")
        run(s, overseas=True, ind="omr_chg_2009")


if __name__ == "__main__":
    test_all()
    print("toutes les sections OK")
