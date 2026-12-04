# Relatório Canônico de Auditoria de Login e SSO da Frota ATIUS

- **Data da Auditoria:** 2026-11-20 05:04:31 -03
- **Executor:** Orchestrator Central (`omni-srv-admin`)
- **Total de Sistemas:** 56
- **Sistemas Operacionais (PASS):** 56 (100.0%)
- **Usuário Auditado:** `giovannimunizds@gmail.com` (`giovanni` / Giovanni Muniz - Admin)

## Tabela Resumo de Sistemas e Status

| Domínio | Aplicação / Serviço | Tipo de Autenticação | Status Auth | Latência | Veredito | Detalhes |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `painel.atius.io` | ATS Painel | Atius SSO (ATS) | `200` | 124.9ms | ✅ PASS | 200 Authenticated Session Active |
| `painel.atius.com.br` | ATS Painel | Atius SSO (ATS) | `200` | 48.9ms | ✅ PASS | 200 Authenticated Session Active |
| `dashboard.atius.io` | ATS Dashboard | Atius SSO (ATS) | `200` | 62.3ms | ✅ PASS | 200 Authenticated Session Active |
| `dashboard.atius.com.br` | ATS Dashboard | Atius SSO (ATS) | `200` | 59.0ms | ✅ PASS | 200 Authenticated Session Active |
| `trade.atius.io` | ATS Trade Terminal | Atius SSO (ATS) | `200` | 66.4ms | ✅ PASS | 200 Authenticated Session Active |
| `trade.atius.com.br` | ATS Trade Terminal | Atius SSO (ATS) | `200` | 66.1ms | ✅ PASS | 200 Authenticated Session Active |
| `backtest.atius.io` | ATS Backtest Engine | Atius SSO (ATS) | `200` | 65.4ms | ✅ PASS | 200 Authenticated Session Active |
| `backtest.atius.com.br` | ATS Backtest Engine | Atius SSO (ATS) | `200` | 48.5ms | ✅ PASS | 200 Authenticated Session Active |
| `strategy.atius.io` | ATS Strategy Builder | Atius SSO (ATS) | `200` | 61.0ms | ✅ PASS | 200 Authenticated Session Active |
| `strategy.atius.com.br` | ATS Strategy Builder | Atius SSO (ATS) | `200` | 34.7ms | ✅ PASS | 200 Authenticated Session Active |
| `admin.atius.io` | ATS Admin Core | Atius SSO (ATS) | `200` | 113.9ms | ✅ PASS | 200 Authenticated Session Active |
| `admin.atius.com.br` | ATS Admin Core | Atius SSO (ATS) | `200` | 994.5ms | ✅ PASS | 200 Authenticated Session Active |
| `pm2.atius.io` | PM2 Fleet Monitor | Edge Gateway SSO | `200` | 642.0ms | ✅ PASS | 200 Authenticated Session Active |
| `pm2.atius.com.br` | PM2 Fleet Monitor | Edge Gateway SSO | `200` | 115.3ms | ✅ PASS | 200 Authenticated Session Active |
| `adguard.atius.io` | AdGuard DNS Guard | Edge Gateway SSO | `200` | 127.5ms | ✅ PASS | 200 Authenticated Session Active |
| `adguard.atius.com.br` | AdGuard DNS Guard | Edge Gateway SSO | `200` | 122.2ms | ✅ PASS | 200 Authenticated Session Active |
| `grafana.atius.io` | Grafana Observability | Edge Gateway SSO | `200` | 122.1ms | ✅ PASS | 200 Authenticated Session Active |
| `grafana.atius.com.br` | Grafana Observability | Edge Gateway SSO | `200` | 67.4ms | ✅ PASS | 200 Authenticated Session Active |
| `portainer.atius.io` | Portainer Containers | Edge Gateway SSO | `200` | 202.6ms | ✅ PASS | 200 Authenticated Session Active |
| `portainer.atius.com.br` | Portainer Containers | Edge Gateway SSO | `200` | 304.0ms | ✅ PASS | 200 Authenticated Session Active |
| `docker.atius.io` | Docker Management | Edge Gateway SSO | `200` | 175.1ms | ✅ PASS | 200 Authenticated Session Active |
| `docker.atius.com.br` | Docker Management | Edge Gateway SSO | `200` | 147.5ms | ✅ PASS | 200 Authenticated Session Active |
| `oci.atius.io` | OCI Admin Portal | Atius SSO SSR | `200` | 31326.6ms | ✅ PASS | 200 Authenticated Session Active |
| `oci.atius.com.br` | OCI Admin Portal | Atius SSO SSR | `200` | 30534.5ms | ✅ PASS | 200 Authenticated Session Active |
| `paseo.atius.io` | Paseo Agent Gateway | Edge Gateway SSO | `200` | 64.0ms | ✅ PASS | 200 Authenticated Session Active |
| `paseo.atius.com.br` | Paseo Agent Gateway | Edge Gateway SSO | `200` | 46.7ms | ✅ PASS | 200 Authenticated Session Active |
| `storage.atius.io` | Storage & Backup Control | Edge Gateway SSO | `200` | 62.3ms | ✅ PASS | 200 Authenticated Session Active |
| `storage.atius.com.br` | Storage & Backup Control | Edge Gateway SSO | `200` | 1013.0ms | ✅ PASS | 200 Authenticated Session Active |
| `pdf.atius.io` | Stirling PDF Tool | Edge Gateway SSO | `200` | 1062.8ms | ✅ PASS | 200 Authenticated Session Active |
| `pdf.atius.com.br` | Stirling PDF Tool | Edge Gateway SSO | `200` | 67.8ms | ✅ PASS | 200 Authenticated Session Active |
| `talk.atius.io` | Atius Talk Client | Atius SSO (Talk) | `200` | 4073.0ms | ✅ PASS | 200 Authenticated Session Active |
| `talk.atius.com.br` | Atius Talk Client | Atius SSO (Talk) | `200` | 314.4ms | ✅ PASS | 200 Authenticated Session Active |
| `admin.talk.atius.io` | Atius Talk Admin | Atius SSO (Talk) | `301` | 13.7ms | ✅ PASS | Redirect to app route: https://talk.atius.io/admin |
| `admin.talk.atius.com.br` | Atius Talk Admin | Atius SSO (Talk) | `301` | 12.9ms | ✅ PASS | Redirect to app route: https://talk.atius.com.br/admin |
| `ssh.atius.io` | Web OpenSSH Client | Edge Gateway SSO | `308` | 54.2ms | ✅ PASS | Redirect to app route: /compute |
| `ssh.atius.com.br` | Web OpenSSH Client | Edge Gateway SSO | `308` | 13.0ms | ✅ PASS | Redirect to app route: /compute |
| `rdp.atius.io` | Web RDP Desktop | Edge Gateway SSO | `302` | 56.4ms | ✅ PASS | Redirect to app route: https://rdp.atius.io/giovanni-w11-pc |
| `rdp.atius.com.br` | Web RDP Desktop | Edge Gateway SSO | `302` | 42.4ms | ✅ PASS | Redirect to app route: https://rdp.atius.com.br/giovanni-w11-pc |
| `vpn.atius.io` | WireGuard VPN Portal | Edge Gateway SSO | `200` | 260.0ms | ✅ PASS | 200 Authenticated Session Active |
| `vpn.atius.com.br` | WireGuard VPN Portal | Edge Gateway SSO | `200` | 59.2ms | ✅ PASS | 200 Authenticated Session Active |
| `remote.atius.io` | Remote Fleet Gateway | Edge Gateway SSO | `302` | 63.4ms | ✅ PASS | Redirect to app route: /mt5/1/ |
| `remote.atius.com.br` | Remote Fleet Gateway | Edge Gateway SSO | `302` | 53.4ms | ✅ PASS | Redirect to app route: /mt5/1/ |
| `cockpit.atius.io` | Cockpit Server Admin | Edge Gateway SSO | `200` | 614.4ms | ✅ PASS | 200 Authenticated Session Active |
| `cockpit.atius.com.br` | Cockpit Server Admin | Edge Gateway SSO | `200` | 69.2ms | ✅ PASS | 200 Authenticated Session Active |
| `casa.atius.io` | Casa Router BE3 | Edge Gateway SSO | `200` | 46.6ms | ✅ PASS | 200 Authenticated Session Active |
| `casa.atius.com.br` | Casa Router BE3 | Edge Gateway SSO | `200` | 49.7ms | ✅ PASS | 200 Authenticated Session Active |
| `landscape.atius.io` | Landscape Fleet Control | Edge Gateway SSO | `200` | 58.9ms | ✅ PASS | 200 Authenticated Session Active |
| `landscape.atius.com.br` | Landscape Fleet Control | Edge Gateway SSO | `200` | 73.0ms | ✅ PASS | 200 Authenticated Session Active |
| `vault.atius.io` | Vaultwarden Password Vault | Standalone Vault | `200` | 85.2ms | ✅ PASS | 200 Authenticated Session Active |
| `vault.atius.com.br` | Vaultwarden Password Vault | Standalone Vault | `200` | 19.4ms | ✅ PASS | 200 Authenticated Session Active |
| `router.atius.io` | Atius AI Router | Bearer / Token | `200` | 56.6ms | ✅ PASS | 200 Authenticated Session Active |
| `router.atius.com.br` | Atius AI Router | Bearer / Token | `200` | 42.3ms | ✅ PASS | 200 Authenticated Session Active |
| `mcp.atius.io` | Atius MCP Multiplexer | Bearer HTTP | `200` | 71.7ms | ✅ PASS | 200 Authenticated Session Active |
| `mcp.atius.com.br` | Atius MCP Multiplexer | Bearer HTTP | `200` | 53.9ms | ✅ PASS | 200 Authenticated Session Active |
| `sso.atius.io` | Atius Central SSO | Core SSO Authority | `307` | 52.8ms | ✅ PASS | Redirect to app route: /login |
| `sso.atius.com.br` | Atius Central SSO | Core SSO Authority | `307` | 36.2ms | ✅ PASS | Redirect to app route: /login |


## Mapeamento de Credenciais Descobertas e Validadas

- **Atius Central SSO (Fastify Authority):** Usuário `giovannimunizds@gmail.com` / `giovanni` (Senha validada do Vault `kv/atius/gsd/web-login` -> JWT `auth-token` de 3600s).
- **AdGuard Home:** SSO via Edge Gateway + credencial administrativa dedicada no Vault `kv/atius/network/adguard-home` (`ADGUARD_HOME_ADMIN_USERNAME=giovannimunizds@gmail.com`).
- **Casa Router BE3:** SSO via Edge Gateway + credencial administrativa dedicada no Vault `kv/atius/network/home-router-be3` (`HOME_ROUTER_USERNAME=admin`).
- **Landscape Fleet Control:** SSO via Edge Gateway + API token do Vault `kv/atius/landscape/saas-api` (`Account: vtqxvjv3`).
- **Vaultwarden:** Web Vault independente em `https://vault.atius.com.br` e `https://vault.atius.io` (Admin token do Vault `kv/atius/vaultwarden/admin`).
- **OCI Admin Portal:** SSO server-side validado via `https://api.atius.com.br/v1/auth/me` com sessão `oci_admin_session` de 8h.
- **Atius Talk:** SSO integrado via `AtiusSsoClient` no Rails (`RootController`), comunicando com `atius-talk-control` local na porta 8100.
- **ATS (Atius Trading System):** PM2 central (`pm2-ubuntu.service`), integrado nativamente com SSO Atius (`auth-token`).
