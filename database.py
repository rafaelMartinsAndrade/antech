from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    @contextmanager
    def connect(self) -> Iterable[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS search_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    status TEXT NOT NULL,
                    query_count INTEGER NOT NULL,
                    notes TEXT
                );

                CREATE TABLE IF NOT EXISTS raw_listings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    provider TEXT NOT NULL,
                    search_term TEXT NOT NULL,
                    listing_id TEXT,
                    payload_json TEXT NOT NULL,
                    fetched_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES search_runs (id)
                );

                CREATE TABLE IF NOT EXISTS normalized_listings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    provider TEXT NOT NULL,
                    search_term TEXT NOT NULL,
                    listing_id TEXT,
                    title TEXT,
                    price REAL,
                    condition TEXT,
                    permalink TEXT,
                    seller_name TEXT,
                    seller_reputation TEXT,
                    shipping_free INTEGER,
                    city TEXT,
                    state TEXT,
                    sold_quantity INTEGER,
                    thumbnail TEXT,
                    match_quality REAL,
                    query_family TEXT,
                    catalog_fallback_used INTEGER,
                    risk_flags TEXT,
                    repair_flags TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES search_runs (id)
                );

                CREATE TABLE IF NOT EXISTS analysis_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    provider TEXT NOT NULL,
                    search_term TEXT NOT NULL,
                    listing_id TEXT,
                    preco_compra REAL,
                    preco_medio_grupo REAL,
                    preco_revenda_estimado REAL,
                    custo_reparo_estimado REAL,
                    taxa_marketplace REAL,
                    custo_frete_estimado REAL,
                    lucro_bruto REAL,
                    lucro_liquido REAL,
                    roi_percentual REAL,
                    investimento_total REAL,
                    liquidity_score REAL,
                    discount_score REAL,
                    repair_easy_score REAL,
                    low_capital_score REAL,
                    final_score REAL,
                    repair_level TEXT,
                    estimated_days_to_sell INTEGER,
                    required_skill TEXT,
                    failure_reason_detected TEXT,
                    negotiation_target_price REAL,
                    max_safe_purchase_price REAL,
                    confidence_score REAL,
                    decision_bucket TEXT,
                    decision_reason TEXT,
                    rank_position INTEGER,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES search_runs (id)
                );
                """
            )
            self._ensure_column(conn, "normalized_listings", "match_quality", "REAL")
            self._ensure_column(conn, "normalized_listings", "query_family", "TEXT")
            self._ensure_column(conn, "normalized_listings", "catalog_fallback_used", "INTEGER")
            self._ensure_column(conn, "analysis_results", "repair_easy_score", "REAL")
            self._ensure_column(conn, "analysis_results", "low_capital_score", "REAL")
            self._ensure_column(conn, "analysis_results", "repair_level", "TEXT")
            self._ensure_column(conn, "analysis_results", "estimated_days_to_sell", "INTEGER")
            self._ensure_column(conn, "analysis_results", "required_skill", "TEXT")
            self._ensure_column(conn, "analysis_results", "failure_reason_detected", "TEXT")
            self._ensure_column(conn, "analysis_results", "negotiation_target_price", "REAL")
            self._ensure_column(conn, "analysis_results", "max_safe_purchase_price", "REAL")
            self._ensure_column(conn, "analysis_results", "confidence_score", "REAL")
            self._ensure_column(conn, "analysis_results", "decision_bucket", "TEXT")
            self._ensure_column(conn, "analysis_results", "decision_reason", "TEXT")

    def _ensure_column(self, conn: sqlite3.Connection, table_name: str, column_name: str, column_type: str) -> None:
        existing_columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table_name})")}
        if column_name not in existing_columns:
            conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")

    def create_search_run(self, provider: str, query_count: int) -> int:
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO search_runs (provider, started_at, status, query_count, notes)
                VALUES (?, ?, ?, ?, ?)
                """,
                (provider, utc_now_iso(), "running", query_count, ""),
            )
            return int(cursor.lastrowid)

    def finish_search_run(self, run_id: int, status: str, notes: str = "") -> None:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE search_runs
                SET finished_at = ?, status = ?, notes = ?
                WHERE id = ?
                """,
                (utc_now_iso(), status, notes, run_id),
            )

    def insert_raw_listing(self, run_id: int, provider: str, search_term: str, listing_id: str | None, payload_json: str) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO raw_listings (run_id, provider, search_term, listing_id, payload_json, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (run_id, provider, search_term, listing_id, payload_json, utc_now_iso()),
            )

    def insert_normalized_listing(self, run_id: int, row: dict) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO normalized_listings (
                    run_id, provider, search_term, listing_id, title, price, condition, permalink,
                    seller_name, seller_reputation, shipping_free, city, state, sold_quantity,
                    thumbnail, match_quality, query_family, catalog_fallback_used, risk_flags, repair_flags, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    row["provider"],
                    row["search_term"],
                    row["listing_id"],
                    row["title"],
                    row["price"],
                    row["condition"],
                    row["permalink"],
                    row["seller_name"],
                    row["seller_reputation"],
                    int(bool(row["shipping_free"])),
                    row["city"],
                    row["state"],
                    row["sold_quantity"],
                    row["thumbnail"],
                    row.get("match_quality"),
                    row.get("query_family"),
                    int(bool(row.get("catalog_fallback_used"))),
                    row.get("risk_flags", ""),
                    row.get("repair_flags", ""),
                    utc_now_iso(),
                ),
            )

    def insert_analysis_results(self, run_id: int, rows: list[dict]) -> None:
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO analysis_results (
                    run_id, provider, search_term, listing_id, preco_compra, preco_medio_grupo,
                    preco_revenda_estimado, custo_reparo_estimado, taxa_marketplace,
                    custo_frete_estimado, lucro_bruto, lucro_liquido, roi_percentual,
                    investimento_total, liquidity_score, discount_score, repair_easy_score,
                    low_capital_score, final_score, repair_level, estimated_days_to_sell,
                    required_skill, failure_reason_detected, negotiation_target_price,
                    max_safe_purchase_price, confidence_score, decision_bucket, decision_reason,
                    rank_position, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run_id,
                        row["provider"],
                        row["search_term"],
                        row["listing_id"],
                        row["preco_compra"],
                        row["preco_medio_grupo"],
                        row["preco_revenda_estimado"],
                        row["custo_reparo_estimado"],
                        row["taxa_marketplace"],
                        row["custo_frete_estimado"],
                        row["lucro_bruto"],
                        row["lucro_liquido"],
                        row["roi_percentual"],
                        row["investimento_total"],
                        row["liquidity_score"],
                        row["discount_score"],
                        row["repair_easy_score"],
                        row["low_capital_score"],
                        row["final_score"],
                        row["repair_level"],
                        row["estimated_days_to_sell"],
                        row["required_skill"],
                        row["failure_reason_detected"],
                        row["negotiation_target_price"],
                        row["max_safe_purchase_price"],
                        row["confidence_score"],
                        row["decision_bucket"],
                        row["decision_reason"],
                        row["rank_position"],
                        utc_now_iso(),
                    )
                    for row in rows
                ],
            )
