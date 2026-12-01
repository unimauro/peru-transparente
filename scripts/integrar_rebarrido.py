"""Integra un re-barrido PARCIAL de planilla (p. ej. entidades fallidas o incompletas) en funcionarios.csv.

Uso:
    python scripts/scrape_funcionarios.py --ids-file ids.csv --out data/funcionarios_v3.csv --resume
    python scripts/integrar_rebarrido.py data/funcionarios_v3.csv
    python scripts/deduplicar.py && python scripts/build_site_data.py ...

Regla por entidad (anti-regresión): las filas nuevas REEMPLAZAN a las anteriores solo si el
re-barrido trae más filas únicas que las publicadas, o si quedó completo (está en `done` de su
checkpoint) y trae al menos el 80 % de las filas publicadas. Si no, se conservan las anteriores. Las filas nuevas se deduplican con la misma clave
que merge_funcionarios.py. También actualiza data/funcionarios.checkpoint.json (done/failed).
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scrapers"))
from peru_transparente.connectors.pte_personal import CSV_FIELDS  # noqa: E402

MAIN = Path("data/funcionarios.csv")
CKPT = Path("data/funcionarios.checkpoint.json")


def key(r: dict) -> tuple:
    return (r["id_entidad"], r["apellidos_nombres"], r["cargo"], r["anio"], r["mes"], r["regimen"])


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("uso: integrar_rebarrido.py data/funcionarios_vN.csv")
    nuevo = Path(sys.argv[1])
    ck_nuevo = json.loads(nuevo.with_suffix(".checkpoint.json").read_text())
    done_nuevo = {str(x) for x in ck_nuevo.get("done", [])}
    failed_nuevo = {str(k): v for k, v in (ck_nuevo.get("failed") or {}).items()}

    filas_nuevas: dict[str, dict[tuple, dict]] = defaultdict(dict)
    with nuevo.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            filas_nuevas[r["id_entidad"]][key(r)] = r

    # Se compara contra el MES MÁS RECIENTE ya publicado de cada entidad: los barridos truncados
    # anteriores llegaron a mezclar dos meses (SUNAT sep+oct), lo que inflaba el total.
    por_mes: dict[str, dict[tuple, int]] = defaultdict(lambda: defaultdict(int))
    with MAIN.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            por_mes[r["id_entidad"]][(int(r["anio"] or 0), int(r["mes"] or 0))] += 1
    antes: dict[str, int] = {eid: m[max(m)] for eid, m in por_mes.items()}

    reemplazar: set[str] = set()
    for eid in done_nuevo | set(filas_nuevas):
        n_nuevo = len(filas_nuevas.get(eid, {}))
        # Un mes recién publicado puede venir a medias (MPFN nov-2026: 1,371 filas frente a 17,320
        # de oct): aun "completo", no reemplaza si trae menos del 80 % de lo publicado.
        n_antes = antes.get(eid, 0)  # filas del último mes publicado
        if n_nuevo > n_antes or (eid in done_nuevo and n_nuevo > 0 and n_nuevo >= 0.8 * n_antes):
            reemplazar.add(eid)
        estado = "completo" if eid in done_nuevo else "incompleto"
        accion = "REEMPLAZA" if eid in reemplazar else "conserva"
        print(f"  id={eid:>6} {estado:<10} antes={antes.get(eid, 0):>7,} nuevo={n_nuevo:>7,} → {accion}")

    tmp = MAIN.with_suffix(".csv.tmp")
    n_out = 0
    with MAIN.open(encoding="utf-8") as fin, tmp.open("w", newline="", encoding="utf-8") as fout:
        w = csv.DictWriter(fout, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in csv.DictReader(fin):
            if r["id_entidad"] not in reemplazar:
                w.writerow(r)
                n_out += 1
        for eid in sorted(reemplazar, key=int):
            for r in filas_nuevas[eid].values():
                w.writerow(r)
                n_out += 1
    tmp.replace(MAIN)

    ck = json.loads(CKPT.read_text())
    done = {str(x) for x in ck.get("done", [])}
    failed = {str(k): v for k, v in (ck.get("failed") or {}).items()}
    for eid in reemplazar:  # solo cambia el estado de lo que efectivamente se reemplazó
        if eid in done_nuevo:
            done.add(eid)
            failed.pop(eid, None)
        elif eid in failed_nuevo:
            failed[eid] = failed_nuevo[eid]
            done.discard(eid)
    CKPT.write_text(json.dumps({"done": sorted(int(x) for x in done),
                                "failed": {k: failed[k] for k in sorted(failed, key=int)},
                                "updated": datetime.now(timezone.utc).isoformat()}))
    total_antes = sum(sum(m.values()) for m in por_mes.values())
    print(f"✔ {len(reemplazar)} entidades reemplazadas · filas {total_antes:,} → {n_out:,} "
          f"({n_out - total_antes:+,}) · fallidas que quedan: {len(failed)}")


if __name__ == "__main__":
    main()
