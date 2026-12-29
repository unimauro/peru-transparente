#!/usr/bin/env python3
"""Genera frontend/public/data/jerarquia_estado.json: Sector → Pliego del AIRHSP (MEF), solo ACTIVOS.

Antes el JSON se armó a mano sumando todos los registros, y la ONP aparecía con 776,343 "personas"
dentro de Economía y Finanzas: eran sus pensionistas. Ahora `n` y `masa` cuentan solo personal
activo ocupado (activos, CAS, convenios; mismo criterio que procesar_airhsp.py y /costo), y los
pensionistas van aparte en `n_pensiones` / `masa_pensiones` para que no se pierda el dato.

Entrada: PERSONALSP_<año>.csv del dataset abierto del MEF (AIRHSP_CSV o el default de procesar_airhsp).
Uso: python scripts/build_jerarquia.py [--mes 12]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from procesar_airhsp import DATASET_URL, MESES, SRC, grupo_de, latest_month, num  # noqa: E402

OUT = Path("frontend/public/data/jerarquia_estado.json")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mes", default="")
    a = ap.parse_args()
    mes = a.mes.zfill(2) if a.mes else latest_month(SRC)
    csv.field_size_limit(sys.maxsize)
    z = lambda: {"n": 0.0, "masa": 0.0, "n_pen": 0.0, "masa_pen": 0.0}
    sec: dict[str, dict] = defaultdict(z)
    pli: dict[tuple, dict] = defaultdict(z)
    anio = ""
    with open(SRC, encoding="utf-8-sig", errors="ignore") as fh:
        for row in csv.DictReader(fh):
            if (row.get("MES") or "").strip().zfill(2) != mes:
                continue
            n = num(row.get("CANTIDAD"))
            if n <= 0 or (row.get("ESTADO_REGISTRO") or "").strip().upper() == "VACANTE":
                continue
            g = grupo_de((row.get("DESC_TIPO_REGISTRO") or "").strip())
            if g not in ("activos", "pensiones"):
                continue
            anio = anio or (row.get("EJERCICIO") or "").strip()
            masa = (num(row.get("ING_IMPONIBLE_PERM_MENSUAL")) + num(row.get("ING_NO_IMPONIBLE_PERM_MENSUAL"))
                    + num(row.get("INCENTIVO_UNICO_MENSUAL")))
            s, p = (row.get("SECTOR") or "?").strip(), (row.get("PLIEGO") or "?").strip()
            kn, km = ("n", "masa") if g == "activos" else ("n_pen", "masa_pen")
            for acc in (sec[s], pli[(s, p)]):
                acc[kn] += n
                acc[km] += masa

    def fila(d: dict) -> dict:
        return {"n": round(d["n"]), "masa": round(d["masa"]),
                "n_pensiones": round(d["n_pen"]), "masa_pensiones": round(d["masa_pen"])}

    items = []
    for s, d in sec.items():
        if d["n"] <= 0:
            continue
        pls = [{"pliego": p, **fila(v)} for (ss, p), v in pli.items() if ss == s and v["n"] > 0]
        pls.sort(key=lambda x: -x["n"])
        items.append({"sector": s, **fila(d), "pliegos": pls})
    items.sort(key=lambda x: -x["n"])
    periodo = f"{MESES[int(mes) - 1]} {anio}" if mes.isdigit() and 1 <= int(mes) <= 12 else mes
    OUT.write_text(json.dumps({
        "periodo": periodo,
        "_meta": {"fuente": "MEF · AIRHSP, datos abiertos", "fuente_url": DATASET_URL,
                  "criterio": ("n y masa = personal ACTIVO ocupado (activos, CAS, convenios), sin vacantes ni "
                               "modalidad formativa. Pensionistas y sobrevivientes aparte en n_pensiones."),
                  "generado": datetime.now(timezone.utc).isoformat(timespec="seconds")},
        "items": items,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tot = sum(i["n"] for i in items)
    print(f"✔ jerarquia_estado.json · {periodo} · {len(items)} sectores · {tot:,} activos · "
          f"{sum(i['n_pensiones'] for i in items):,} pensionistas aparte")
    for i in items[:5]:
        print(f"   {i['sector'][:40]:<40} {i['n']:>9,} activos · {i['n_pensiones']:>9,} pens.")


if __name__ == "__main__":
    main()
