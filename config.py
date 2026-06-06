from __future__ import annotations

import os
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


DEFAULT_SEARCH_TERMS = [
    "roteador mesh usado",
    "roteador mesh com defeito",
    "roteador wifi 6 usado",
    "roteador gamer usado",
    "kit roteador mesh",
    "switch gigabit usado",
    "access point usado",
    "controle ps4 com defeito",
    "controle ps5 drift",
    "controle xbox com defeito",
    "joycon com defeito",
    "controle sem fio usado",
    "mini pc usado",
    "thin client usado",
    "dell optiplex usado",
    "lenovo thinkcentre usado",
    "hp prodesk usado",
    "notebook quebrado",
    "notebook não liga",
    "notebook sem hd",
    "notebook tela quebrada",
    "carcaça notebook",
    "memoria notebook ddr4",
    "fonte notebook original",
    "memoria ram ddr4 usada",
    "kit memoria ram",
    "placa mae com defeito",
    "processador usado",
    "cooler gamer usado",
    "ssd usado lote",
    "ssd com defeito",
    "hd externo com defeito",
    "hd notebook lote",
    "celular tela quebrada",
    "xiaomi tela quebrada",
    "iphone tela quebrada",
    "celular para retirada de peças",
    "webcam logitech usada",
    "fone gamer com defeito",
    "teclado mecanico com defeito",
    "mouse gamer com defeito",
    "lote informatica",
    "lote eletronicos usados",
    "sucata informatica",
    "retirada peças informatica",
]


POSITIVE_SIGNALS = [
    "funcionando",
    "só falta",
    "so falta",
    "sem hd",
    "sem ssd",
    "bateria ruim",
    "tela quebrada",
    "não testado",
    "nao testado",
    "lote",
]


NEGATIVE_SIGNALS = [
    "não liga",
    "nao liga",
    "curto",
    "molhado",
    "oxidado",
    "oxidada",
    "sem imagem",
    "mexido",
    "tentaram consertar",
]


CRITICAL_RISK_SIGNALS = [
    "curto",
    "molhado",
    "oxidado",
    "oxidada",
    "sem imagem",
    "tentaram consertar",
    "bga",
    "gpu sem vídeo",
    "gpu sem video",
    "placa mãe",
    "placa mae",
]


REPAIR_LEVEL_RULES = {
    "EASY": [
        "bateria",
        "cabo",
        "fonte",
        "reset",
        "configuração",
        "configuracao",
        "limpeza",
        "drift",
        "analógico",
        "analogico",
        "ssd",
        "ram",
        "sem hd",
        "sem ssd",
    ],
    "MEDIUM": [
        "tela quebrada",
        "usb",
        "conector",
        "solda",
        "abrir notebook",
        "carcaça",
        "carcaca",
    ],
    "HARD": [
        "bga",
        "oxidado",
        "oxidada",
        "curto",
        "placa mãe",
        "placa mae",
        "sem imagem",
        "gpu",
    ],
}


QUERY_FAMILY_RULES = {
    "networking": ["roteador", "switch", "access point", "mesh", "wifi 6"],
    "controllers": ["controle", "joycon", "xbox", "ps4", "ps5", "sem fio"],
    "mini_pc": ["mini pc", "thin client", "optiplex", "thinkcentre", "prodesk"],
    "notebook_parts": ["notebook", "carcaça", "carcaca", "fonte notebook", "memoria notebook"],
    "pc_components": ["memoria ram", "placa mae", "placa mãe", "processador", "cooler"],
    "storage": ["ssd", "hd externo", "hd notebook"],
    "phones": ["celular", "xiaomi", "iphone"],
    "accessories": ["webcam", "fone", "teclado", "mouse"],
    "lots": ["lote", "sucata", "retirada peças", "retirada pecas"],
}


FAMILY_DAYS_TO_SELL = {
    "networking": 10,
    "controllers": 9,
    "mini_pc": 21,
    "notebook_parts": 24,
    "pc_components": 12,
    "storage": 11,
    "phones": 18,
    "accessories": 13,
    "lots": 30,
    "generic": 20,
}


@dataclass(slots=True)
class Settings:
    base_dir: Path
    db_path: Path
    output_dir: Path
    request_timeout: int = 15
    results_per_term: int = 30
    ml_fee_percent: float = 0.16
    shipping_fallback: float = 25.0
    initial_bankroll: float = 500.0
    preferred_max_purchase_price: float = 250.0
    preferred_max_total_investment: float = 300.0
    absolute_max_purchase_price: float = 400.0
    max_capital_share_per_item: float = 0.60
    preferred_min_roi_percent: float = 30.0
    preferred_min_net_profit: float = 40.0
    max_repair_cost_ratio: float = 1.0
    search_terms: list[str] = field(default_factory=lambda: DEFAULT_SEARCH_TERMS.copy())
    positive_signals: list[str] = field(default_factory=lambda: POSITIVE_SIGNALS.copy())
    negative_signals: list[str] = field(default_factory=lambda: NEGATIVE_SIGNALS.copy())
    critical_risk_signals: list[str] = field(default_factory=lambda: CRITICAL_RISK_SIGNALS.copy())
    repair_level_rules: dict[str, list[str]] = field(default_factory=lambda: {key: value.copy() for key, value in REPAIR_LEVEL_RULES.items()})
    query_family_rules: dict[str, list[str]] = field(default_factory=lambda: {key: value.copy() for key, value in QUERY_FAMILY_RULES.items()})
    family_days_to_sell: dict[str, int] = field(default_factory=lambda: FAMILY_DAYS_TO_SELL.copy())
    repair_cost_rules: dict[str, float] = field(
        default_factory=lambda: {
            "roteador": 20.0,
            "switch": 15.0,
            "access point": 20.0,
            "controle ps4": 35.0,
            "controle ps5": 45.0,
            "controle xbox": 45.0,
            "joycon": 35.0,
            "drift": 35.0,
            "mini pc": 30.0,
            "thin client": 20.0,
            "optiplex": 40.0,
            "thinkcentre": 40.0,
            "prodesk": 40.0,
            "sem hd": 25.0,
            "sem ssd": 25.0,
            "fonte notebook": 35.0,
            "carcaça": 70.0,
            "carcaca": 70.0,
            "tela quebrada": 160.0,
            "ssd": 10.0,
            "ram": 10.0,
            "hd externo": 50.0,
            "placa mãe": 180.0,
            "placa mae": 180.0,
            "celular": 60.0,
            "webcam": 15.0,
            "fone": 25.0,
            "teclado": 30.0,
            "mouse": 20.0,
            "lote": 40.0,
            "sucata": 220.0,
            "retirada peças": 80.0,
            "retirada pecas": 80.0,
            "não liga": 120.0,
            "nao liga": 120.0,
            "oxidado": 220.0,
            "oxidada": 220.0,
            "curto": 250.0,
            "sem imagem": 180.0,
        }
    )
    meli_app_id: str = ""
    meli_client_secret: str = ""
    meli_redirect_uri: str = ""
    meli_access_token: str = ""
    meli_refresh_token: str = ""


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def normalize_portuguese_text(value: str | None) -> str:
    if not value:
        return ""
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(char for char in normalized if not unicodedata.combining(char)).casefold()


def load_settings() -> Settings:
    base_dir = Path(__file__).resolve().parent
    load_dotenv(base_dir / ".env")

    db_path = base_dir / os.getenv("APP_DB_PATH", "data/opportunities.db")
    output_dir = base_dir / "outputs"

    search_terms_raw = os.getenv("APP_SEARCH_TERMS", "")
    search_terms = DEFAULT_SEARCH_TERMS.copy()
    if search_terms_raw.strip():
        search_terms = [term.strip() for term in search_terms_raw.split(";") if term.strip()]

    settings = Settings(
        base_dir=base_dir,
        db_path=db_path,
        output_dir=output_dir,
        request_timeout=_int_env("APP_REQUEST_TIMEOUT", 15),
        results_per_term=_int_env("APP_RESULTS_PER_TERM", 30),
        ml_fee_percent=_float_env("APP_ML_FEE_PERCENT", 0.16),
        shipping_fallback=_float_env("APP_SHIPPING_FALLBACK", 25.0),
        initial_bankroll=_float_env("APP_INITIAL_BANKROLL", 500.0),
        preferred_max_purchase_price=_float_env("APP_PREFERRED_MAX_PURCHASE_PRICE", 250.0),
        preferred_max_total_investment=_float_env("APP_PREFERRED_MAX_TOTAL_INVESTMENT", 300.0),
        absolute_max_purchase_price=_float_env("APP_ABSOLUTE_MAX_PURCHASE_PRICE", 400.0),
        max_capital_share_per_item=_float_env("APP_MAX_CAPITAL_SHARE_PER_ITEM", 0.60),
        preferred_min_roi_percent=_float_env("APP_PREFERRED_MIN_ROI_PERCENT", 30.0),
        preferred_min_net_profit=_float_env("APP_PREFERRED_MIN_NET_PROFIT", 40.0),
        max_repair_cost_ratio=_float_env("APP_MAX_REPAIR_COST_RATIO", 1.0),
        search_terms=search_terms,
        meli_app_id=os.getenv("MELI_APP_ID", ""),
        meli_client_secret=os.getenv("MELI_CLIENT_SECRET", ""),
        meli_redirect_uri=os.getenv("MELI_REDIRECT_URI", ""),
        meli_access_token=os.getenv("MELI_ACCESS_TOKEN", ""),
        meli_refresh_token=os.getenv("MELI_REFRESH_TOKEN", ""),
    )

    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    return settings
