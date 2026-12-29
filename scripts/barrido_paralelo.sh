#!/usr/bin/env bash
# barrido_paralelo.sh — re-barrido de planilla del PTE por lotes, desacoplado de la terminal.
#
# UN SOLO trabajador por defecto: los lotes corren uno tras otro. Con 4 trabajadores en paralelo
# (28-dic-2026) el PTE pasó de 0.4 s a 27 s por página y empezó a devolver 504; al detenerlos volvió
# a 0.4 s. Barrer en paralelo es más lento y además degrada el portal para todos.
#
# Cada lote data/barrido/<lote>.csv (columna id_entidad) escribe su CSV y checkpoint
# (data/barrido/<lote>.out.csv). Es resumible: relanzar continúa donde quedó.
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
lotes=("$@"); [ ${#lotes[@]} -eq 0 ] && lotes=($(cd data/barrido && ls lote_*.csv | grep -v '\.out\.' | sed 's/\.csv$//'))
cmd=""
for l in "${lotes[@]}"; do
  cmd+=".venv/bin/python -u scripts/scrape_funcionarios.py --ids-file data/barrido/$l.csv"
  cmd+=" --out data/barrido/$l.out.csv --resume --delay ${DELAY:-0.8} >> '$LOGDIR/$l.log' 2>&1; "
done
cmd+="echo \"\$(date '+%F %T') barrido terminado\" >> '$LOGDIR/fin.log'"
nohup caffeinate -is bash -c "$cmd" > /dev/null 2>&1 &
echo "▶ ${#lotes[@]} lotes en secuencia · pid $! · logs en $LOGDIR"
