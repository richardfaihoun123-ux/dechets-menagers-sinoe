"""Re-download the raw SINOE file (only needed to refresh data/sinoe_oma_dept.csv).

Usage: python scripts/download_data.py
"""
from pathlib import Path
from urllib.request import urlopen

URL = ("https://data.ademe.fr/data-fair/api/v1/datasets/"
       "performances-collecte-oma-par-type-dechet-par-dept/convert")
GEO = ("https://raw.githubusercontent.com/gregoiredavid/france-geojson/master/"
       "departements-version-simplifiee.geojson")
OUT = Path(__file__).resolve().parent.parent / "data"

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    (OUT / "sinoe_oma_dept.csv").write_bytes(urlopen(URL, timeout=120).read())
    (OUT / "departements.geojson").write_bytes(urlopen(GEO, timeout=120).read())
    print("Data downloaded to", OUT)
