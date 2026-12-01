"""Mapka České republiky s kraji a okresy pro přehled zdarma a průběh mimo Prahu (Petr 21. 11. 2026 Středočeský kraj,
26. 11. Pardubický, 28. 11. 2026 celá ČR).

Obrysy z RÚIAN (S-JTSK), zjednodušené a převedené do Web Mercatoru (EPSG:3857, jako běžné webové mapy) – v S-JTSK
(Křovák) je republika natočená asi o 8° (Petr 1. 12. 2026: „mapa je trochu nakloněná“). Pro tečku domu (souřadnice
S-JTSK) je v datech převod `pr` S-JTSK → 3857 (polynom 2. stupně, nejmenší čtverce) (chyba pod 1 px mapky). Výstup objednavka/kraj.js (window.KRAJ). Obnova jen při změně hranic: python3 test/kraj.py
"""
import json

import numpy as np
import pyproj
import urllib.parse
import urllib.request
from pathlib import Path

RUIAN = "https://ags.cuzk.gov.cz/arcgis/rest/services/RUIAN/Prohlizeci_sluzba_nad_daty_RUIAN/MapServer"
W = 260
ZJEDNODUSENI_M = 1500   # 1 px mapky je cca 1,9 km; víc bodů by jen zvětšilo soubor


def dotaz(vrstva, where):
    q = urllib.parse.urlencode({"where": where, "outFields": "kod,nazev", "returnGeometry": "true", "outSR": 5514,
                                "maxAllowableOffset": ZJEDNODUSENI_M, "geometryPrecision": 0, "f": "json"})
    with urllib.request.urlopen(f"{RUIAN}/{vrstva}/query?{q}", timeout=60) as r:
        return json.load(r)["features"]


def main():
    okresy = [f for f in dotaz(15, "1=1") if f["attributes"]["kod"] != 3100]   # bez okresu Hlavní město Praha (kreslí se zvlášť)
    kraje = dotaz(17, "1=1")
    praha = dotaz(12, "kod=554782")   # obec Praha
    assert len(okresy) == 76 and len(kraje) == 14, (len(okresy), len(kraje))
    tr = pyproj.Transformer.from_crs(5514, 3857, always_xy=True)
    m = lambda r: [tr.transform(x, y) for x, y in r]   # noqa: E731
    sjtsk = [b for f in kraje for r in f["geometry"]["rings"] for b in r]
    merc = m(sjtsk)
    # tečka domu: polynom 2. stupně v normovaných souřadnicích u = (x - xc) / 1e5, v = (y - yc) / 1e5
    xc, yc = np.mean([b[0] for b in sjtsk]), np.mean([b[1] for b in sjtsk])
    clen = lambda x, y: [1, (x - xc) / 1e5, (y - yc) / 1e5, ((x - xc) / 1e5) ** 2, (x - xc) * (y - yc) / 1e10, ((y - yc) / 1e5) ** 2]  # noqa: E731
    A = np.array([clen(x, y) for x, y in sjtsk])
    kx = np.linalg.lstsq(A, np.array([p[0] for p in merc]), rcond=None)[0]
    ky = np.linalg.lstsq(A, np.array([p[1] for p in merc]), rcond=None)[0]
    x0, x1 = min(b[0] for b in merc), max(b[0] for b in merc)
    y0, y1 = min(b[1] for b in merc), max(b[1] for b in merc)
    h = round(W * (y1 - y0) / (x1 - x0))
    chyba = max(abs(float(np.dot(clen(x, y), kx)) - X) + abs(float(np.dot(clen(x, y), ky)) - Y) for (x, y), (X, Y) in zip(sjtsk, merc))
    print(f"převod tečky: největší chyba {chyba / (x1 - x0) * W:.3f} px")

    def cesta(rings):
        return " ".join("M" + " L".join(f"{(x - x0) / (x1 - x0) * W:.1f},{(y1 - y) / (y1 - y0) * h:.1f}" for x, y in m(r)) + "Z"
                        for r in rings if len(r) > 3)
    data = {"x0": round(x0), "x1": round(x1), "y0": round(y0), "y1": round(y1), "w": W, "h": h,
            "pr": {"xc": round(float(xc), 1), "yc": round(float(yc), 1), "kx": [round(float(v), 3) for v in kx], "ky": [round(float(v), 3) for v in ky]},
            "okresy": [{"n": f["attributes"]["nazev"], "d": cesta(f["geometry"]["rings"])} for f in okresy],
            "kraje": " ".join(cesta(f["geometry"]["rings"]) for f in kraje),
            "praha": cesta(praha[0]["geometry"]["rings"])}
    cil = Path(__file__).resolve().parent.parent / "objednavka" / "kraj.js"
    cil.write_text("// Mapka České republiky s kraji a okresy (RÚIAN, generuje test/kraj.py)\nwindow.KRAJ = "
                   + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(cil, f"{cil.stat().st_size // 1024} kB", len(data["okresy"]), "okresů", len(kraje), "krajů", W, "×", h)


if __name__ == "__main__":
    main()
