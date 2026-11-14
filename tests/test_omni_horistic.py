"""Unit and integration tests for omni horistic CLI module."""

from __future__ import annotations

import json
from unittest.mock import patch
import pytest
from click.testing import CliRunner

from omni.cli import cli
from omni.horistic import _check_tcp_port, _load_horistic_db_env


@pytest.fixture
def runner():
    return CliRunner()


def test_horistic_help(runner):
    """Valida se o comando 'omni horistic --help' lista todos os subcomandos."""
    res = runner.invoke(cli, ["horistic", "--help"])
    assert res.exit_code == 0
    assert "status" in res.output
    assert "db" in res.output
    assert "services" in res.output
    assert "sites" in res.output
    assert "admin" in res.output


def test_srv_horistic_alias(runner):
    """Valida se 'omni srv horistic --help' funciona como subgrupo de srv."""
    res = runner.invoke(cli, ["srv", "horistic", "--help"])
    assert res.exit_code == 0
    assert "status" in res.output
    assert "db" in res.output


def test_horistic_status_quick(runner):
    """Testa execução rápida de status (-q) sem probes externos de sites."""
    res = runner.invoke(cli, ["horistic", "status", "-q"])
    assert res.exit_code == 0
    assert "HORISTIC SYSTEM STATUS" in res.output
    assert "SERVIÇOS PM2" in res.output
    assert "BANCO DE DADOS POSTGRESQL" in res.output
    assert "PORTAS LOCAIS & TÚNEL OCI DRG" in res.output


def test_horistic_status_json(runner):
    """Testa se 'omni horistic status --json' retorna payload JSON válido."""
    res = runner.invoke(cli, ["horistic", "status", "-q", "--json"])
    assert res.exit_code == 0
    data = json.loads(res.output)
    assert "global_status" in data
    assert data["global_status"] in ("HEALTHY", "DEGRADED", "CRITICAL")
    assert "services" in data
    assert isinstance(data["services"], list)
    assert "database" in data
    assert data["database"].get("connected") is True
    assert data["database"].get("database") == "horistic"
    assert "ports" in data
    assert "drg_tunnel" in data


def test_horistic_db_json(runner):
    """Testa se 'omni horistic db --json' retorna detalhes do banco."""
    res = runner.invoke(cli, ["horistic", "db", "--json", "--signals", "3", "--trades", "3"])
    assert res.exit_code == 0
    data = json.loads(res.output)
    assert "summary" in data
    assert data["summary"]["connected"] is True
    assert "open_positions" in data
    assert "recent_signals" in data
    assert "recent_closed_trades" in data


def test_horistic_services_json(runner):
    """Testa se 'omni horistic services --json' lista processos PM2."""
    res = runner.invoke(cli, ["horistic", "services", "--json"])
    assert res.exit_code == 0
    services = json.loads(res.output)
    assert isinstance(services, list)
    assert len(services) > 0
    names = [s["name"] for s in services]
    assert "horistic-api" in names
    assert "horistic-web" in names


def test_check_tcp_port_loopback():
    """Valida função _check_tcp_port contra porta local conhecida."""
    res = _check_tcp_port("127.0.0.1", 8745, timeout=1.0)
    assert res["open"] is True
    assert res["latency_ms"] >= 0


def test_load_horistic_db_env():
    """Valida carregamento de configurações de banco."""
    env = _load_horistic_db_env()
    assert env["PGHOST"] == "127.0.0.1"
    assert env["PGPORT"] == "8745"
    assert env["PGDATABASE"] == "horistic"
    assert "PGPASSWORD" in env
