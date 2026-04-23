"""
Hossz-szelvény DXF generátor
============================
Beolvassa az input.txt koordinátafájlt, és DXF formátumban kirajzolja a hossz-szelvényt.
A rajz metrikus, minden koordináta méterben értendő, méretarány 1:1.
A méretarány beállítását az AutoCAD elrendezésben (layout) kell elvégezni.

input.txt formátuma (vesszővel tagolt):
  pontszám, X, Y, magasság, kód

Használat:
  python hossz_szelveny.py
"""

import os
import math

try:
    import ezdxf
except ImportError:
    print("Az 'ezdxf' csomag hiányzik. Telepítés: pip install ezdxf")
    raise


# ══════════════════════════════════════════════════════════════════════════════
# 1.  INICIALIZÁLÁS
# ══════════════════════════════════════════════════════════════════════════════

def beolvas_szam(szoveg, alapertek):
    while True:
        valasz = input(f"  {szoveg} [alapértelmezett: {alapertek}]: ").strip()
        if valasz == "":
            return alapertek
        try:
            ertek = float(valasz)
            if ertek <= 0:
                print("    ► Pozitív számot adj meg!")
                continue
            return ertek
        except ValueError:
            print("    ► Érvényes számot adj meg!")


print()
print("╔══════════════════════════════════════════════════╗")
print("║      HOSSZ-SZELVÉNY DXF GENERÁTOR                ║")
print("╚══════════════════════════════════════════════════╝")
print()
print("Kérlek add meg az alapbeállításokat (Enter = alapérték):")
print()

racs_suruseg = beolvas_szam("Rácsvonal sűrűség (méter/rács)", 1.0)
betumeret    = beolvas_szam("Betűméret (méter)", 0.2)

print()
print(f"  Rácsvonal sűrűség : {racs_suruseg} m")
print(f"  Betűméret         : {betumeret} m")
print()


# ══════════════════════════════════════════════════════════════════════════════
# 2.  INPUT.TXT BEOLVASÁSA
# ══════════════════════════════════════════════════════════════════════════════

script_mappa = os.path.dirname(os.path.abspath(__file__))
input_fajl   = os.path.join(script_mappa, "input.txt")

if not os.path.exists(input_fajl):
    raise FileNotFoundError(f"Nem található: {input_fajl}")

pontok = []

with open(input_fajl, encoding="utf-8") as f:
    for sor_szam, sor in enumerate(f, 1):
        sor = sor.strip()
        if not sor or sor.startswith("#"):
            continue
        mezok = [m.strip() for m in sor.split(",")]
        if len(mezok) < 4:
            print(f"  [Figyelmeztetés] {sor_szam}. sor kihagyva (kevés mező): {sor}")
            continue
        try:
            pontok.append({
                "ps"  : mezok[0],
                "x"   : float(mezok[1]),
                "y"   : float(mezok[2]),
                "mag" : float(mezok[3]),
                "kod" : mezok[4] if len(mezok) > 4 else "",
            })
        except ValueError:
            print(f"  [Figyelmeztetés] {sor_szam}. sor kihagyva (hibás szám): {sor}")

if len(pontok) < 2:
    raise ValueError("Legalább 2 érvényes pont szükséges a hossz-szelvényhez!")

print(f"  Beolvasva {len(pontok)} pont az input.txt-ből.")


# ══════════════════════════════════════════════════════════════════════════════
# 3.  LÁNCTÁVOLSÁG KISZÁMÍTÁSA  (valós 2D vízszintes távolság X-Y síkban)
# ══════════════════════════════════════════════════════════════════════════════

def lanckoltseg(p1, p2):
    return math.sqrt((p2["x"] - p1["x"])**2 + (p2["y"] - p1["y"])**2)

lancok = [0.0]
for i in range(1, len(pontok)):
    lancok.append(lancok[-1] + lanckoltseg(pontok[i-1], pontok[i]))

total_lancmeret = lancok[-1]


# ══════════════════════════════════════════════════════════════════════════════
# 4.  RAJZBELI KOORDINÁTÁK  (1:1, méterben)
#
#   X tengely = kumulált lánctávolság (m)
#   Y tengely = magasság (m)
# ══════════════════════════════════════════════════════════════════════════════

rajz_pontok = [(lancok[i], pontok[i]["mag"]) for i in range(len(pontok))]

magassagok = [p["mag"] for p in pontok]
min_mag    = min(magassagok)
max_mag    = max(magassagok)

# Rácsvonal tartomány: 3× rácssűrűséggel nyúlik túl a szelvény min/max értékén
extra      = 3 * racs_suruseg
racs_also  = math.floor((min_mag - extra) / racs_suruseg) * racs_suruseg
racs_felso = math.ceil ((max_mag + extra) / racs_suruseg) * racs_suruseg

racs_magassagok = []
m = racs_also
while m <= racs_felso + 1e-9:
    racs_magassagok.append(round(m, 6))
    m += racs_suruseg

# Rácsvonalak X kiterjedése (bal oldal: felirat helye)
racs_x_bal  = -betumeret * 8
racs_x_jobb = total_lancmeret

# Magasság feliratok Y pozíciója: legalsó segédvonal - 1 betűmagasság
# halign=2 (right), valign=2 (middle) → a szöveg közepe erre a Y-ra kerül
mag_felirat_y = racs_also - betumeret


# ══════════════════════════════════════════════════════════════════════════════
# 5.  DXF FÁJL ÖSSZEÁLLÍTÁSA
# ══════════════════════════════════════════════════════════════════════════════

doc = ezdxf.new(dxfversion="R2010")
doc.header["$INSUNITS"] = 6   # méter

msp = doc.modelspace()

# ── Rétegek ───────────────────────────────────────────────────────────────────
for nev in ["hossz-szelvény", "hossz-szelvény felirat",
            "hossz-szelvény pontszám", "hossz-szelvény segédvonal"]:
    if nev not in doc.layers:
        doc.layers.add(nev)

# ── 5a.  HOSSZ-SZELVÉNY POLILINIA ─────────────────────────────────────────────
msp.add_lwpolyline(
    rajz_pontok,
    dxfattribs={"layer": "hossz-szelvény"},
)

# ── 5b.  MAGASSÁG FELIRATOK ───────────────────────────────────────────────────
# 90°-os, jobb oldalt középen igazítva (halign=2, valign=2).
# Y pozíció: legalsó segédvonal - 1 betűmagasság (minden pontnál azonos sor).
for i, (rx, _) in enumerate(rajz_pontok):
    t = msp.add_text(
        f"{pontok[i]['mag']:.3f}",
        dxfattribs={
            "layer"   : "hossz-szelvény felirat",
            "height"  : betumeret,
            "rotation": 90,
            "halign"  : 2,   # jobbra igazított
            "valign"  : 2,   # függőlegesen középre
            "insert"  : (rx, mag_felirat_y),
        },
    )
    t.dxf.align_point = (rx, mag_felirat_y)

# ── 5c.  PONTSZÁM FELIRATOK (pont alatt, 90°-ban döntve) ──────────────────────
for i, (rx, ry) in enumerate(rajz_pontok):
    msp.add_text(
        str(pontok[i]["ps"]),
        dxfattribs={
            "layer"   : "hossz-szelvény pontszám",
            "height"  : betumeret,
            "rotation": 90,
            "insert"  : (rx, ry - betumeret * 3.5),
        },
    )

# ── 5d.  RÁCSVONALAK ÉS BAL OLDALI MAGASSÁG FELIRATOK ────────────────────────
# Felirat: 0°, jobbra igazított (halign=2), függőlegesen középre (valign=2).
# Beszúrási pont: rácsvonal bal végétől egy betűmagasságnyival balra.
for racs_m in racs_magassagok:
    ry = racs_m

    msp.add_line(
        (racs_x_bal, ry),
        (racs_x_jobb, ry),
        dxfattribs={"layer": "hossz-szelvény segédvonal"},
    )

    felirat_x = racs_x_bal - betumeret
    t = msp.add_text(
        f"{racs_m:.2f}",
        dxfattribs={
            "layer"   : "hossz-szelvény segédvonal",
            "height"  : betumeret,
            "rotation": 0,
            "halign"  : 2,
            "valign"  : 2,
            "insert"  : (felirat_x, ry),
        },
    )
    t.dxf.align_point = (felirat_x, ry)


# ══════════════════════════════════════════════════════════════════════════════
# 6.  MENTÉS
# ══════════════════════════════════════════════════════════════════════════════

output_fajl = os.path.join(script_mappa, "hossz_szelveny.dxf")
doc.saveas(output_fajl)

print()
print(f"  ✔ DXF fájl elmentve: {output_fajl}")
print()
print("  Tartalom:")
print(f"    • hossz-szelvény            – polilinia ({len(pontok)} pont)")
print(f"    • hossz-szelvény felirat    – magasság feliratok (Y = {mag_felirat_y:.3f} m)")
print(f"    • hossz-szelvény pontszám   – pontszám feliratok")
print(f"    • hossz-szelvény segédvonal – {len(racs_magassagok)} rácsvonal + bal oldali feliratok")
print()
