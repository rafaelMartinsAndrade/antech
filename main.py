from __future__ import annotations

import json
from datetime import datetime

import requests

from analyzer import analyze_listings
from config import load_settings
from database import Database
from providers.mercado_livre import MercadoLivreProvider


def export_results(analysis: dict, output_path: str) -> int:
    export_columns = [
        "provider",
        "search_term",
        "title",
        "preco_compra",
        "preco_medio_grupo",
        "preco_revenda_estimado",
        "custo_reparo_estimado",
        "taxa_marketplace",
        "custo_frete_estimado",
        "lucro_bruto",
        "lucro_liquido",
        "roi_percentual",
        "investimento_total",
        "liquidity_score",
        "discount_score",
        "repair_easy_score",
        "low_capital_score",
        "final_score",
        "repair_level",
        "estimated_days_to_sell",
        "required_skill",
        "failure_reason_detected",
        "negotiation_target_price",
        "max_safe_purchase_price",
        "confidence_score",
        "decision_bucket",
        "decision_reason",
        "permalink",
    ]
    grouped = {"compraria": [], "negociaria": [], "evitaria": []}
    for bucket in grouped:
        grouped[bucket] = [
            {column: row.get(column) for column in export_columns}
            for row in analysis["grouped_results"][bucket]
            if row.get("preco_compra") is not None and row.get("permalink")
        ]

    payload = {
        "generated_at": datetime.now().isoformat(),
        "provider": "mercado_livre",
        "budget_profile": analysis["budget_profile"],
        "summary": analysis["summary"],
        "results": grouped,
    }
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    return sum(len(items) for items in grouped.values())


def main() -> None:
    settings = load_settings()
    database = Database(settings.db_path)
    database.initialize()
    provider = MercadoLivreProvider(
        timeout=settings.request_timeout,
        access_token=settings.meli_access_token,
    )

    warnings: list[str] = []
    normalized_rows: list[dict] = []

    run_id = database.create_search_run(provider.name, len(settings.search_terms))
    print(f"[start] provider={provider.name} terms={len(settings.search_terms)}")

    try:
        for term in settings.search_terms:
            print(f"[query] term={term}")
            try:
                results = provider.search_products(term, settings.results_per_term)
            except requests.HTTPError as exc:
                status_code = exc.response.status_code if exc.response is not None else "unknown"
                warning = f"query failed for term '{term}': HTTP {status_code}"
                warnings.append(warning)
                print(f"[warn] {warning}")
                continue
            except requests.RequestException as exc:
                warning = f"query failed for term '{term}': {exc}"
                warnings.append(warning)
                print(f"[warn] {warning}")
                continue

            print(f"[fetched] term={term} count={len(results)}")

            for raw_item in results:
                database.insert_raw_listing(
                    run_id=run_id,
                    provider=provider.name,
                    search_term=term,
                    listing_id=raw_item.get("id"),
                    payload_json=json.dumps(raw_item, ensure_ascii=False),
                )
                normalized = provider.normalize_product(raw_item, term)
                normalized["risk_flags"] = ""
                normalized["repair_flags"] = ""
                database.insert_normalized_listing(run_id, normalized)
                normalized_rows.append(normalized)

        print(f"[normalized] count={len(normalized_rows)}")
        analysis = analyze_listings(normalized_rows, settings)
        analyzed_rows = analysis["all_results"]
        database.insert_analysis_results(run_id, analyzed_rows)
        print(f"[analyzed] count={len(analyzed_rows)}")
        print(
            "[buckets] "
            f"compraria={analysis['summary']['bucket_counts'].get('compraria', 0)} "
            f"negociaria={analysis['summary']['bucket_counts'].get('negociaria', 0)} "
            f"evitaria={analysis['summary']['bucket_counts'].get('evitaria', 0)}"
        )

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = settings.output_dir / f"opportunities_{timestamp}.json"
        exported_count = export_results(analysis, str(output_path))
        print(f"[json] path={output_path} rows={exported_count}")

        status = "completed"
        notes = "; ".join(warnings[:10])
    except Exception as exc:
        status = "failed"
        notes = str(exc)
        raise
    finally:
        database.finish_search_run(run_id, status=status, notes=notes)
        print(f"[warn-count] total={len(warnings)}")


if __name__ == "__main__":
    main()
