from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(os.environ.get("SOLANA_BOT_CONFIG", ROOT / "config.yaml"))


def _load_yaml() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"config.yaml must be a mapping: {CONFIG_PATH}")
    return data


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    jupiter_api_key: str = ""
    solana_wallet_address: str = ""
    evm_recipient_address: str = ""
    log_level: str = "INFO"
    data_dir: Path = Field(default_factory=lambda: ROOT / "data")

    min_edge_pct: float | None = None
    quote_sol: float | None = None
    scan_interval_sec: int | None = None

    yaml_cfg: dict[str, Any] = Field(default_factory=_load_yaml)

    def v(self, key: str, default: Any = None) -> Any:
        env_key = key.upper()
        if env_key in os.environ and os.environ[env_key] != "":
            raw = os.environ[env_key]
            if isinstance(default, bool):
                return raw.lower() in {"1", "true", "yes", "on"}
            if isinstance(default, int) and not isinstance(default, bool):
                return int(raw)
            if isinstance(default, float):
                return float(raw)
            return raw
        dumped = self.model_dump()
        field_val = dumped.get(key, None)
        if key != "yaml_cfg" and field_val not in (None, ""):
            return field_val
        return self.yaml_cfg.get(key, default)

    @property
    def min_edge(self) -> float:
        return float(self.v("min_edge_pct", 20.0)) / 100.0

    @property
    def quote_sol_amount(self) -> float:
        return float(self.v("quote_sol", 1.0))

    @property
    def interval(self) -> int:
        return int(self.v("scan_interval_sec", 60))

    @property
    def cooldown(self) -> int:
        return int(self.v("alert_cooldown_sec", 21600))

    @property
    def edge_improve_pp(self) -> float:
        return float(self.v("edge_improve_pp", 15.0))

    @property
    def candidate_confirmations(self) -> int:
        return max(2, int(self.v("candidate_confirmations", 2)))

    @property
    def candidate_max_age(self) -> int:
        return max(self.interval, int(self.v("candidate_max_age_sec", 180)))

    @property
    def confirmation_delay(self) -> float:
        return max(0.0, float(self.v("confirmation_delay_sec", 5)))

    @property
    def bridge_quotes_enabled(self) -> bool:
        """Only quote routes for the operator's actual public addresses."""
        return bool(self.solana_wallet_address and self.evm_recipient_address)

    @property
    def top_n(self) -> int:
        return int(self.v("top_n", 5))

    @property
    def min_top5_liquidity_usd(self) -> float:
        return float(self.v("min_top5_liquidity_usd", 2_000_000))

    @property
    def min_quote_liquidity_usd(self) -> float:
        return float(self.v("min_quote_liquidity_usd", 50_000))

    @property
    def min_pool_tvl_usd(self) -> float:
        return float(self.v("min_pool_tvl_usd", 10_000))

    @property
    def min_out_usd(self) -> float:
        return float(self.v("min_out_usd", 40.0))

    @property
    def jupiter_base(self) -> str:
        return str(self.v("jupiter_base", "https://lite-api.jup.ag")).rstrip("/")

    @property
    def coingecko_base(self) -> str:
        return str(self.v("coingecko_base", "https://api.coingecko.com/api/v3")).rstrip("/")

    @property
    def allbridge_base(self) -> str:
        return str(self.v("allbridge_base", "https://core.api.allbridgecoreapi.net")).rstrip("/")

    @property
    def mayan_base(self) -> str:
        return str(self.v("mayan_base", "https://price-api.mayan.finance")).rstrip("/")

    @property
    def debridge_base(self) -> str:
        return str(self.v("debridge_base", "https://dln.debridge.finance")).rstrip("/")

    @property
    def lifi_base(self) -> str:
        return str(self.v("lifi_base", "https://li.quest")).rstrip("/")

    @property
    def mayan_sdk_version(self) -> str:
        return str(self.v("mayan_sdk_version", "16_0_0"))

    @property
    def bridge_chains(self) -> list[str]:
        chains = self.v("bridge_chains", ["ethereum", "base", "arbitrum", "bsc"])
        return list(chains)

    @property
    def startup_alert(self) -> bool:
        return bool(self.v("startup_alert", True))

    @property
    def heartbeat_hour(self) -> int:
        return int(self.v("heartbeat_hour", 21))

    @property
    def timezone(self) -> str:
        return str(self.v("timezone", "Europe/Kyiv"))

    @property
    def state_path(self) -> Path:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return self.data_dir / "alert_state.json"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
