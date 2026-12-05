#!/usr/bin/env bash
# scripts/ci/run-gatling-performance.sh
# Executa testes reais de performance Gatling (Java 21 + Maven) respeitando CPU Guardrail (<= 20%).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
GATLING_DIR="$REPO_ROOT/tests/performance-gatling"
RESULTS_DIR="$REPO_ROOT/target/gatling/results"

PROFILE="${GATLING_PROFILE:-${1:-smoke}}"
SIMULATION="${GATLING_SIMULATION:-${2:-}}"

echo "==> Iniciando Gatling Performance (Java 21) | profile=$PROFILE | simulation=${SIMULATION:-ALL}"

if [[ ! -f "$GATLING_DIR/pom.xml" ]]; then
  echo "ERROR: pom.xml nao encontrado em $GATLING_DIR" >&2
  exit 1
fi

# Carregar variaveis opcionais do HashiCorp Vault se disponivel
if [[ -f "$SCRIPT_DIR/vault-load-secrets.sh" ]] && command -v vault >/dev/null 2>&1; then
  # shellcheck disable=SC1091
  source "$SCRIPT_DIR/vault-load-secrets.sh" pipeline || true
fi

MVN_ARGS=(-B -f "$GATLING_DIR/pom.xml" "-Dprofile=$PROFILE")
if [[ -n "$SIMULATION" ]]; then
  MVN_ARGS+=("-Dgatling.simulationClass=$SIMULATION")
fi
MVN_ARGS+=(gatling:test)

has_java21() {
  command -v java >/dev/null 2>&1 && java -version 2>&1 | grep -qE '"21\.|version "21'
}

if command -v mvn >/dev/null 2>&1 && has_java21; then
  echo "==> Executando Maven + Java 21 nativo..."
  if [[ -z "${CI:-}" ]] && command -v systemd-run >/dev/null 2>&1 && systemctl --user status >/dev/null 2>&1; then
    systemd-run --user --scope -p CPUQuota=20% nice -n 19 ionice -c 3 mvn "${MVN_ARGS[@]}"
  else
    mvn "${MVN_ARGS[@]}"
  fi
elif command -v podman >/dev/null 2>&1; then
  echo "==> Maven/Java 21 ausente no host; executando via Podman maven:3.9-eclipse-temurin-21 (--cpus=0.8)..."
  mkdir -p "${HOME}/.m2"
  CONTAINER_MVN_ARGS=(-B -f /workspace/tests/performance-gatling/pom.xml "-Dprofile=$PROFILE")
  if [[ -n "$SIMULATION" ]]; then
    CONTAINER_MVN_ARGS+=("-Dgatling.simulationClass=$SIMULATION")
  fi
  CONTAINER_MVN_ARGS+=(gatling:test)

  PODMAN_CMD=(
    podman run --rm
    --cpus=0.8
    -v "$REPO_ROOT:/workspace:Z"
    -v "${HOME}/.m2:/root/.m2:Z"
    -w /workspace/tests/performance-gatling
    docker.io/library/maven:3.9-eclipse-temurin-21
    mvn "${CONTAINER_MVN_ARGS[@]}"
  )

  if command -v systemd-run >/dev/null 2>&1 && systemctl --user status >/dev/null 2>&1; then
    systemd-run --user --scope -p CPUQuota=20% nice -n 19 ionice -c 3 "${PODMAN_CMD[@]}"
  else
    nice -n 19 ionice -c 3 "${PODMAN_CMD[@]}"
  fi
else
  echo "ERROR: Nem Maven+Java 21 nem Podman disponiveis para executar o Gatling." >&2
  exit 1
fi

rm -rf "$RESULTS_DIR"
mkdir -p "$RESULTS_DIR"

LATEST_RUN_DIR="$(find "$GATLING_DIR/target/gatling" -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -n 1 | cut -d' ' -f2- || true)"
if [[ -z "$LATEST_RUN_DIR" || ! -f "$LATEST_RUN_DIR/index.html" ]]; then
  echo "ERROR: Relatorio HTML do Gatling nao encontrado em $GATLING_DIR/target/gatling/" >&2
  exit 1
fi

# Copiar todas as execucoes para historico e colocar a mais recente na raiz de results/ para acesso direto ao index.html
cp -a "$GATLING_DIR/target/gatling/." "$RESULTS_DIR/"
cp -a "$LATEST_RUN_DIR/." "$RESULTS_DIR/"

echo "==> Gatling finalizado com sucesso. Relatorio principal: $RESULTS_DIR/index.html"
