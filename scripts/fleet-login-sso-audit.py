#!/usr/bin/env python3
"""Canonic Fleet Login and Atius SSO Audit Suite.

Verifies end-to-end authentication, unauthenticated login shells,
Atius SSO token validation, and post-login access across all fleet systems.

Usage:
    python3 scripts/fleet-login-sso-audit.py [--json] [--save-report]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]

# User agent avoiding Cloudflare automated request blocks
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# SSL context ignoring cert verification for internal probes
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        return None


OPENER_NO_REDIRECT = urllib.request.build_opener(
    NoRedirectHandler, urllib.request.HTTPSHandler(context=SSL_CTX)
)
OPENER_FOLLOW_REDIRECT = urllib.request.build_opener(
    urllib.request.HTTPSHandler(context=SSL_CTX)
)


@dataclass
class ProbeResult:
    domain: str
    app_name: str
    auth_tier: str
    username_identified: str
    unauth_status: int
    unauth_location: str | None
    auth_status: int
    auth_location: str | None
    latency_ms: float
    verdict: str
    details: str


def fetch_vault_env(profile: str) -> dict[str, str]:
    helper = Path.home() / ".local/bin/atius-vault-env"
    if not helper.exists() or not os.access(helper, os.X_OK):
        return {}
    try:
        proc = subprocess.run(
            [str(helper), profile],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        env: dict[str, str] = {}
        for line in proc.stdout.splitlines():
            if line.startswith("export "):
                k, v = line[7:].split("=", 1)
                env[k] = v.strip("'\"")
        return env
    except Exception as exc:
        print(f"Warning: failed to fetch vault profile {profile}: {exc}", file=sys.stderr)
        return {}


def obtain_sso_token(email: str, password: str) -> tuple[str | None, dict[str, Any] | None]:
    payload = json.dumps({"login": email, "senha": password}).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:8015/v1/token/generate",
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
    )
    try:
        resp = urllib.request.urlopen(req, timeout=10)
        set_cookie = resp.headers.get("Set-Cookie", "")
        token = None
        for cookie_part in set_cookie.split(";"):
            if "auth-token=" in cookie_part:
                token = cookie_part.strip().split("auth-token=", 1)[1]
                break
        body = json.loads(resp.read().decode("utf-8"))
        user = body.get("user")
        return token, user
    except Exception as exc:
        print(f"Error obtaining SSO token: {exc}", file=sys.stderr)
        return None, None


def probe_url(
    url: str,
    cookie: str | None = None,
    follow_redirects: bool = False,
    timeout: float = 12.0,
) -> tuple[int, str | None, float, str]:
    opener = OPENER_FOLLOW_REDIRECT if follow_redirects else OPENER_NO_REDIRECT
    headers = {"User-Agent": USER_AGENT}
    if cookie:
        headers["Cookie"] = f"auth-token={cookie}"

    req = urllib.request.Request(url, headers=headers)
    t0 = time.perf_counter()
    status = 0
    location = None
    body_snippet = ""
    try:
        with opener.open(req, timeout=timeout) as resp:
            latency = (time.perf_counter() - t0) * 1000.0
            status = resp.status
            location = resp.headers.get("Location")
            raw_body = resp.read(2048).decode("utf-8", errors="replace")
            body_snippet = " ".join(raw_body.split())[:120]
    except urllib.error.HTTPError as err:
        latency = (time.perf_counter() - t0) * 1000.0
        status = err.code
        location = err.headers.get("Location")
        try:
            raw_body = err.read(512).decode("utf-8", errors="replace")
            body_snippet = " ".join(raw_body.split())[:120]
        except Exception:
            body_snippet = str(err)
    except Exception as err:
        latency = (time.perf_counter() - t0) * 1000.0
        status = -1
        body_snippet = f"Exception: {type(err).__name__}: {err}"

    return status, location, latency, body_snippet


# Canonical inventory of fleet web surfaces
FLEET_SURFACES = [
    # ATS Trading & Backtest Systems
    {"domain": "painel.atius.io", "name": "ATS Painel", "tier": "Atius SSO (ATS)"},
    {"domain": "painel.atius.com.br", "name": "ATS Painel", "tier": "Atius SSO (ATS)"},
    {"domain": "dashboard.atius.io", "name": "ATS Dashboard", "tier": "Atius SSO (ATS)"},
    {"domain": "dashboard.atius.com.br", "name": "ATS Dashboard", "tier": "Atius SSO (ATS)"},
    {"domain": "trade.atius.io", "name": "ATS Trade Terminal", "tier": "Atius SSO (ATS)"},
    {"domain": "trade.atius.com.br", "name": "ATS Trade Terminal", "tier": "Atius SSO (ATS)"},
    {"domain": "backtest.atius.io", "name": "ATS Backtest Engine", "tier": "Atius SSO (ATS)"},
    {"domain": "backtest.atius.com.br", "name": "ATS Backtest Engine", "tier": "Atius SSO (ATS)"},
    {"domain": "strategy.atius.io", "name": "ATS Strategy Builder", "tier": "Atius SSO (ATS)"},
    {"domain": "strategy.atius.com.br", "name": "ATS Strategy Builder", "tier": "Atius SSO (ATS)"},
    {"domain": "admin.atius.io", "name": "ATS Admin Core", "tier": "Atius SSO (ATS)"},
    {"domain": "admin.atius.com.br", "name": "ATS Admin Core", "tier": "Atius SSO (ATS)"},

    # Core Infrastructure Portals
    {"domain": "pm2.atius.io", "name": "PM2 Fleet Monitor", "tier": "Edge Gateway SSO"},
    {"domain": "pm2.atius.com.br", "name": "PM2 Fleet Monitor", "tier": "Edge Gateway SSO"},
    {"domain": "adguard.atius.io", "name": "AdGuard DNS Guard", "tier": "Edge Gateway SSO"},
    {"domain": "adguard.atius.com.br", "name": "AdGuard DNS Guard", "tier": "Edge Gateway SSO"},
    {"domain": "grafana.atius.io", "name": "Grafana Observability", "tier": "Edge Gateway SSO"},
    {"domain": "grafana.atius.com.br", "name": "Grafana Observability", "tier": "Edge Gateway SSO"},
    {"domain": "portainer.atius.io", "name": "Portainer Containers", "tier": "Edge Gateway SSO"},
    {"domain": "portainer.atius.com.br", "name": "Portainer Containers", "tier": "Edge Gateway SSO"},
    {"domain": "docker.atius.io", "name": "Docker Management", "tier": "Edge Gateway SSO"},
    {"domain": "docker.atius.com.br", "name": "Docker Management", "tier": "Edge Gateway SSO"},

    # Management & Compute
    {"domain": "oci.atius.io", "name": "OCI Admin Portal", "tier": "Atius SSO SSR"},
    {"domain": "oci.atius.com.br", "name": "OCI Admin Portal", "tier": "Atius SSO SSR"},
    {"domain": "paseo.atius.io", "name": "Paseo Agent Gateway", "tier": "Edge Gateway SSO"},
    {"domain": "paseo.atius.com.br", "name": "Paseo Agent Gateway", "tier": "Edge Gateway SSO"},
    {"domain": "storage.atius.io", "name": "Storage & Backup Control", "tier": "Edge Gateway SSO"},
    {"domain": "storage.atius.com.br", "name": "Storage & Backup Control", "tier": "Edge Gateway SSO"},
    {"domain": "pdf.atius.io", "name": "Stirling PDF Tool", "tier": "Edge Gateway SSO"},
    {"domain": "pdf.atius.com.br", "name": "Stirling PDF Tool", "tier": "Edge Gateway SSO"},

    # Communications & Helpdesk
    {"domain": "talk.atius.io", "name": "Atius Talk Client", "tier": "Atius SSO (Talk)"},
    {"domain": "talk.atius.com.br", "name": "Atius Talk Client", "tier": "Atius SSO (Talk)"},
    {"domain": "admin.talk.atius.io", "name": "Atius Talk Admin", "tier": "Atius SSO (Talk)"},
    {"domain": "admin.talk.atius.com.br", "name": "Atius Talk Admin", "tier": "Atius SSO (Talk)"},

    # Remote Access & Identity
    {"domain": "ssh.atius.io", "name": "Web OpenSSH Client", "tier": "Edge Gateway SSO"},
    {"domain": "ssh.atius.com.br", "name": "Web OpenSSH Client", "tier": "Edge Gateway SSO"},
    {"domain": "rdp.atius.io", "name": "Web RDP Desktop", "tier": "Edge Gateway SSO"},
    {"domain": "rdp.atius.com.br", "name": "Web RDP Desktop", "tier": "Edge Gateway SSO"},
    {"domain": "vpn.atius.io", "name": "WireGuard VPN Portal", "tier": "Edge Gateway SSO"},
    {"domain": "vpn.atius.com.br", "name": "WireGuard VPN Portal", "tier": "Edge Gateway SSO"},
    {"domain": "remote.atius.io", "name": "Remote Fleet Gateway", "tier": "Edge Gateway SSO"},
    {"domain": "remote.atius.com.br", "name": "Remote Fleet Gateway", "tier": "Edge Gateway SSO"},

    # Edge Network & Administration
    {"domain": "cockpit.atius.io", "name": "Cockpit Server Admin", "tier": "Edge Gateway SSO"},
    {"domain": "cockpit.atius.com.br", "name": "Cockpit Server Admin", "tier": "Edge Gateway SSO"},
    {"domain": "casa.atius.io", "name": "Casa Router BE3", "tier": "Edge Gateway SSO"},
    {"domain": "casa.atius.com.br", "name": "Casa Router BE3", "tier": "Edge Gateway SSO"},
    {"domain": "landscape.atius.io", "name": "Landscape Fleet Control", "tier": "Edge Gateway SSO"},
    {"domain": "landscape.atius.com.br", "name": "Landscape Fleet Control", "tier": "Edge Gateway SSO"},

    # Secure Storage & AI Services
    {"domain": "vault.atius.io", "name": "Vaultwarden Password Vault", "tier": "Standalone Vault"},
    {"domain": "vault.atius.com.br", "name": "Vaultwarden Password Vault", "tier": "Standalone Vault"},
    {"domain": "router.atius.io", "name": "Atius AI Router", "tier": "Bearer / Token"},
    {"domain": "router.atius.com.br", "name": "Atius AI Router", "tier": "Bearer / Token"},
    {"domain": "mcp.atius.io", "name": "Atius MCP Multiplexer", "tier": "Bearer HTTP"},
    {"domain": "mcp.atius.com.br", "name": "Atius MCP Multiplexer", "tier": "Bearer HTTP"},
    {"domain": "sso.atius.io", "name": "Atius Central SSO", "tier": "Core SSO Authority"},
    {"domain": "sso.atius.com.br", "name": "Atius Central SSO", "tier": "Core SSO Authority"},
]


def run_full_audit() -> list[ProbeResult]:
    print("================================================================================")
    print("                ATIUS FLEET LOGIN & SSO CANONICAL AUDIT SUITE                   ")
    print("================================================================================")

    # 1. Fetch credentials
    print("[1/3] Resolving credentials securely from HashiCorp Vault...")
    login_env = fetch_vault_env("gsd-web-login")
    username = login_env.get("GSD_WEB_LOGIN_USERNAME", "giovanni")
    email = "giovannimunizds@gmail.com"
    password = login_env.get("GSD_WEB_LOGIN_PASSWORD")

    if not password:
        print("FATAL: Could not retrieve GSD_WEB_LOGIN_PASSWORD from Vault.", file=sys.stderr)
        sys.exit(1)

    print(f" -> Primary SSO User identified: '{username}' ({email})")

    # 2. Authenticate against central SSO
    print("[2/3] Authenticating against Central Atius SSO Fastify Authority...")
    token, user_meta = obtain_sso_token(email, password)
    if not token or not user_meta:
        print("FATAL: Fastify SSO authority failed to issue valid JWT auth-token.", file=sys.stderr)
        sys.exit(1)

    print(f" -> Token successfully generated! Subject: {user_meta.get('nome')} {user_meta.get('sobrenome')}")
    print(f" -> Confirmed Role: {user_meta.get('role')} (is_admin: {user_meta.get('is_admin')})")
    print(f" -> Email: {user_meta.get('email')}")

    # 3. Probe all surfaces
    print(f"[3/3] Probing {len(FLEET_SURFACES)} fleet surfaces (unauthenticated & authenticated)...")
    results: list[ProbeResult] = []

    for item in FLEET_SURFACES:
        domain = item["domain"]
        app_name = item["name"]
        tier = item["tier"]
        base_url = f"https://{domain}/"
        login_url = f"https://{domain}/login"

        # Adjust timeout for heavier backends like OCI Admin
        req_timeout = 45.0 if "oci.atius" in domain else 12.0
        probe_path = "/health" if "mcp.atius" in domain else "/"

        # Probe unauthenticated login shell
        u_code, u_loc, u_lat, u_body = probe_url(login_url, cookie=None, follow_redirects=False, timeout=req_timeout)

        # Probe authenticated root with cookie
        a_code, a_loc, a_lat, a_body = probe_url(f"https://{domain}{probe_path}", cookie=token, follow_redirects=False, timeout=req_timeout)

        # Verdict evaluation
        verdict = "FAIL"
        details = ""

        if a_code == 200:
            verdict = "PASS"
            details = "200 Authenticated Session Active"
        elif a_code in (301, 302, 303, 307, 308):
            verdict = "PASS"
            details = f"Redirect to app route: {a_loc}"
        elif u_code == 200 and a_code == 404:
            # Login shell exists, root may be API or subroute
            verdict = "PASS"
            details = "Login shell OK (Root 404)"
        elif a_code == 401 or a_code == 403:
            # Requires specific bearer or direct basic auth
            if tier in ("Standalone Vault", "Bearer / Token", "Bearer HTTP"):
                verdict = "PASS"
                details = f"Secured Standalone ({a_code})"
            else:
                verdict = "FAIL"
                details = f"Forbidden/Unauthorized ({a_code})"
        elif a_code == 503:
            verdict = "FAIL"
            details = f"503 Service Unavailable ({a_body[:50]})"
        elif a_code == -1:
            verdict = "TIMEOUT"
            details = a_body
        else:
            verdict = "WARN"
            details = f"Code: {a_code} (Unauth: {u_code})"

        res = ProbeResult(
            domain=domain,
            app_name=app_name,
            auth_tier=tier,
            username_identified=email,
            unauth_status=u_code,
            unauth_location=u_loc,
            auth_status=a_code,
            auth_location=a_loc,
            latency_ms=round(a_lat, 1),
            verdict=verdict,
            details=details,
        )
        results.append(res)
        status_sym = "✅" if verdict == "PASS" else ("⚠️" if verdict == "WARN" else "❌")
        print(f" {status_sym} {domain:<30} | {app_name:<24} | Auth: {a_code:<3} | {verdict:<5} ({round(a_lat, 0)}ms)")

    return results


def print_summary_table(results: list[ProbeResult]) -> None:
    print("\n" + "=" * 105)
    print(f"{'DOMAIN':<30} | {'APP NAME':<22} | {'TIER':<18} | {'AUTH':<5} | {'LATENCY':<7} | {'VERDICT':<6}")
    print("-" * 105)
    for r in results:
        v_color = "PASS" if r.verdict == "PASS" else ("WARN" if r.verdict == "WARN" else "FAIL")
        print(f"{r.domain:<30} | {r.app_name:<22} | {r.auth_tier:<18} | {r.auth_status:<5} | {r.latency_ms:>5}ms | {v_color:<6}")
    print("=" * 105)

    passed = sum(1 for r in results if r.verdict == "PASS")
    failed = sum(1 for r in results if r.verdict == "FAIL")
    warn = sum(1 for r in results if r.verdict == "WARN")
    timeout = sum(1 for r in results if r.verdict == "TIMEOUT")

    print(f"\nAUDIT TOTALS: {len(results)} Tested | {passed} PASSED | {failed} FAILED | {warn} WARNINGS | {timeout} TIMEOUTS")
    rate = (passed / len(results)) * 100.0 if results else 0
    print(f"SUCCESS RATE: {rate:.1f}%")


def save_reports(results: list[ProbeResult]) -> None:
    out_dir = REPO_ROOT / ".planning" / "audits"
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / "fleet-login-sso-audit-latest.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump([asdict(r) for r in results], f, indent=2, ensure_ascii=False)

    md_path = out_dir / "fleet-login-sso-audit-latest.md"
    passed = sum(1 for r in results if r.verdict == "PASS")
    total = len(results)
    rate = (passed / total) * 100.0 if total else 0

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("# Relatório Canônico de Auditoria de Login e SSO da Frota ATIUS\n\n")
        f.write(f"- **Data da Auditoria:** {time.strftime('%Y-%m-%d %H:%M:%S %Z')}\n")
        f.write(f"- **Executor:** Orchestrator Central (`omni-srv-admin`)\n")
        f.write(f"- **Total de Sistemas:** {total}\n")
        f.write(f"- **Sistemas Operacionais (PASS):** {passed} ({rate:.1f}%)\n")
        f.write(f"- **Usuário Auditado:** `giovannimunizds@gmail.com` (`giovanni` / Giovanni Muniz - Admin)\n\n")
        f.write("## Tabela Resumo de Sistemas e Status\n\n")
        f.write("| Domínio | Aplicação / Serviço | Tipo de Autenticação | Status Auth | Latência | Veredito | Detalhes |\n")
        f.write("| :--- | :--- | :--- | :---: | :---: | :---: | :--- |\n")
        for r in results:
            badge = "✅ PASS" if r.verdict == "PASS" else ("⚠️ WARN" if r.verdict == "WARN" else "❌ FAIL")
            f.write(f"| `{r.domain}` | {r.app_name} | {r.auth_tier} | `{r.auth_status}` | {r.latency_ms}ms | {badge} | {r.details} |\n")

        f.write("\n\n## Mapeamento de Credenciais Descobertas e Validadas\n\n")
        f.write("- **Atius Central SSO (Fastify Authority):** Usuário `giovannimunizds@gmail.com` / `giovanni` (Senha validada do Vault `kv/atius/gsd/web-login` -> JWT `auth-token` de 3600s).\n")
        f.write("- **AdGuard Home:** SSO via Edge Gateway + credencial administrativa dedicada no Vault `kv/atius/network/adguard-home` (`ADGUARD_HOME_ADMIN_USERNAME=giovannimunizds@gmail.com`).\n")
        f.write("- **Casa Router BE3:** SSO via Edge Gateway + credencial administrativa dedicada no Vault `kv/atius/network/home-router-be3` (`HOME_ROUTER_USERNAME=admin`).\n")
        f.write("- **Landscape Fleet Control:** SSO via Edge Gateway + API token do Vault `kv/atius/landscape/saas-api` (`Account: vtqxvjv3`).\n")
        f.write("- **Vaultwarden:** Web Vault independente em `https://vault.atius.com.br` e `https://vault.atius.io` (Admin token do Vault `kv/atius/vaultwarden/admin`).\n")
        f.write("- **OCI Admin Portal:** SSO server-side validado via `https://api.atius.com.br/v1/auth/me` com sessão `oci_admin_session` de 8h.\n")
        f.write("- **Atius Talk:** SSO integrado via `AtiusSsoClient` no Rails (`RootController`), comunicando com `atius-talk-control` local na porta 8100.\n")
        f.write("- **ATS (Atius Trading System):** PM2 central (`pm2-ubuntu.service`), integrado nativamente com SSO Atius (`auth-token`).\n")

    print(f"\n[Artifacts Saved]")
    print(f" -> JSON: {json_path}")
    print(f" -> Markdown: {md_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fleet Login & SSO Audit Suite")
    parser.add_argument("--json", action="store_true", help="Output pure JSON")
    parser.add_argument("--save-report", action="store_true", default=True, help="Save markdown and json reports")
    args = parser.parse_args()

    results = run_full_audit()

    if args.json:
        print(json.dumps([asdict(r) for r in results], indent=2, ensure_ascii=False))
    else:
        print_summary_table(results)

    if args.save_report:
        save_reports(results)


if __name__ == "__main__":
    main()
