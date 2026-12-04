#!/usr/bin/env bash
set -euo pipefail

# Padroniza fuso horario da frota para America/Sao_Paulo (UTC-3) sem alterar LANG/locale.
TARGET_TZ="America/Sao_Paulo"

if command -v timedatectl >/dev/null 2>&1; then
  CURRENT_TZ="$(timedatectl show -p Timezone --value 2>/dev/null || true)"
  if [ "$CURRENT_TZ" != "$TARGET_TZ" ]; then
    timedatectl set-timezone "$TARGET_TZ"
  fi
  timedatectl set-ntp true >/dev/null 2>&1 || true
  echo "HOST=$(hostname) TZ=$(timedatectl show -p Timezone --value) NTP=$(timedatectl show -p NTP --value) SYNC=$(timedatectl show -p NTPSynchronized --value) LANG=${LANG:-unset}"
else
  ln -snf "/usr/share/zoneinfo/$TARGET_TZ" /etc/localtime
  echo "$TARGET_TZ" > /etc/timezone
  echo "HOST=$(hostname) TZ=$(cat /etc/timezone) LANG=${LANG:-unset}"
fi
