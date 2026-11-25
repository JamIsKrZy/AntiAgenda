#!/usr/bin/env bash
# ==============================================================================
# AntiAgenda Local Stage 1 Skeleton Sync Runner
# Run locally or via crontab on the developer workstation.
# ==============================================================================

set -euo pipefail

# Resolve project root directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "${PROJECT_ROOT}"

# Ensure logs directory exists
LOGS_DIR="${PROJECT_ROOT}/logs"
mkdir -p "${LOGS_DIR}"

TIMESTAMP="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
LOG_FILE="${LOGS_DIR}/sync_cron.log"

echo "=================================================================" >> "${LOG_FILE}"
echo "[${TIMESTAMP}] Starting AntiAgenda Stage 1 Skeleton Sync..." >> "${LOG_FILE}"

# Execute sync task via uv
uv run python -m src.backend.tasks.sync_skeletons "$@" >> "${LOG_FILE}" 2>&1

EXIT_CODE=$?
FINISH_TIME="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"

if [ ${EXIT_CODE} -eq 0 ]; then
    echo "[${FINISH_TIME}] Stage 1 Sync Completed Successfully." >> "${LOG_FILE}"
else
    echo "[${FINISH_TIME}] Stage 1 Sync Failed with Exit Code ${EXIT_CODE}." >> "${LOG_FILE}"
fi

echo "=================================================================" >> "${LOG_FILE}"
exit ${EXIT_CODE}
