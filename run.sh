#!/bin/bash
# Cron: 30 6 * * 1 /caminho/absoluto/run.sh >> /caminho/absoluto/logs/cron.log 2>&1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

LOG_DIR="$SCRIPT_DIR/logs"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/run_$(date '+%Y%m%d_%H%M%S').log"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"; }

log "Iniciando pipeline"

if [ ! -f ".env" ]; then
    log "ERRO: arquivo .env não encontrado — copie .env.example e configure"
    exit 1
fi

PYTHON="$SCRIPT_DIR/.venv/bin/python3"
if [ ! -f "$PYTHON" ]; then
    log "ERRO: venv não encontrado — execute: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
    exit 1
fi

"$PYTHON" -m src.pipeline >> "$LOG_FILE" 2>&1
EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
    log "Pipeline concluído com sucesso"
else
    log "ERRO: pipeline encerrou com código $EXIT_CODE"
fi

exit $EXIT_CODE
