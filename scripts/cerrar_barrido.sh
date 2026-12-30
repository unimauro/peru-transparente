#!/usr/bin/env bash
# cerrar_barrido.sh — integra un re-barrido de planilla, reconstruye el sitio y lo publica.
#
# Pasos: integrar cada data/barrido/*.out.csv (regla anti-retroceso de integrar_rebarrido.py) →
# deduplicar → builds que dependen de la planilla → validar_publicacion.py → commit + push.
# Si el validador falla NO se publica nada (mismo criterio que actualizar.sh).
#
# Uso: ./scripts/cerrar_barrido.sh            # integra y publica ya
#      LOTES="a.out.csv b.out.csv" ./scripts/cerrar_barrido.sh  # solo esos lotes
#      ./scripts/cerrar_barrido.sh --esperar  # espera a que barrido_paralelo.sh escriba "barrido terminado"
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
PY=.venv/bin/python
FIN="$HOME/Library/Logs/peru-transparente-barrido/fin.log"

if [ "${1:-}" = "--esperar" ]; then
  echo "$(date '+%F %T') esperando fin del barrido…"
  until [ -f "$FIN" ] && grep -q "barrido terminado" "$FIN"; do sleep 300; done
fi

echo "▶ respaldo de la planilla publicada"
mkdir -p data/barrido/respaldo
cp data/funcionarios.csv "data/barrido/respaldo/funcionarios.$(date +%F).csv"
cp data/funcionarios.checkpoint.json data/_planillas_compartidas.json data/barrido/respaldo/

echo "▶ integrando lotes"
# LOTES permite publicar un avance parcial (p. ej. LOTES="data/barrido/lote_con_*.out.csv data/barrido/parcial/*.out.csv")
for f in ${LOTES:-data/barrido/*.out.csv}; do
  [ -f "${f%.csv}.checkpoint.json" ] || { echo "  (sin checkpoint: $f, se omite)"; continue; }
  "$PY" scripts/integrar_rebarrido.py "$f" | tail -1
done
"$PY" scripts/deduplicar.py

echo "▶ reconstruyendo JSON"
"$PY" scripts/analizar_funcionarios.py --in data/funcionarios.csv | tail -1
for s in build_site_data build_personas build_redes build_salarios build_costo build_rotacion \
         build_trayectorias build_cobertura build_bot_context; do
  "$PY" "scripts/$s.py" 2>&1 | tail -1
done
"$PY" scripts/build_nuevos_funcionarios.py --corte 2026-07-21 | tail -1
"$PY" scripts/build_og_sections.py > /dev/null
"$PY" scripts/snapshot_historico.py | head -1
gzip -9 -c data/funcionarios.csv > data/funcionarios.csv.gz

if ! "$PY" scripts/validar_publicacion.py; then
  echo "✖ validar_publicacion.py FALLÓ: no se publica. Respaldo en data/barrido/respaldo/"
  exit 1
fi

N=$("$PY" -c "import json;print(f\"{json.load(open('frontend/public/data/national_kpis.json'))['total_funcionarios']:,}\")")
git fetch -q origin
git merge-base --is-ancestor origin/main HEAD || git rebase -q --autostash origin/main
git add data/funcionarios.checkpoint.json data/funcionarios.csv.gz data/funcionarios_clave.csv \
        data/_planillas_compartidas.json data/historico frontend/public
git commit -q -m "data: re-barrido completo de planilla del PTE ($(date +%F)) — $N servidores"
git push -q
echo "✔ publicado: $N servidores"
if [ "${SYNC_VPS:-1}" = "1" ]; then
  ./scripts/sync_historico_vps.sh --planilla 2>&1 | grep -E "▶|ERROR|✅" || echo "  (sync VPS falló; reintentar a mano)"
fi
