#!/usr/bin/env bash
# orphan-mcp-reaper.sh - Extermina MCP servers orfaos (Codex, Antigravity, Hermes)
set -euo pipefail

DRY_RUN=0
MAX_AGE_MIN=10
LOG_DIR="${HOME}/.logs"
LOG="${LOG_DIR}/orphan-mcp-reaper.log"

mkdir -p "${LOG_DIR}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --max-age) MAX_AGE_MIN="$2"; shift 2 ;;
    *) echo "uso: $0 [--dry-run] [--max-age MIN]" >&2; exit 1 ;;
  esac
done

log() {
  local ts
  ts="$(date '+%Y-%m-%d %H:%M:%S')"
  echo "[${ts}] $*" | tee -a "${LOG}"
}

# Coleta PIDs de agentes/IDEs pais válidos (exclui este próprio processo reaper)
PARENT_REGEX='((^|[[:space:]/])agy([[:space:]]|$)|codex|antigravity|language_server|agy-hub|hermes|cursor|vscode)'
VALID_PARENT_PIDS=()
while IFS= read -r vpid; do
  [[ -z "${vpid}" ]] && continue
  [[ "${vpid}" == "$$" ]] && continue
  vcmd=$(ps -p "${vpid}" -o args= 2>/dev/null || true)
  [[ "${vcmd}" == *"orphan-mcp-reaper"* ]] && continue
  VALID_PARENT_PIDS+=("${vpid}")
done < <({ pgrep -f '(codex|antigravity|language_server|agy-hub|hermes|cursor|vscode)' 2>/dev/null || true; pgrep -x 'agy' 2>/dev/null || true; } | sort -u)

MCP_PATTERNS=(
  'npx.*-y.*@modelcontextprotocol'
  'npx.*-y.*chrome-devtools-mcp'
  'npm exec.*@modelcontextprotocol'
  'npm exec.*chrome-devtools-mcp'
  'node.*chrome-devtools-mcp'
  'node.*@modelcontextprotocol'
  'node.*atius-mcp-bridge'
  'node.*jev-mcp'
  'node.*obsidian_http'
  'node.*gbrain_http'
  'node.*oci_admin_http'
  'node.*mcp-server'
)

declare -a MCP_PIDS=()
for pattern in "${MCP_PATTERNS[@]}"; do
  while IFS= read -r pid; do
    [[ -n "${pid}" ]] && MCP_PIDS+=("${pid}")
  done < <(pgrep -f "${pattern}" 2>/dev/null || true)
done

if [[ ${#MCP_PIDS[@]} -eq 0 ]]; then
  log "OK: nenhum processo MCP server encontrado"
  exit 0
fi

mapfile -t MCP_PIDS < <(printf '%s\n' "${MCP_PIDS[@]}" | sort -u)

ORPHAN_PIDS=()
for pid in "${MCP_PIDS[@]}"; do
  # Ignora processos zumbis
  state=$(ps -p "${pid}" -o stat --no-headers 2>/dev/null || echo "")
  if [[ "${state}" =~ ^Z ]]; then
    continue
  fi

  # Nunca tocar em processos rodando dentro de containers (Podman/Docker/K3s)
  if [[ -r "/proc/${pid}/cgroup" ]] && grep -qE '(libpod|docker|containerd|kubepods|/container$)' "/proc/${pid}/cgroup" 2>/dev/null; then
    continue
  fi

  current="${pid}"
  found_valid_parent=0
  max_depth=25

  while [[ ${max_depth} -gt 0 ]]; do
    ppid=$(ps -p "${current}" -o ppid= 2>/dev/null | tr -d '[:space:]' || echo "")

    # Se atingiu init (PID 1) ou raiz sem achar pai valido, e orfao
    if [[ -z "${ppid}" ]] || [[ "${ppid}" == "0" ]] || [[ "${ppid}" == "1" ]]; then
      break
    fi

    # Sobe para o ancestral antes de avaliar (evita falso-negativo na cmdline do próprio MCP)
    current="${ppid}"
    comm=$(ps -p "${current}" -o comm= 2>/dev/null | tr -d '\r' || echo "")
    cmdline=$(ps -p "${current}" -o args= 2>/dev/null | tr -d '\r' || echo "")

    if [[ "${comm}" == "agy" ]] || echo "${comm} ${cmdline}" | grep -qiE "${PARENT_REGEX}"; then
      found_valid_parent=1
      break
    fi

    for vp in "${VALID_PARENT_PIDS[@]}"; do
      if [[ -n "${vp}" ]] && [[ "${current}" -eq "${vp}" ]]; then
        found_valid_parent=1
        break 2
      fi
    done

    max_depth=$((max_depth - 1))
  done

  if [[ ${found_valid_parent} -eq 0 ]]; then
    ORPHAN_PIDS+=("${pid}")
  fi
done

if [[ ${#ORPHAN_PIDS[@]} -eq 0 ]]; then
  log "OK: ${#MCP_PIDS[@]} MCP servers ativos, todos vinculados a agentes validos"
  exit 0
fi

FINAL_PIDS=()
for pid in "${ORPHAN_PIDS[@]}"; do
  etimes=$(ps -p "${pid}" -o etimes= 2>/dev/null | tr -d '[:space:]' || echo "")
  if [[ ! "${etimes}" =~ ^[0-9]+$ ]]; then
    continue
  fi
  age_min=$(( etimes / 60 ))
  if [[ ${age_min} -ge ${MAX_AGE_MIN} ]]; then
    FINAL_PIDS+=("${pid}")
  fi
done

if [[ ${#FINAL_PIDS[@]} -eq 0 ]]; then
  log "OK: ${#ORPHAN_PIDS[@]} MCP servers orfaos detectados, mas nenhum excedeu max-age=${MAX_AGE_MIN}min"
  exit 0
fi

log "ALERTA: ${#FINAL_PIDS[@]} MCP servers orfaos elegiveis para exterminio (max-age=${MAX_AGE_MIN}min)"
for pid in "${FINAL_PIDS[@]}"; do
  cmd=$(ps -p "${pid}" -o args= --no-headers 2>/dev/null | head -c 120 || echo "?")
  log "  PID ${pid}: ${cmd}"
done

if [[ ${DRY_RUN} -eq 1 ]]; then
  log "DRY-RUN: pulando exterminio"
  exit 0
fi

for pid in "${FINAL_PIDS[@]}"; do
  kill -TERM "${pid}" 2>/dev/null || true
done

sleep 5

SURVIVORS=()
for pid in "${FINAL_PIDS[@]}"; do
  if kill -0 "${pid}" 2>/dev/null; then
    SURVIVORS+=("${pid}")
    kill -KILL "${pid}" 2>/dev/null || true
  fi
done

if [[ ${#SURVIVORS[@]} -gt 0 ]]; then
  log "FORCADO: ${#SURVIVORS[@]} sobreviventes receberam SIGKILL"
fi

log "OK: ${#FINAL_PIDS[@]} MCP servers orfaos exterminados com sucesso"
exit 0
