#!/usr/bin/env bash
# barrido_paralelo.sh — re-barrido de planilla del PTE en N trabajadores, desacoplado de la terminal.
#
# Cada lote data/barrido/<lote>.csv (columna id_entidad) corre en su propio proceso con su CSV y
# checkpoint (data/barrido/<lote>.out.csv). Es resumible: relanzar continúa donde quedó.
# caffeinate evita que la Mac duerma; nohup, que muera al cerrar la sesión.
# Al terminar, integrar cada salida:
#   for f in data/barrido/*.out.csv; do .venv/bin/python scripts/integrar_rebarrido.py "$f"; done
#   .venv/bin/python scripts/deduplicar.py   # y luego los build_* (ver docs/FLUJO.md)
#
# Uso: ./scripts/barrido_paralelo.sh lote_con_1 lote_con_2 ...   (sin argumentos: todos los lotes)
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
LOGDIR="$HOME/Library/Logs/peru-transparente-barrido"; mkdir -p "$LOGDIR"
lotes=("$@"); [ ${#lotes[@]} -eq 0 ] && lotes=($(cd data/barrido && ls lote_*.csv | sed 's/\.csv$//'))
for l in "${lotes[@]}"; do
  nohup caffeinate -is .venv/bin/python -u scripts/scrape_funcionarios.py \
    --ids-file "data/barrido/$l.csv" --out "data/barrido/$l.out.csv" --resume --delay "${DELAY:-1.0}" \
    >> "$LOGDIR/$l.log" 2>&1 &
  echo "▶ $l → pid $! · log $LOGDIR/$l.log"
done
