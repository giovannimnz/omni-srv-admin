---
name: atius-sso
description: Diretriz canônica absoluta e manual de engenharia do Atius SSO e Keycloak 26.6.3 (https://auth.atius.io em K3s no aln-srv), estabelecendo o Padrão PM2 (Same-Host App-Local Login Shell), padrões OIDC/SAML/Edge Gateway+BFF+JWKS, identidade única giovanni@atius.io e validação E2E via browser-use.
---

<antigravity_adapter>
## Antigravity Tool Mapping (use instead of Codex tools)

| Codex / Claude Code | Antigravity |
|---|---|
| `apply_patch` / `Write` / `Edit` | `write_file` / `edit_file` |
| `exec_command` / `Bash` | `run_command` (runs Bash/sh on Linux) |
| `rg` / `grep` / `Glob` / `list_files` | `run_command` (grep, find) / `read_file` |
| `Read` / `read_file` | `read_file` |
| `spawn_agent` / `Task()` / `Agent()` | `invoke_subagent` / `browser` |
| `request_user_input` / `AskUserQuestion` | `ask_question` (prefer direct text) |
| `web_search` | `search_web` |

Paths on this host are Linux paths (`/home/ubuntu/...`).
</antigravity_adapter>

# Atius SSO — Diretriz Canônica Absoluta: Modelo PM2 + Keycloak `26.6.3` (`https://auth.atius.io`)

> **Status Normativo**: **ABSOLUTO, CANÔNICO & MANDATÓRIO**  
> **Autoridade**: Equipe de Arquitetura & Governança da Frota ATIUS  
> **Referência Visual e Operacional Padrão-Ouro**: `https://pm2.atius.io/login` e `https://pm2.atius.com.br/login`  
> **Provedor de Identidade Canônico**: `https://auth.atius.io` (`Keycloak 26.6.3` em K3s no `aln-srv`, `namespace: identity`, NodePort `10.31.1.17:30180`; `auth.atius.com.br` redireciona `301` para `auth.atius.io`; `keycloak.service` bare-metal no `atius-srv-1` desativado como cold rollback).

Esta skill estabelece a diretriz arquitetural definitiva para autenticação, telas de login e ciclo de vida do **Atius SSO** na frota ATIUS. Para operação detalhada de realms, clientes, temas e rollout do Keycloak, combine com a skill **`atius-keycloak-ops`**.

O modelo legado de redirecionamento para telas centrais externas (`https://sso.atius.com.br/login?return_to=...`, `https://sso.atius.io/login` ou `https://auth.atius.com.br/realms/...`) está **terminantemente depreciado e proibido** para os fluxos interativos de aplicação da frota.

---

## 0. Identidade, Runtime Keycloak & Padrões de Integração Pós-Migração

- **Keycloak `26.6.3` (K3s no `aln-srv`):** `namespace: identity`, NodePort `10.31.1.17:30180`, `postgres:17-alpine`, cota `500m CPU`/pod, `TZ=America/Sao_Paulo`. Tema `atius` completo (`login/`, `account/`, `admin/`, `email/`), URL limpa + Apache F5 reload guard em `/etc/apache2/sites-available/auth.atius.io.conf`.
- **Identidade Canônica Única:** **`username: giovanni`** + **`email: giovanni@atius.io`** em todos os realms (`master`, `atius` e futuros), com `loginWithEmailAllowed=true`, `duplicateEmailsAllowed=false` e `editUsernameAllowed=false`. O e-mail legado `giovanni.muniz@atius.io` foi **aposentado**.
- **Ferramentas Oficiais de Operação (Zero Segredos em Disco):**
  - Plugin/MCP **`atius-keycloak`** (`@keycloak/keycloak-admin-client`, 8 tools via Vault em runtime).
  - CLI **`/home/ubuntu/.local/bin/atius-kcadm`** (Vault runtime `kv/atius/browser-login/access-keys`).
- **3 Padrões Oficiais de Integração:**
  1. **OIDC Nativo:** `clientId` em slug `kebab-case` (ex.: `gitlab`, `router-ai-atius`/New-API, `keycloak-admin-readonly`), PKCE `S256` em clientes públicos, `Web Origins` explícitos (proibido `*` ou `+`).
  2. **SAML 2.0:** `clientId` = URI exato do SP Entity ID (ex.: `https://docs.atius.io/sso/metadata` -> Atius DocSpace).
  3. **Atius Admin Edge Gateway (`127.0.0.1:8210`) + BFF / JWKS Remoto:** validação JWKS (`https://auth.atius.io/realms/atius/protocol/openid-connect/certs`) com cookie `HttpOnly; Secure; SameSite=Lax`.
- **Proibições Absolutas:** proibido **`keycloak-connect`** legado e proibido armazenar tokens em **`localStorage`** ou **`sessionStorage`**.
- **Validação Web E2E Preferencial:** **`browser-use` (UltraFast + TypeSafe JEV)** em modo headless.

---

## 1. Princípio Fundamental: O Modelo PM2 (Same-Host App-Local Login Shell)

Quando qualquer usuário não autenticado tenta acessar qualquer aplicação ou console da frota (`https://<app>.atius.io` ou `https://<app>.atius.com.br`), o sistema deve:

1. **Permanecer no Host da Própria Aplicação (Zero Domain Switching):**
   - Para serviços **Atius SSO nativo / Edge Gateway `:8210`**, a barra de endereços exibe estritamente:
     ```
     https://<app>.atius.io/login        (para nós .io)
     https://<app>.atius.com.br/login    (para nós .com.br)
     ```
   - Para serviços **Keycloak Same-Host** (ex.: `gitlab.atius.io`, `gitlab.atius.com.br` e demais fachadas OIDC Keycloak), a barra de endereços permanece no próprio host em `/sso` (com `/login` redirecionando `302 -> /sso` para compatibilidade) mantendo **aparência visual 1:1** com o shell PM2.
   - É **proibido** redirecionar o navegador para `https://sso.atius.com.br/login`, `https://sso.atius.io/login` ou `https://auth.atius.com.br/realms/...` durante o fluxo normal de login.
2. **Zero Query Leak (URLs Limpas):**
   - Proibido expor `?return_to=...`, `?client_id=...`, `?redirect_uri=...` na URL visível.
   - O destino pretendido é mantido via cookie transitório host-only (`atius_sso_login_return_to`) ou sessão interna do gateway.
3. **Shell Canônico Idêntico e Unificado:**
   - Renderizado localmente via Edge Gateway (`:8210`), Apache Rewrite, Next.js Middleware ou Facade usando `renderCanonicalLoginShell`.
   - O campo **DESTINO SEGURO** exibe com ícone de escudo (`shield`) laranja exatamente o hostname puro da aplicação acessada.
   - Zero barras azuis PatternFly, zero elementos destoantes.

---

## 2. Contrato Visual e Estrutural do Shell de Login (Padrão PM2)

A geometria e estilização do shell de login seguem a implementação do Edge Gateway (`/home/ubuntu/GitHub/omni-srv-admin/modules/atius-admin-edge-sso/scripts/atius-admin-edge-gateway.js`, funções `renderCanonicalLoginShell` e `CANONICAL_LOGIN_CSS`):

- **Card Central**: `width: min(448px, 100%)`, `border-radius: 12px`, fundo `#171b22` / `rgba(17,24,39,.35)`, borda `1px solid rgba(55,65,81,.3)`.
- **Fundo da Página**: `#18191b` com gradiente suave (`linear-gradient(135deg, #1a1a1a 0%, #1f1f1f 50%, #1a1a1a 100%)`).
- **Logotipo Oficial**: Atius Mark SVG oficial (`44px`) + subtítulo `Atius SSO` em `11px` (`#9ca3af`).
- **Box "DESTINO SEGURO"**: fundo `rgba(31,41,55,.4)` / `#1b222c`, borda `1px solid rgba(55,65,81,.4)`, label `DESTINO SEGURO` (`11px`, `#9ca3af`), ícone de escudo com check (`#f97316` / `#ff7112`) + hostname puro (`14px`, `#e5e7eb`).
- **Inputs (`44px`)**:
  - "Email ou username": ícone 👤 à esquerda, placeholder `"Digite seu email ou username"`, fundo `#1f2937` / `#1a1d24`, borda `#4b5563`, texto `#ffffff`.
  - "Senha": ícone 🔒 à esquerda, placeholder `"Digite sua senha"`, botão 👁 à direita com toggle nativo (`password` <-> `text`).
  - Foco: `border-color: #f97316; box-shadow: 0 0 0 1px rgba(249,115,22,.2)`.
- **Botão Primário (`44px`, `border-radius: 10px`, `width: 100%`)**: fundo `#f97316` / `#ff7112` (hover `#ea580c` / `#e0600a`), texto branco `#ffffff`, label `"Entrar com Atius SSO"`.

---

## 3. Fluxo de Autenticação e Sessão Same-Host

```
[ Usuário Navega para https://<app>.<dominio>/ ]
                       │
                       ▼
        [ Possui cookie HttpOnly / sessão válida? ]
               ├── SIM ──► Serve a aplicação normalmente
               └── NÃO
                       │
                       ▼
        [ HTTP 302 / 307 Interno ]
        Navegador permanece em: https://<app>.<dominio>/login (ou /sso)
        Renderiza: Shell Canônico Atius SSO (Destino Seguro: <app>.<dominio>)
                       │
                       ▼
        [ Usuário digita giovanni ou giovanni@atius.io + senha ]
        POST https://<app>.<dominio>/login (Action local)
                       │
                       ▼
        [ Gateway :8210 / BFF / Facade local ]
        Valida via Keycloak OIDC/JWKS (https://auth.atius.io/realms/atius)
        ou API Central (/v1/token/generate)
                       │
         ┌─────────────┴─────────────┐
         ▼                           ▼
[ Credenciais Inválidas ]   [ Autenticação Sucesso ]
Renderiza /login com erro    Injeta Cookie HttpOnly; Secure; SameSite=Lax
"Não foi possível entrar.    (zero tokens em localStorage/sessionStorage)
 Verifique as credenciais."  HTTP 302 Redirect para https://<app>.<dominio>/
```

---

## 4. Matriz Canônica dos Sistemas da Frota

| # | Sistema / Endpoint Web | Host / Nó | Padrão Canônico | Observações Operacionais |
|---|---|---|---|---|
| **01** | `auth.atius.io` (`auth.atius.com.br` -> `301`) | `aln-srv` (K3s `identity`) | **Keycloak `26.6.3` Tema `atius`** | NodePort `10.31.1.17:30180`, `postgres:17-alpine`, URL limpa + Apache F5 reload guard. `keycloak.service` SRV-1 desativado (cold rollback). |
| **02** | `pm2.atius.io` / `pm2.atius.com.br` | `atius-srv-1` | **Edge Gateway `:8210` (Padrão-Ouro PM2)** | Referência visual e funcional 100% implementada em `/login`. |
| **03** | `grafana.atius.io` / `grafana.atius.com.br` | `atius-srv-1` / `srv-3` | **Edge Gateway `:8210` (Modelo PM2)** | Shell canônico `/login` + injeção Basic Auth upstream. |
| **04** | `portainer.atius.io` / `docker.atius.io` | `atius-srv-1` / `srv-2` | **Edge Gateway `:8210` (Modelo PM2)** | Shell canônico `/login` + injeção Portainer JWT upstream. |
| **05** | `paseo.atius.io` / `paseo.atius.com.br` | `atius-srv-1` | **Edge Gateway `:8210` (Modelo PM2)** | Shell canônico `/login` com allowlist de e-mails. |
| **06** | `agent.atius.io` / `agent.atius.com.br` | `atius-srv-1` | **Edge Gateway `:8210` (Modelo PM2)** | Proxy HTTP + WebSockets para Agent OS (`:34737`). |
| **07** | `nextcloud.atius.io` | `aln-srv` (K3s `office`) | **Edge Gateway `:8210` (Atius SSO)** | App `atius_sso` valida `X-Atius-Proxy-Secret` + `X-Atius-User-Email` (`giovanni@atius.io`). |
| **08** | `docs.atius.io` | `aln-srv` (K3s `office`) | **SAML 2.0 (`auth.atius.io`) + Facade `:8932`** | SP Entity ID `https://docs.atius.io/sso/metadata` (`Atius DocSpace`). |
| **09** | `gitlab.atius.io` / `gitlab.atius.com.br` | `atius-srv-4` | **OIDC Nativo (`gitlab`) + Facade `/sso`** | Same-host `/sso` (com `/login` e `/users/sign_in` -> `302 /sso`), shell PM2 1:1. |
| **10** | `router.atius.com.br` | `atius-srv-1` | **OIDC Nativo (`auth.atius.io`)** | New-API / Atius Router integrado via OIDC `kebab-case`. |
| **11** | `sso` / `trade` / `painel` / `dashboard` / `backtest` / `strategy` / `admin` | `atius-srv-1` | **Atius SSO / BFF + JWKS (`Modelo PM2`)** | Same-host `/login`, cookie `HttpOnly`, logout `POST /api/sso/logout` com CSRF + Origin. |
| **12** | `talk` / `admin.talk` / `remote` (`:8095`) / `oci` | `atius-srv-1` / `srv-3` | **Facade / Proxy Same-Host `/login`** | Validação de sessão antes de proxy HTTP/WebSocket. |
| **13** | `ssh.atius.com.br` (`:8088`) / `rdp.atius.com.br` (`:8196`) | `atius-srv-1` / `W11` | **Casa Remote Auth Gateway (`/login`)** | Valida sessão Atius SSO e emite ticket efêmero para ttyd/RustGuac. |
| **14** | `vpn.atius.com.br` / `adguard.atius.com.br` | `atius-srv-1` | **App-Local Facade Gateway (`/login`)** | Middleware local com fallback limpo para `/login`. |
| **15** | `landscape` / `vault` / `cockpit` / `casa` | `srv-1..3` / `BE3` | **Standalone Exceção Governada** | Exceções justificadas (Zope, Vaultwarden Zero-Knowledge, PAM Linux, firmware roteador). |
| **16** | `mcp.atius.com.br` / `mcp.atius.io` | `atius-srv-1` | **Bearer Token API (Vault)** | FastMCP sem UI (`ATIUS_MCP_TOKEN` via `kv/atius/atius-mcp/api`). |

---

## 5. Checklist de Qualidade e Conformidade (E2E com `browser-use`)

Validar preferencialmente via **`browser-use` (UltraFast + TypeSafe JEV)** em modo **headless** antes de encerrar qualquer entrega SSO:

- [ ] **Mesmo Host na Barra de Endereços**: O navegador permanece em `https://<app>.<dominio>/login` (ou `/sso` para fachadas Keycloak).
- [ ] **Zero Redirecionamentos Externos**: Sem `302/307` visível para `sso.atius.com.br`, `sso.atius.io` ou `auth.atius.com.br`.
- [ ] **Zero Query Leak**: URL limpa sem `?return_to=`, `?client_id=` ou `?redirect_uri=`.
- [ ] **Identidade Canônica**: Login funcional com `giovanni` e `giovanni@atius.io` (nunca `giovanni.muniz@atius.io`).
- [ ] **Segurança de Tokens**: Cookie `HttpOnly; Secure; SameSite=Lax`; zero tokens em `localStorage`/`sessionStorage`; zero `keycloak-connect`.
- [ ] **Contrato Visual PM2**: Card `448px`, sem barra azul PatternFly, box `DESTINO SEGURO` com escudo laranja, inputs com ícones + toggle de senha, botão `"Entrar com Atius SSO"`.
- [ ] **Logout Seguro**: `POST` com CSRF e `Origin` validados retornando ao `/login` do próprio app.

---

## 6. Arquitetura e Integração do Agent OS (`:34737`) e Slots de Agentes Hermes

O **Agent OS** (`https://agent.atius.com.br` e `https://agent.atius.io`) opera como hub de orquestração de múltiplos modelos e agentes autônomos:
- **Porta Upstream Obrigatória**: Estritamente superior a `34250` (porta canônica: **`34737`**), gerenciada via PM2 (`agent-os`).
- **Edge Gateway Ingress (`:8210`)**: Autentica requisições anônimas em `/login` no Modelo PM2 com suporte a WebSockets (`Upgrade` / `Connection`).
- **Perfis Hermes (`~/.hermes/profiles/`)**: `main`, `coder`, `research`, `seo` — gerenciados via `hermes profile create/use/list` e expostos em `GET /api/hermes/profiles` e `GET /api/hermes/bots`.
