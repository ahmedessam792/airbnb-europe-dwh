"""Central configuration loader.

Reads config/config.yaml (pipeline settings) and .env (credentials).
Every module gets its settings from here — no hardcoded paths or thresholds.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"


@lru_cache(maxsize=1)
def load_config() -> dict:
    load_dotenv(PROJECT_ROOT / ".env")
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def path(key: str) -> Path:
    """Resolve a paths.* entry from config.yaml to an absolute Path."""
    return PROJECT_ROOT / load_config()["paths"][key]


def sqlserver_conn_str() -> str:
    """ODBC connection string from .env; Windows auth by default."""
    server = os.getenv("SQLSERVER_SERVER", r"localhost\SQLEXPRESS")
    database = os.getenv("SQLSERVER_DATABASE", "AirbnbEuropeDWH")
    driver = os.getenv("SQLSERVER_DRIVER", "ODBC Driver 18 for SQL Server")
    trust_cert = os.getenv("SQLSERVER_TRUST_CERT", "yes")
    parts = [f"DRIVER={{{driver}}}", f"SERVER={server}", f"DATABASE={database}"]
    if os.getenv("SQLSERVER_TRUSTED_CONNECTION", "yes").lower() in ("yes", "true", "1"):
        parts.append("Trusted_Connection=yes")
    else:
        parts.append(f"UID={os.getenv('SQLSERVER_UID', '')}")
        parts.append(f"PWD={os.getenv('SQLSERVER_PWD', '')}")
    parts.append(f"TrustServerCertificate={trust_cert}")
    return ";".join(parts)
