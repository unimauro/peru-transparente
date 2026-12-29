"""Trae la DURACIÓN de cada orden de servicio desde el record OCDS del OECE.

El feed /releases no trae `contracts.period` (null), así que el monto de una orden no dice si cubre
1 o 12 meses. El record compilado sí lo trae:
    GET https://contratacionesabiertas.oece.gob.pe/api/v1/record/<ocid>
    → records[0].compiledRelease.contracts[].period.{startDate,endDate,durationInDays}

Salida: data/ordenes_duracion.csv (ocid, inicio, fin, dias, fuente_url, captured_at). Resumable: salta los
ocid ya presentes. Cortés: un pedido a la vez, con pausa. Como el resto del OCDS, debe correr desde
una IP peruana (el OECE bloquea datacenters).

Uso: python scripts/enriquecer_ordenes_duracion.py [--max-minutes 60] [--delay 0.6]
"""
from __future__ import annotations

import argparse
import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

API = "https://contratacionesabiertas.oece.gob.pe/api/v1/record/{ocid}"
UA = "PeruTransparente/1.0 (+https://github.com/unimauro/peru-transparente)"
SRC = Path("data/ordenes_servicio.csv")
OUT = Path("data/ordenes_duracion.csv")
FIELDS = ["ocid", "inicio", "fin", "dias", "fuente_url", "captured_at"]


def periodo(rec: dict) -> tuple[str, str, str]:
    """Periodo del contrato; si hay varios contratos, el más amplio (inicio mínimo, fin máximo)."""
    ini, fin, dias = [], [], []
    for c in (rec.get("compiledRelease") or {}).get("contracts") or []:
        p = c.get("period") or {}
        if p.get("startDate"):
            ini.append(p["startDate"][:10])
        if p.get("endDate"):
            fin.append(p["endDate"][:10])
        if isinstance(p.get("durationInDays"), (int, float)):
            dias.append(int(p["durationInDays"]))
    i, f = (min(ini) if ini else ""), (max(fin) if fin else "")
    d = max(dias) if dias else ""
    if d == "" and i and f:
        d = (datetime.fromisoformat(f) - datetime.fromisoformat(i)).days + 1
    return i, f, str(d)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-minutes", type=float, default=0)
    ap.add_argument("--delay", type=float, default=0.6)
    a = ap.parse_args()
    deadline = time.monotonic() + a.max_minutes * 60 if a.max_minutes else None

    ocids = list(dict.fromkeys(r["ocid"] for r in csv.DictReader(SRC.open(encoding="utf-8")) if r.get("ocid")))
    hechos = {r["ocid"] for r in csv.DictReader(OUT.open(encoding="utf-8"))} if OUT.exists() else set()
    pend = [o for o in ocids if o not in hechos]
    print(f"{len(ocids)} órdenes · {len(hechos)} ya con duración · {len(pend)} pendientes", flush=True)

    nuevo = not OUT.exists()
    cl = httpx.Client(timeout=40, headers={"User-Agent": UA})
    ok = sin = err = 0
    with OUT.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        if nuevo:
            w.writeheader()
        for k, ocid in enumerate(pend, 1):
            if deadline and time.monotonic() > deadline:
                print("[stop] tope de tiempo; se reanuda en la próxima corrida", flush=True)
                break
            url = API.format(ocid=ocid)
            try:
                r = cl.get(url)
                r.raise_for_status()
                recs = r.json().get("records") or []
            except Exception as e:  # noqa: BLE001 — no se registra: se reintenta en la próxima corrida
                err += 1
                if err % 20 == 1:
                    print(f"  aviso {ocid}: {type(e).__name__} {str(e)[:80]}", flush=True)
                time.sleep(max(a.delay, 3))
                continue
            i, f, d = periodo(recs[0]) if recs else ("", "", "")
            w.writerow({"ocid": ocid, "inicio": i, "fin": f, "dias": d, "fuente_url": url,
                        "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
            ok += bool(d)
            sin += not d
            if k % 200 == 0:
                fh.flush()
                print(f"  {k}/{len(pend)} · {ok} con duración · {sin} sin · {err} errores", flush=True)
            time.sleep(a.delay)
    cl.close()
    print(f"✔ {ok} con duración · {sin} sin periodo en el record · {err} errores (se reintentan)")


if __name__ == "__main__":
    main()
