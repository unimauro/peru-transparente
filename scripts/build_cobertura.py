"""Genera frontend/public/data/cobertura.json: qué entidades transparentan su personal y cómo.

Tres lecturas, todas hechos medibles del Portal de Transparencia Estándar (PTE), sin imputar intención:
  1. Estado de publicación por entidad: con personal publicado, sin personal publicado, planilla
     compartida con otra entidad (el PTE devuelve la del "padre") o no barrida aún.
  2. Regímenes publicados: entidades que solo publican CAS (ni 276 ni 728). Puede ser legítimo
     (entidades nuevas solo con CAS), así que se presenta como dato, no como falta.
  3. Desfase: último mes publicado frente al mes de referencia del barrido (el más frecuente).

Entradas: data/funcionarios.csv, frontend/public/data/entidades.json, data/funcionarios.checkpoint.json,
          frontend/public/data/costo_estado.json (AIRHSP, solo como contexto de escala).
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

csv.field_size_limit(sys.maxsize)
PUB = Path("frontend/public/data")
OUT = PUB / "cobertura.json"
PTE_URL = "https://www.transparencia.gob.pe/personal/pte_transparencia_personal.aspx?id_entidad={id}&id_tema=32&ver="
REG_CAS = "CAS"
REG_CARRERA = ("Régimen 276", "Régimen 728/OTROS")


def main() -> None:
    entidades = json.loads((PUB / "entidades.json").read_text())["items"]
    regs: dict[str, Counter] = defaultdict(Counter)
    periodos: dict[str, Counter] = defaultdict(Counter)
    captura: dict[str, str] = {}
    with open("data/funcionarios.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            eid = r["id_entidad"]
            regs[eid][r["regimen"]] += 1
            periodos[eid][(int(r["anio"] or 0), int(r["mes"] or 0))] += 1
            c = r.get("captured_at") or ""
            if c > captura.get(eid, ""):
                captura[eid] = c

    ultimo = {eid: max(p) for eid, p in periodos.items()}
    ref = Counter(ultimo.values()).most_common(1)[0][0] if ultimo else (0, 0)

    def atraso(p: tuple[int, int]) -> int:
        return max(0, (ref[0] - p[0]) * 12 + (ref[1] - p[1]))

    ck = json.loads(Path("data/funcionarios.checkpoint.json").read_text())
    fallidas = {str(k) for k in (ck.get("failed") or {})}

    filas, por_tipo = [], defaultdict(Counter)
    for e in entidades:
        eid, estado, tipo = str(e["id"]), e.get("estado") or "pendiente", e.get("tipo") or "Otro"
        por_tipo[tipo]["total"] += 1
        por_tipo[tipo][estado] += 1
        fila = {"id": eid, "nombre": e["nombre"], "tipo": tipo, "estado": estado, "url": PTE_URL.format(id=eid)}
        if estado == "compartida":
            fila["comparte_con"] = e.get("comparte_con")
        if estado == "con_datos" and eid in ultimo:
            rc = regs[eid]
            solo_cas = rc.get(REG_CAS, 0) > 0 and not any(rc.get(x, 0) for x in REG_CARRERA)
            p = ultimo[eid]
            fila.update({
                "servidores": periodos[eid][p],
                "regimenes": {k: v for k, v in sorted(rc.items(), key=lambda kv: -kv[1])},
                "solo_cas": solo_cas,
                "periodo": f"{p[0]}-{p[1]:02d}",
                "meses_atraso": atraso(p),
                "capturado": captura.get(eid, "")[:10],
                "barrido_incompleto": eid in fallidas,
            })
            if solo_cas:
                por_tipo[tipo]["solo_cas"] += 1
            if fila["meses_atraso"] >= 3:
                por_tipo[tipo]["atrasada"] += 1
        filas.append(fila)

    con = [f for f in filas if f["estado"] == "con_datos" and "periodo" in f]
    est = Counter(f["estado"] for f in filas)
    costo = json.loads((PUB / "costo_estado.json").read_text()) if (PUB / "costo_estado.json").exists() else {}
    air = ((costo.get("planilla_mensual") or {}).get("airhsp") or {})
    air_act = (air.get("activos") or {}).get("registros")

    out = {
        "meta": {
            "generado": datetime.now(timezone.utc).isoformat(),
            "fuente": "Portal de Transparencia Estándar (transparencia.gob.pe), rubro Personal",
            "periodo_referencia": f"{ref[0]}-{ref[1]:02d}",
            "nota": ("Describe qué publica cada entidad en el PTE. 'Sin personal publicado' significa que el "
                     "rubro Personal no devolvió registros en los últimos 14 meses; 'solo CAS' puede ser legítimo "
                     "en entidades sin personal de carrera. No se imputa incumplimiento."),
        },
        "resumen": {
            "entidades": len(filas),
            "con_datos": est.get("con_datos", 0),
            "sin_datos": est.get("sin_datos", 0),
            "compartida": est.get("compartida", 0),
            "pendiente": est.get("pendiente", 0),
            "solo_cas": sum(1 for f in con if f["solo_cas"]),
            "atrasadas_3m": sum(1 for f in con if f["meses_atraso"] >= 3),
            "al_dia": sum(1 for f in con if f["meses_atraso"] == 0),
            "servidores_pte": sum(f["servidores"] for f in con),
            "airhsp_activos_gn_gr": air_act,
            "airhsp_periodo": air.get("periodo"),
        },
        "por_tipo": sorted(
            [{"tipo": t, **{k: c.get(k, 0) for k in ("total", "con_datos", "sin_datos", "compartida", "pendiente", "solo_cas", "atrasada")}}
             for t, c in por_tipo.items()],
            key=lambda x: -x["total"]),
        "entidades": filas,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    r = out["resumen"]
    print(f"✔ cobertura.json · {r['con_datos']} con datos · {r['sin_datos']} sin · {r['solo_cas']} solo CAS · "
          f"{r['atrasadas_3m']} con ≥3 meses de atraso · ref {out['meta']['periodo_referencia']} · "
          f"{OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
