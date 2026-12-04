#!/usr/bin/env bash
# fleet-wireguard-10-50-50-readdress.sh
# Migracao canonica da malha WireGuard para a faixa 10.50.50.0/24 e endpoint wg.atius.io
set -euo pipefail

HOST=$(hostname -s | tr '[:upper:]' '[:lower:]')
echo "=== Executando readdress WireGuard 10.50.50 no host: $HOST ==="

# 1. Atualizar /etc/hosts removendo entradas legadas de 10.100.100 e anteriores
sed -i '/10\.100\.100\./d' /etc/hosts
sed -i '/10\.50\.50\./d' /etc/hosts
sed -i '/atius-srv-[1-4]-wg/d' /etc/hosts
sed -i '/atius-srv-[1-4]-vpn/d' /etc/hosts
sed -i '/horistic-srv-wg/d' /etc/hosts
sed -i '/horistic-srv-1-vpn/d' /etc/hosts
sed -i '/GIOVANNI-W11-PC/d' /etc/hosts
sed -i '/GIOVANNI-S23/d' /etc/hosts

# Assegurar entradas canônicas dos servidores na malha WireGuard
cat << 'EOF' >> /etc/hosts
10.50.50.1 atius-srv-1-wg atius-srv-1-vpn
10.50.50.2 atius-srv-2-wg atius-srv-2-vpn
10.50.50.3 atius-srv-3-wg atius-srv-3-vpn
10.50.50.4 atius-srv-4-wg atius-srv-4-vpn atius-srv-4
10.50.50.51 horistic-srv-wg horistic-srv-1-vpn horistic-srv
EOF

# Para hosts autorizados (exceto horistic e aln), adicionar o operador
if [[ "$HOST" != *"horistic"* && "$HOST" != *"aln"* ]]; then
  echo "10.50.50.8 GIOVANNI-W11-PC giovanni-w11-pc giovanni-w11-pc-wg GIOVANNI-W11-PC-WG" >> /etc/hosts
  echo "10.50.50.10 GIOVANNI-S23 giovanni-s23 giovanni-s23-wg GIOVANNI-S23-WG" >> /etc/hosts
fi

# 2. Configurar o IP do WireGuard conforme o host
WG_CONF="/etc/wireguard/wg100.conf"
if [[ -f "$WG_CONF" ]]; then
  case "$HOST" in
    *"atius-srv-2"*)
      sed -i 's|Address = 10\.[0-9]*\.[0-9]*\.[0-9]*/[0-9]*|Address = 10.50.50.2/32|g' "$WG_CONF"
      sed -i 's|AllowedIPs = 10\.[0-9]*\.[0-9]*\.0/24|AllowedIPs = 10.50.50.0/24|g' "$WG_CONF"
      sed -i 's|Endpoint = .*|Endpoint = 10.1.1.1:51821|g' "$WG_CONF"
      systemctl restart wg-quick@wg100 || true
      ;;
    *"atius-srv-3"*)
      sed -i 's|Address = 10\.[0-9]*\.[0-9]*\.[0-9]*/[0-9]*|Address = 10.50.50.3/32|g' "$WG_CONF"
      sed -i 's|AllowedIPs = 10\.[0-9]*\.[0-9]*\.0/24|AllowedIPs = 10.50.50.0/24|g' "$WG_CONF"
      sed -i 's|Endpoint = .*|Endpoint = 10.1.1.1:51821|g' "$WG_CONF"
      systemctl restart wg-quick@wg100 || true
      ;;
    *"atius-srv-4"*)
      sed -i 's|Address = 10\.[0-9]*\.[0-9]*\.[0-9]*/[0-9]*|Address = 10.50.50.4/32|g' "$WG_CONF"
      sed -i 's|AllowedIPs = 10\.[0-9]*\.[0-9]*\.0/24|AllowedIPs = 10.50.50.0/24|g' "$WG_CONF"
      sed -i 's|Endpoint = .*|Endpoint = 10.1.1.1:51821|g' "$WG_CONF"
      systemctl restart wg-quick@wg100 || true
      ;;
    *"horistic"*)
      sed -i 's|Address = 10\.[0-9]*\.[0-9]*\.[0-9]*/[0-9]*|Address = 10.50.50.51/32|g' "$WG_CONF"
      sed -i 's|AllowedIPs = 10\.[0-9]*\.[0-9]*\.0/24|AllowedIPs = 10.50.50.0/24|g' "$WG_CONF"
      sed -i 's|Endpoint = .*|Endpoint = 10.1.1.1:51821|g' "$WG_CONF"
      iptables -D OUTPUT -d 10.100.100.8/32 -p icmp --icmp-type echo-request -j DROP 2>/dev/null || true
      iptables -C OUTPUT -d 10.50.50.8/32 -p icmp --icmp-type echo-request -j DROP 2>/dev/null || iptables -I OUTPUT 1 -d 10.50.50.8/32 -p icmp --icmp-type echo-request -m comment --comment "Block ping to GIOVANNI-W11-PC" -j DROP
      systemctl restart wg-quick@wg100 || true
      ;;
  esac
fi

# Para aln-srv: atualizar regra de iptables de bloqueio
if [[ "$HOST" == *"aln"* ]]; then
  iptables -D OUTPUT -d 10.100.100.8/32 -p icmp --icmp-type echo-request -j DROP 2>/dev/null || true
  iptables -C OUTPUT -d 10.50.50.8/32 -p icmp --icmp-type echo-request -j DROP 2>/dev/null || iptables -I OUTPUT 1 -d 10.50.50.8/32 -p icmp --icmp-type echo-request -m comment --comment "Block ping to GIOVANNI-W11-PC" -j DROP
fi

echo "=== Concluído com sucesso no host: $HOST ==="
