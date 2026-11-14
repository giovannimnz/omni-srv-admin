"""omni horistic — Gestão, observabilidade e healthcheck do Horistic.

Verifica de forma facilitada e centralizada:
1. Status dos serviços PM2 locais (API, Web, Webhook, Bot Launcher, Bots)
2. Banco de dados PostgreSQL horistic (conexões, tamanho, tabelas, último sinal)
3. Portas locais e conectividade com horistic-srv via túnel OCI DRG
4. Probes de subdomínios públicos HTTPS (*.horistic.com)
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

import click

from omni.db_runtime import run_sql


# Caminhos e configurações canônicas
REPO_DIR = Path(
    os.environ.get("HORISTIC_REPO_DIR", "/home/ubuntu/GitHub/Atius-Capital/horistic")
)
CONFIG_ENV_PATH = REPO_DIR / "config" / ".env"
SITES_ADMIN_SCRIPT = Path(
    os.environ.get(
        "HORISTIC_SITES_ADMIN_SCRIPT",
        str(REPO_DIR / "scripts" / "horistic-sites-admin.sh"),
    )
)

# Defaults para PostgreSQL
DEFAULT_DB_CONFIG = {
    "PGHOST": "127.0.0.1",
    "PGPORT": "8745",
    "PGUSER": "postgres",
    "PGPASSWORD": "Bkfigt!546",
    "PGDATABASE": "horistic",
}

# Subdomínios públicos do Horistic
PUBLIC_SITES = [
    ("https://api.horistic.com/v1/health", "GET", None, "API REST (8050)"),
    ("https://trade.horistic.com/login", "GET", None, "Trade Frontend (3050)"),
    (
        "https://dashboard.horistic.com/login",
        "GET",
        None,
        "Dashboard Executivo (3050)",
    ),
    ("https://painel.horistic.com/login", "GET", None, "Painel Admin (3050)"),
    ("https://backtest.horistic.com/login", "GET", None, "Backtest UI (3050)"),
    (
        "https://webhook.horistic.com/divap",
        "POST",
        b'{"healthcheck":true}',
        "Webhook TradingView (8099)",
    ),
]


def _load_horistic_db_env() -> dict[str, str]:
    """Carrega credenciais de banco do arquivo config/.env ou variáveis de ambiente."""
    env = dict(DEFAULT_DB_CONFIG)

    # 1. Carregar do arquivo config/.env se existir
    if CONFIG_ENV_PATH.exists():
        try:
            for line in CONFIG_ENV_PATH.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k == "DB_HOST":
                    env["PGHOST"] = v
                elif k == "DB_PORT":
                    env["PGPORT"] = v
                elif k == "DB_USER":
                    env["PGUSER"] = v
                elif k == "DB_PASSWORD":
                    env["PGPASSWORD"] = v
                elif k == "DB_NAME":
                    env["PGDATABASE"] = v
        except Exception:
            pass

    # 2. Sobrescrever com variáveis de ambiente explícitas se definidas
    if os.environ.get("HORISTIC_DB_HOST"):
        env["PGHOST"] = os.environ["HORISTIC_DB_HOST"]
    if os.environ.get("HORISTIC_DB_PORT"):
        env["PGPORT"] = os.environ["HORISTIC_DB_PORT"]
    if os.environ.get("HORISTIC_DB_USER"):
        env["PGUSER"] = os.environ["HORISTIC_DB_USER"]
    if os.environ.get("HORISTIC_DB_PASSWORD"):
        env["PGPASSWORD"] = os.environ["HORISTIC_DB_PASSWORD"]
    if os.environ.get("HORISTIC_DB_NAME"):
        env["PGDATABASE"] = os.environ["HORISTIC_DB_NAME"]

    env["PATH"] = os.environ.get("PATH", "/usr/bin:/bin")
    return env


def _check_tcp_port(
    host: str, port: int, timeout: float = 1.5
) -> dict[str, Any]:
    """Testa a conectividade de uma porta TCP e mede latência em ms."""
    t0 = time.perf_counter()
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
        sock.close()
        ms = round((time.perf_counter() - t0) * 1000, 2)
        return {"open": True, "latency_ms": ms, "error": None}
    except Exception as exc:
        ms = round((time.perf_counter() - t0) * 1000, 2)
        return {"open": False, "latency_ms": ms, "error": str(exc)}


def _get_pm2_services() -> list[dict[str, Any]]:
    """Obtém os serviços PM2 relacionados ao Horistic via `pm2 jlist`."""
    try:
        proc = subprocess.run(
            ["pm2", "jlist"],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        if proc.returncode != 0:
            return []
        data = json.loads(proc.stdout)
        results = []
        for item in data:
            name = item.get("name", "")
            if "horistic" in name:
                status = item.get("pm2_env", {}).get("status", "unknown")
                restarts = item.get("pm2_env", {}).get("restart_time", 0)
                uptime_ms = item.get("pm2_env", {}).get("pm_uptime", 0)
                cpu = item.get("monit", {}).get("cpu", 0)
                mem = item.get("monit", {}).get("memory", 0)
                mem_mb = round(mem / (1024 * 1024), 1)

                uptime_str = "N/A"
                if uptime_ms:
                    sec = int(time.time() - (uptime_ms / 1000))
                    if sec > 86400:
                        uptime_str = f"{sec // 86400}d {(sec % 86400) // 3600}h"
                    elif sec > 3600:
                        uptime_str = f"{sec // 3600}h {(sec % 3600) // 60}m"
                    else:
                        uptime_str = f"{sec // 60}m {sec % 60}s"

                # Launcher em 'waiting restart' é ciclo normal
                is_normal_waiting = (
                    "launcher" in name and status == "waiting restart"
                )

                results.append(
                    {
                        "pm_id": item.get("pm_id"),
                        "name": name,
                        "status": status,
                        "healthy": (status == "online" or is_normal_waiting),
                        "is_cycle": is_normal_waiting,
                        "cpu_pct": cpu,
                        "mem_mb": mem_mb,
                        "restarts": restarts,
                        "uptime": uptime_str,
                        "pid": item.get("pid"),
                    }
                )
        return sorted(results, key=lambda x: x["pm_id"])
    except Exception:
        return []


def _get_db_status() -> dict[str, Any]:
    """Coleta métricas e status do banco PostgreSQL Horistic."""
    db_env = _load_horistic_db_env()

    # Checar porta primeiro
    port_check = _check_tcp_port(
        db_env["PGHOST"], int(db_env["PGPORT"]), timeout=2.0
    )
    if not port_check["open"]:
        return {
            "connected": False,
            "error": f"Porta {db_env['PGHOST']}:{db_env['PGPORT']} inacessível ({port_check['error']})",
            "host": db_env["PGHOST"],
            "port": db_env["PGPORT"],
            "database": db_env["PGDATABASE"],
        }

    sql = """
    SELECT json_build_object(
        'database', current_database(),
        'version', version(),
        'db_size', pg_size_pretty(pg_database_size(current_database())),
        'active_connections', (SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()),
        'max_connections', (SELECT setting::int FROM pg_settings WHERE name = 'max_connections'),
        'total_accounts', (SELECT count(*) FROM user_account),
        'active_accounts', (SELECT count(*) FROM user_account WHERE ativa = true),
        'open_positions', (SELECT count(*) FROM posicoes),
        'closed_positions', (SELECT count(*) FROM posicoes_fechadas),
        'total_signals', (SELECT count(*) FROM tradingview_signals_raw),
        'last_signal', (
            SELECT json_build_object(
                'id', id,
                'endpoint', endpoint,
                'symbol', symbol,
                'side', side,
                'received_at', received_at,
                'age_seconds', ROUND(EXTRACT(EPOCH FROM (NOW() - received_at)))
            )
            FROM tradingview_signals_raw
            ORDER BY id DESC
            LIMIT 1
        ),
        'bot_account_15', (
            SELECT json_build_object(
                'id', a.id,
                'nome', a.nome,
                'exchange_id', a.exchange_id,
                'ativa', a.ativa,
                'max_posicoes', a.max_posicoes,
                'max_risk_pct', c.max_risk_pct_capital_total,
                'strategy_code', s.code,
                'strategy_name', s.name
            )
            FROM user_account a
            LEFT JOIN user_account_config c ON c.account_id = a.id
            LEFT JOIN user_account_strategies s ON s.id = c.strategy_id
            WHERE a.id = 15
            LIMIT 1
        )
    );
    """

    t0 = time.perf_counter()
    try:
        raw_output = run_sql(sql, env=db_env, timeout=6)
        query_ms = round((time.perf_counter() - t0) * 1000, 2)
        parsed = json.loads(raw_output)
        return {
            "connected": True,
            "host": db_env["PGHOST"],
            "port": db_env["PGPORT"],
            "database": db_env["PGDATABASE"],
            "query_latency_ms": query_ms,
            "error": None,
            **parsed,
        }
    except Exception as exc:
        return {
            "connected": False,
            "host": db_env["PGHOST"],
            "port": db_env["PGPORT"],
            "database": db_env["PGDATABASE"],
            "error": str(exc),
        }


def _probe_sites() -> list[dict[str, Any]]:
    """Executa probes HTTP/HTTPS nos subdomínios do Horistic."""
    results = []
    headers = {"User-Agent": "omni-cli/horistic-check"}
    for url, method, body, label in PUBLIC_SITES:
        req_headers = dict(headers)
        if body:
            req_headers["Content-Type"] = "application/json"
        req = urllib.request.Request(
            url, data=body, headers=req_headers, method=method
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=4.0) as resp:
                ms = round((time.perf_counter() - t0) * 1000, 1)
                results.append(
                    {
                        "url": url,
                        "label": label,
                        "status_code": resp.status,
                        "latency_ms": ms,
                        "healthy": resp.status in (200, 307, 308),
                        "error": None,
                    }
                )
        except urllib.error.HTTPError as http_err:
            ms = round((time.perf_counter() - t0) * 1000, 1)
            results.append(
                {
                    "url": url,
                    "label": label,
                    "status_code": http_err.code,
                    "latency_ms": ms,
                    "healthy": http_err.code in (200, 307, 308),
                    "error": str(http_err),
                }
            )
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000, 1)
            results.append(
                {
                    "url": url,
                    "label": label,
                    "status_code": 0,
                    "latency_ms": ms,
                    "healthy": False,
                    "error": str(exc),
                }
            )
    return results


# ═══════════════════════════════════════════════════════════════
# CLI Group
# ═══════════════════════════════════════════════════════════════


@click.group(name="horistic")
def horistic():
    """Gestão, observabilidade e healthcheck do Horistic (Serviços, DB, DRG e Sites)."""


@horistic.command("status")
@click.option(
    "--json", "as_json", is_flag=True, help="Emite o resultado completo em formato JSON."
)
@click.option(
    "-q",
    "--quick",
    is_flag=True,
    help="Modo rápido: pula os probes de sites HTTPS externos.",
)
def status_cmd(as_json: bool, quick: bool):
    """Verificação completa de saúde do Horistic: PM2, PostgreSQL, Portas e Sites."""
    services = _get_pm2_services()
    db = _get_db_status()

    # Portas locais
    ports = {
        "8050 (API Fastify)": _check_tcp_port("127.0.0.1", 8050),
        "3050 (Web Next.js)": _check_tcp_port("127.0.0.1", 3050),
        "8099 (Webhook Signals)": _check_tcp_port("127.0.0.1", 8099),
        "8745 (PostgreSQL)": _check_tcp_port("127.0.0.1", 8745),
    }

    # Túnel OCI DRG para horistic-srv
    drg = {
        "10.51.1.1:22 (SSH DRG)": _check_tcp_port("10.51.1.1", 22),
        "10.51.1.1:443 (Apache DRG)": _check_tcp_port("10.51.1.1", 443),
    }

    sites = [] if quick else _probe_sites()

    # Cálculo da saúde global
    services_ok = len(services) > 0 and all(s["healthy"] for s in services)
    db_ok = db.get("connected", False)
    ports_ok = all(p["open"] for p in ports.values())
    drg_ok = any(p["open"] for p in drg.values())
    sites_ok = True if quick else all(s["healthy"] for s in sites)

    if services_ok and db_ok and ports_ok and drg_ok and sites_ok:
        global_status = "HEALTHY"
    elif not db_ok or not services_ok:
        global_status = "CRITICAL"
    else:
        global_status = "DEGRADED"

    report = {
        "timestamp": datetime.now().isoformat(),
        "global_status": global_status,
        "services": services,
        "database": db,
        "ports": ports,
        "drg_tunnel": drg,
        "sites": sites,
    }

    if as_json:
        click.echo(json.dumps(report, indent=2, ensure_ascii=False))
        sys.exit(0 if global_status in ("HEALTHY", "DEGRADED") else 1)

    # Output Formatado Colorido
    click.echo(
        click.style("═" * 70, fg="bright_cyan", bold=True)
    )
    status_color = (
        "green"
        if global_status == "HEALTHY"
        else ("yellow" if global_status == "DEGRADED" else "red")
    )
    click.echo(
        f"  HORISTIC SYSTEM STATUS: "
        + click.style(f"[{global_status}]", fg=status_color, bold=True)
        + f"  —  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    click.echo(
        click.style("═" * 70, fg="bright_cyan", bold=True)
    )

    # 1. Serviços PM2
    click.echo(click.style("\n[1] SERVIÇOS PM2 (Namespace Horistic):", bold=True))
    if not services:
        click.secho("  ✗ Nenhum processo PM2 horistic encontrado!", fg="red")
    else:
        total_cpu = sum(s["cpu_pct"] for s in services)
        total_mem = sum(s["mem_mb"] for s in services)
        for s in services:
            if s["status"] == "online":
                badge = click.style("● ONLINE", fg="green", bold=True)
            elif s["is_cycle"]:
                badge = click.style("↻ CICLO ", fg="blue", bold=True)
            else:
                badge = click.style(f"✗ {s['status'].upper()}", fg="red", bold=True)

            click.echo(
                f"  {badge}  "
                f"{s['name']:<32} "
                f"pid:{str(s['pid'] or '-'):<6} "
                f"cpu:{s['cpu_pct']:>4.1f}% "
                f"mem:{s['mem_mb']:>5.1f}MB "
                f"rest:{s['restarts']:<5} "
                f"up:{s['uptime']}"
            )
        click.echo(
            click.style(
                f"  Subtotal Recursos PM2: {total_cpu:.1f}% CPU | {total_mem:.1f} MB RAM",
                fg="bright_black",
            )
        )

    # 2. Banco de Dados PostgreSQL
    click.echo(
        click.style("\n[2] BANCO DE DADOS POSTGRESQL (horistic):", bold=True)
    )
    if not db.get("connected"):
        click.secho(f"  ✗ FALHA NA CONEXÃO: {db.get('error')}", fg="red", bold=True)
    else:
        click.echo(
            f"  "
            + click.style("✓ CONECTADO", fg="green", bold=True)
            + f"  {db['host']}:{db['port']}/{db['database']} "
            + click.style(f"({db.get('query_latency_ms', 0)} ms)", fg="bright_black")
        )
        click.echo(
            f"  • Tamanho no disco:   {click.style(str(db.get('db_size', 'N/A')), fg='cyan', bold=True)}"
        )
        click.echo(
            f"  • Conexões ativas:    {db.get('active_connections', 0)} / {db.get('max_connections', 100)}"
        )
        click.echo(
            f"  • Contas cadastradas: {db.get('total_accounts', 0)} total | {click.style(str(db.get('active_accounts', 0)), fg='green')} ativas"
        )
        click.echo(
            f"  • Posições:           {click.style(str(db.get('open_positions', 0)), fg='yellow', bold=True)} abertas | {db.get('closed_positions', 0)} encerradas"
        )
        click.echo(
            f"  • Sinais TradingView: {db.get('total_signals', 0)} gravados"
        )

        last_sig = db.get("last_signal")
        if last_sig and isinstance(last_sig, dict):
            age = last_sig.get("age_seconds", 0)
            age_str = (
                f"{age}s atrás"
                if age < 60
                else (f"{age//60}m atrás" if age < 3600 else f"{age//3600}h atrás")
            )
            click.echo(
                f"  • Último sinal:       #{last_sig.get('id')} em {last_sig.get('endpoint')} "
                f"({age_str}) - {last_sig.get('symbol') or 'N/A'} {last_sig.get('side') or ''}"
            )

        bot15 = db.get("bot_account_15")
        if bot15 and isinstance(bot15, dict):
            strat = bot15.get("strategy_name") or bot15.get("strategy_code") or "N/A"
            click.echo(
                f"  • Bot Ativo (ID {bot15.get('id')}): {click.style(str(bot15.get('nome')), bold=True)} "
                f"| Max Pos: {bot15.get('max_posicoes')} | Risco Max: {bot15.get('max_risk_pct')}% | Est: {strat}"
            )

    # 3. Portas Locais & Túnel DRG
    click.echo(
        click.style("\n[3] REDE, PORTAS LOCAIS & TÚNEL OCI DRG:", bold=True)
    )
    for name, res in ports.items():
        if res["open"]:
            icon = click.style("✓", fg="green", bold=True)
            click.echo(f"  {icon} Porta Local {name:<26} Aberta ({res['latency_ms']} ms)")
        else:
            icon = click.style("✗", fg="red", bold=True)
            click.echo(f"  {icon} Porta Local {name:<26} FECHADA ({res['error']})")

    for name, res in drg.items():
        if res["open"]:
            icon = click.style("✓", fg="green", bold=True)
            click.echo(f"  {icon} DRG Tunnel  {name:<26} Aberto ({res['latency_ms']} ms)")
        else:
            icon = click.style("✗", fg="red", bold=True)
            click.echo(f"  {icon} DRG Tunnel  {name:<26} INACESSÍVEL ({res['error']})")

    # 4. Probes Públicos HTTPS
    if not quick:
        click.echo(
            click.style("\n[4] ENDPOINTS PÚBLICOS HTTPS (*.horistic.com):", bold=True)
        )
        for s in sites:
            if s["healthy"]:
                badge = click.style(f"✓ HTTP {s['status_code']}", fg="green", bold=True)
            else:
                badge = click.style(
                    f"✗ HTTP {s['status_code'] or 'ERR'}", fg="red", bold=True
                )
            click.echo(
                f"  {badge}  {s['label']:<28} {s['latency_ms']:>6.1f} ms  {click.style(s['url'], fg='bright_black')}"
            )

    click.echo(click.style("\n" + "═" * 70, fg="bright_cyan", bold=True))
    sys.exit(0 if global_status in ("HEALTHY", "DEGRADED") else 1)


@horistic.command("db")
@click.option(
    "--json", "as_json", is_flag=True, help="Emite o diagnóstico em JSON."
)
@click.option(
    "--signals",
    default=5,
    show_default=True,
    help="Quantidade de sinais recentes para exibir.",
)
@click.option(
    "--trades",
    default=5,
    show_default=True,
    help="Quantidade de posições fechadas recentes para exibir.",
)
def db_cmd(as_json: bool, signals: int, trades: int):
    """Diagnóstico aprofundado do banco de dados PostgreSQL Horistic."""
    db_env = _load_horistic_db_env()
    status = _get_db_status()

    if not status.get("connected"):
        if as_json:
            click.echo(json.dumps(status, indent=2))
        else:
            click.secho(
                f"✗ Erro ao conectar no PostgreSQL: {status.get('error')}",
                fg="red",
                bold=True,
            )
        sys.exit(1)

    # Consultar posições abertas
    sql_open = """
    SELECT json_agg(p) FROM (
        SELECT id, conta_id, simbolo, side, quantidade, preco_medio, pnl_corrente, leverage, status, data_hora_abertura
        FROM posicoes
        ORDER BY id DESC
    ) p;
    """

    # Consultar últimos sinais
    sql_signals = f"""
    SELECT json_agg(s) FROM (
        SELECT id, endpoint, 
               COALESCE(symbol, payload_json->>'ticker', payload_json->>'symbol', '') AS symbol,
               COALESCE(side, payload_json->>'side', '') AS side,
               timeframe, 
               LEFT(raw_payload, 50) AS payload_preview,
               received_at
        FROM tradingview_signals_raw
        ORDER BY id DESC
        LIMIT {max(1, signals)}
    ) s;
    """

    # Consultar últimos trades fechados
    sql_closed = f"""
    SELECT json_agg(f) FROM (
        SELECT id, conta_id, simbolo, side, preco_entrada, preco_saida, liquid_pnl, data_hora_fechamento
        FROM posicoes_fechadas
        ORDER BY id DESC
        LIMIT {max(1, trades)}
    ) f;
    """

    open_positions = []
    recent_signals = []
    recent_trades = []

    try:
        raw_open = run_sql(sql_open, env=db_env, timeout=5)
        if raw_open and raw_open != "null":
            open_positions = json.loads(raw_open)
    except Exception:
        pass

    try:
        raw_signals = run_sql(sql_signals, env=db_env, timeout=5)
        if raw_signals and raw_signals != "null":
            recent_signals = json.loads(raw_signals)
    except Exception:
        pass

    try:
        raw_closed = run_sql(sql_closed, env=db_env, timeout=5)
        if raw_closed and raw_closed != "null":
            recent_trades = json.loads(raw_closed)
    except Exception:
        pass

    full_data = {
        "summary": status,
        "open_positions": open_positions,
        "recent_signals": recent_signals,
        "recent_closed_trades": recent_trades,
    }

    if as_json:
        click.echo(json.dumps(full_data, indent=2, ensure_ascii=False))
        return

    click.echo(
        click.style("═" * 70, fg="bright_cyan", bold=True)
    )
    click.echo(
        f"  HORISTIC POSTGRESQL DIAGNOSTIC: "
        + click.style(f"{status['host']}:{status['port']}/{status['database']}", fg="cyan", bold=True)
        + f"  ({status.get('db_size')})"
    )
    click.echo(
        click.style("═" * 70, fg="bright_cyan", bold=True)
    )

    click.echo(
        f"\n• Conexões Ativas: {status.get('active_connections')} / {status.get('max_connections')} | "
        f"Contas Ativas: {status.get('active_accounts')} / {status.get('total_accounts')} | "
        f"Sinais Gravados: {status.get('total_signals')}"
    )

    # Posições abertas
    click.echo(
        click.style(
            f"\n[POSIÇÕES ABERTAS NO MOMENTO ({len(open_positions)})]:", bold=True
        )
    )
    if not open_positions:
        click.echo("  Nenhuma posição aberta no momento.")
    else:
        for p in open_positions:
            side_color = "green" if p.get("side") == "Buy" else "red"
            side = click.style(str(p.get("side")), fg=side_color, bold=True)
            pnl = float(p.get("pnl_corrente") or 0.0)
            pnl_str = (
                click.style(f"+{pnl:.2f} USDT", fg="green")
                if pnl >= 0
                else click.style(f"{pnl:.2f} USDT", fg="red")
            )
            click.echo(
                f"  #{p.get('id')} {p.get('simbolo'):<12} {side:<5} "
                f"qtd:{p.get('quantidade')} "
                f"entrada:{p.get('preco_medio')} "
                f"pnl:{pnl_str} "
                f"conta:{p.get('conta_id')}"
            )

    # Últimos sinais
    click.echo(
        click.style(
            f"\n[ÚLTIMOS {len(recent_signals)} SINAIS TRADINGVIEW RECEBIDOS]:",
            bold=True,
        )
    )
    for s in recent_signals:
        sym = s.get("symbol") or ""
        preview = s.get("payload_preview") or ""
        details = sym if sym else (preview[:30] + "..." if len(preview) > 30 else preview)
        click.echo(
            f"  #{s.get('id'):<5} "
            f"{s.get('received_at', '')[:19]} "
            f"{s.get('endpoint'):<12} "
            f"{details:<32} "
            f"{str(s.get('side') or '-'):<6} "
            f"tf:{str(s.get('timeframe') or '-')}"
        )

    # Últimos trades encerrados
    click.echo(
        click.style(
            f"\n[ÚLTIMOS {len(recent_trades)} TRADES FECHADOS (HISTÓRICO)]:",
            bold=True,
        )
    )
    for f in recent_trades:
        pnl = float(f.get("liquid_pnl") or 0.0)
        pnl_str = (
            click.style(f"+{pnl:.2f} USDT", fg="green")
            if pnl >= 0
            else click.style(f"{pnl:.2f} USDT", fg="red")
        )
        in_p = f"{float(f.get('preco_entrada') or 0):.4f}"
        out_p = f"{float(f.get('preco_saida') or 0):.4f}"
        click.echo(
            f"  #{f.get('id'):<5} "
            f"{f.get('data_hora_fechamento', '')[:19]} "
            f"{f.get('simbolo'):<12} "
            f"{str(f.get('side') or '-'):<5} "
            f"pnl:{pnl_str} "
            f"in:{in_p} out:{out_p} "
            f"conta:{f.get('conta_id')}"
        )

    click.echo(click.style("\n" + "═" * 70, fg="bright_cyan", bold=True))


@horistic.command("services")
@click.option(
    "--json", "as_json", is_flag=True, help="Emite o resultado dos serviços em JSON."
)
def services_cmd(as_json: bool):
    """Lista detalhadamente os serviços PM2 do Horistic."""
    services = _get_pm2_services()
    if as_json:
        click.echo(json.dumps(services, indent=2, ensure_ascii=False))
        return

    click.echo(
        click.style("═" * 70, fg="bright_cyan", bold=True)
    )
    click.echo(
        f"  HORISTIC PM2 SERVICES  —  {len(services)} processos gerenciados"
    )
    click.echo(
        click.style("═" * 70, fg="bright_cyan", bold=True)
    )

    if not services:
        click.secho("  ✗ Nenhum processo PM2 horistic ativo.", fg="red")
        return

    for s in services:
        if s["status"] == "online":
            badge = click.style("● ONLINE", fg="green", bold=True)
        elif s["is_cycle"]:
            badge = click.style("↻ CICLO ", fg="blue", bold=True)
        else:
            badge = click.style(f"✗ {s['status'].upper()}", fg="red", bold=True)

        click.echo(
            f"  id:{s['pm_id']:<2} {badge}  "
            f"{s['name']:<32} "
            f"pid:{str(s['pid'] or '-'):<6} "
            f"cpu:{s['cpu_pct']:>4.1f}% "
            f"mem:{s['mem_mb']:>5.1f}MB "
            f"rest:{s['restarts']:<5} "
            f"up:{s['uptime']}"
        )
    click.echo(click.style("═" * 70, fg="bright_cyan", bold=True))


@horistic.command("sites")
@click.option(
    "--json", "as_json", is_flag=True, help="Emite os probes em formato JSON."
)
def sites_cmd(as_json: bool):
    """Executa probes HTTPS nos subdomínios públicos (*.horistic.com)."""
    sites = _probe_sites()
    if as_json:
        click.echo(json.dumps(sites, indent=2, ensure_ascii=False))
        return

    click.echo(
        click.style("═" * 70, fg="bright_cyan", bold=True)
    )
    click.echo(f"  HORISTIC PUBLIC SITES PROBE  —  6 subdomínios verificados")
    click.echo(
        click.style("═" * 70, fg="bright_cyan", bold=True)
    )

    for s in sites:
        if s["healthy"]:
            badge = click.style(f"✓ HTTP {s['status_code']}", fg="green", bold=True)
        else:
            badge = click.style(
                f"✗ HTTP {s['status_code'] or 'ERR'}", fg="red", bold=True
            )
        click.echo(
            f"  {badge}  {s['label']:<28} {s['latency_ms']:>6.1f} ms  {s['url']}"
        )
    click.echo(click.style("═" * 70, fg="bright_cyan", bold=True))


@horistic.command("admin", context_settings=dict(ignore_unknown_options=True))
@click.argument("admin_args", nargs=-1, type=click.UNPROCESSED)
def admin_cmd(admin_args):
    """Wrapper direto para o script canônico scripts/horistic-sites-admin.sh.

    Exemplos:
        omni horistic admin status
        omni horistic admin diff
        omni horistic admin test-webhooks
        omni horistic admin logs webhook
    """
    if not SITES_ADMIN_SCRIPT.exists():
        click.secho(
            f"✗ Script de administração do Horistic não encontrado em: {SITES_ADMIN_SCRIPT}",
            fg="red",
            bold=True,
        )
        sys.exit(1)

    cmd = ["bash", str(SITES_ADMIN_SCRIPT)] + list(admin_args)
    proc = subprocess.run(cmd)
    sys.exit(proc.returncode)
