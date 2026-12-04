#!/usr/bin/env bash
# disk-emergency-purge.sh - Alívio e purga determinística de espaço em disco no ATIUS-SRV-1
set -euo pipefail

LOG_DIR="${HOME}/.logs"
LOG="${LOG_DIR}/disk-emergency-purge.log"
mkdir -p "${LOG_DIR}"

log() {
  local ts
  ts="$(date '+%Y-%m-%d %H:%M:%S')"
  echo "[${ts}] $*" | tee -a "${LOG}"
}

log "=== INICIANDO PURGA DE EMERGÊNCIA DE DISCO ==="
log "Status antes da limpeza:"
df -h / | tee -a "${LOG}"

# 1. Podman rootless safe prune (apenas imagens dangling e cache de build; nunca -a nem --volumes)
if command -v podman >/dev/null 2>&1; then
  log "Executando podman image/builder prune seguro (preservando containers parados e volumes)..."
  podman image prune -f >> "${LOG}" 2>&1 || true
  podman builder prune -f >> "${LOG}" 2>&1 || true
fi

# 2. Caches descartáveis de ferramentas de desenvolvimento
log "Limpando caches descartaveis em ~/.cache e ~/.hermes/cache..."
rm -rf "${HOME}/.hermes/cache"/* 2>/dev/null || true
rm -rf "${HOME}/.cache/pip" 2>/dev/null || true
rm -rf "${HOME}/.cache/yarn" 2>/dev/null || true
rm -rf "${HOME}/.npm/_cacache" 2>/dev/null || true

# 3. Temporários seguros em /tmp pertencentes ao usuário ubuntu
log "Limpando arquivos temporarios em /tmp com mais de 3 dias..."
find /tmp -user "$(id -u)" -type f -mtime +3 -delete 2>/dev/null || true

# 4. Rotação de logs em ~/.logs com mais de 15 dias
log "Expurgando logs em ~/.logs com mais de 15 dias..."
find "${LOG_DIR}" -type f -name "*.log*" -mtime +15 -delete 2>/dev/null || true

# 5. Backups transitórios antigos em diretórios conhecidos de scratch
if [[ -d "${HOME}/backups" ]]; then
  log "Verificando retenção de backups locais em ~/backups..."
  find "${HOME}/backups" -type f -name "*.tar.gz" -mtime +30 -delete 2>/dev/null || true
fi

log "Status após a limpeza:"
df -h / | tee -a "${LOG}"
log "=== PURGA DE EMERGÊNCIA CONCLUÍDA ==="
exit 0
