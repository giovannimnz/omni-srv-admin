#!/usr/bin/env bash
# fleet-wireguard-interface-rename-wg50.sh
# Ajuste do nome da interface e servico WireGuard de wg100 para wg50 em toda a frota
set -euo pipefail

HOST=$(hostname -s | tr '[:upper:]' '[:lower:]')
echo "=== Renomeando interface WireGuard wg100 -> wg50 no host: $HOST ==="

# 1. Configurar wg50 a partir de wg100 se presente
if [[ -f "/etc/wireguard/wg100.conf" ]]; then
  echo "[1/4] Copiando /etc/wireguard/wg100.conf para /etc/wireguard/wg50.conf"
  cp /etc/wireguard/wg100.conf /etc/wireguard/wg50.conf
  chmod 600 /etc/wireguard/wg50.conf

  # Se houver PostUp/PostDown chamando wg100 especifico, ajustar
  sed -i 's/omni-wg100-sensitive-access-guard.sh/omni-wg50-sensitive-access-guard.sh/g' /etc/wireguard/wg50.conf
fi

# 2. Transicao de servicos systemd
echo "[2/4] Transicao do servico wg-quick: wg100 -> wg50"
systemctl stop wg-quick@wg100.service 2>/dev/null || true
systemctl disable wg-quick@wg100.service 2>/dev/null || true

if [[ -f "/etc/wireguard/wg50.conf" ]]; then
  systemctl daemon-reload
  systemctl enable wg-quick@wg50.service
  systemctl restart wg-quick@wg50.service
fi

# 3. Tratamento especifico para Horistic e ALN (regras de bloqueio/iptables)
echo "[3/4] Validando regras de iptables locais"
if [[ "$HOST" == *"horistic"* ]]; then
  iptables -D OUTPUT -d 10.50.50.8/32 -p icmp --icmp-type echo-request -j DROP 2>/dev/null || true
  iptables -I OUTPUT 1 -d 10.50.50.8/32 -p icmp --icmp-type echo-request -m comment --comment "Block ping to GIOVANNI-W11-PC" -j DROP
fi

if [[ "$HOST" == *"aln"* ]]; then
  iptables -D OUTPUT -d 10.50.50.8/32 -p icmp --icmp-type echo-request -j DROP 2>/dev/null || true
  iptables -I OUTPUT 1 -d 10.50.50.8/32 -p icmp --icmp-type echo-request -m comment --comment "Block ping to GIOVANNI-W11-PC" -j DROP
fi

# 4. Verificacao de status
echo "[4/4] Verificacao da interface wg50"
if [[ -f "/etc/wireguard/wg50.conf" ]]; then
  if wg show wg50 >/dev/null 2>&1; then
    echo "Interface wg50 esta ATIVA e operando:"
    wg show wg50
  else
    echo "AVISO: wg show wg50 falhou ao verificar interface." >&2
  fi
fi

echo "=== Concluido com sucesso no host: $HOST ==="
