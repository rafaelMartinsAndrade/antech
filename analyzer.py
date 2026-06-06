from __future__ import annotations

from collections import Counter
from statistics import median

import pandas as pd

from config import Settings, normalize_portuguese_text


def clamp(value: float, min_value: float = 0.0, max_value: float = 1.0) -> float:
    return max(min_value, min(value, max_value))


def detect_keywords(text: str, keywords: list[str]) -> list[str]:
    normalized_text = normalize_portuguese_text(text)
    return [keyword for keyword in keywords if normalize_portuguese_text(keyword) in normalized_text]


def estimate_repair_cost(title: str, search_term: str, settings: Settings) -> tuple[float, list[str]]:
    text = f"{normalize_portuguese_text(search_term)} {normalize_portuguese_text(title)}"
    matched: list[str] = []
    cost = 0.0
    for keyword, value in settings.repair_cost_rules.items():
        if normalize_portuguese_text(keyword) in text:
            matched.append(keyword)
            cost = max(cost, value)
    return cost, matched


def detect_query_family(search_term: str, settings: Settings) -> str:
    normalized_term = normalize_portuguese_text(search_term)
    for family, markers in settings.query_family_rules.items():
        if any(normalize_portuguese_text(marker) in normalized_term for marker in markers):
            return family
    return "generic"


def detect_repair_level(text: str, family: str, settings: Settings) -> str:
    normalized_text = normalize_portuguese_text(text)
    for level in ("HARD", "MEDIUM", "EASY"):
        if any(normalize_portuguese_text(marker) in normalized_text for marker in settings.repair_level_rules[level]):
            return level
    default_by_family = {
        "networking": "EASY",
        "controllers": "EASY",
        "storage": "EASY",
        "accessories": "EASY",
        "pc_components": "EASY",
        "mini_pc": "MEDIUM",
        "notebook_parts": "MEDIUM",
        "phones": "MEDIUM",
        "lots": "HARD",
    }
    return default_by_family.get(family, "MEDIUM")


def map_required_skill(repair_level: str, text: str) -> str:
    normalized = normalize_portuguese_text(text)
    if "drift" in normalized or "analogico" in normalized:
        return "replace analog stick"
    if "sem hd" in normalized or "sem ssd" in normalized or "ram" in normalized:
        return "swap SSD/RAM"
    if "reset" in normalized or "configuracao" in normalized or "roteador" in normalized:
        return "cleaning and reset"
    if "tela quebrada" in normalized:
        return "screen replacement"
    if repair_level == "HARD":
        return "board-level diagnosis"
    if repair_level == "EASY":
        return "basic replacement and testing"
    return "careful disassembly and repair"


def determine_failure_reason(critical_hits: list[str], negative_hits: list[str], repair_flags: list[str]) -> str:
    if critical_hits:
        return critical_hits[0]
    if negative_hits:
        return negative_hits[0]
    if repair_flags:
        return repair_flags[0]
    return "unknown defect"


def estimate_resale_price(row: pd.Series, group_median: float, negative_hits: list[str], positive_hits: list[str]) -> float:
    estimated = group_median
    normalized_title = normalize_portuguese_text(row.get("title"))
    condition = normalize_portuguese_text(row.get("condition"))

    if negative_hits:
        estimated *= 0.87
    if "tela quebrada" in normalized_title or "nao liga" in normalized_title:
        estimated *= 0.90
    if positive_hits:
        estimated *= 1.02
    if condition == "used" and "com defeito" not in normalized_title:
        estimated *= 1.03

    return max(0.0, round(estimated, 2))


def compute_liquidity_score(sold_quantity: int | float | None, family: str) -> float:
    if sold_quantity is None:
        defaults = {
            "networking": 0.55,
            "controllers": 0.60,
            "mini_pc": 0.35,
            "notebook_parts": 0.25,
            "pc_components": 0.50,
            "storage": 0.55,
            "phones": 0.40,
            "accessories": 0.50,
            "lots": 0.20,
            "generic": 0.30,
        }
        return defaults.get(family, 0.30)
    return clamp(float(sold_quantity) / 40.0)


def estimate_days_to_sell(sold_quantity: int | float | None, family: str, settings: Settings) -> int:
    base_days = settings.family_days_to_sell.get(family, settings.family_days_to_sell["generic"])
    if sold_quantity is None:
        return base_days
    quantity = max(float(sold_quantity), 0.0)
    if quantity >= 30:
        return max(4, int(base_days * 0.45))
    if quantity >= 15:
        return max(6, int(base_days * 0.65))
    if quantity >= 5:
        return max(8, int(base_days * 0.85))
    return int(base_days * 1.15)


def compute_discount_score(price: float, group_median: float) -> float:
    if price <= 0 or group_median <= 0:
        return 0.0
    return clamp((group_median - price) / group_median)


def compute_roi_score(roi_percentual: float) -> float:
    return clamp(roi_percentual / 60.0)


def compute_low_capital_score(preco_compra: float, investimento_total: float, settings: Settings) -> float:
    score = 1.0
    if preco_compra > settings.preferred_max_purchase_price:
        score -= 0.35
    if investimento_total > settings.preferred_max_total_investment:
        score -= 0.35
    score -= clamp((investimento_total / max(settings.initial_bankroll, 1.0)) - 0.20) * 0.5
    return clamp(score)


def compute_repair_easy_score(repair_level: str, positive_hits: list[str], negative_hits: list[str]) -> float:
    base = {"EASY": 0.95, "MEDIUM": 0.60, "HARD": 0.10}[repair_level]
    base += min(len(positive_hits) * 0.04, 0.12)
    base -= min(len(negative_hits) * 0.06, 0.18)
    return clamp(base)


def compute_confidence_score(
    row: pd.Series,
    positive_hits: list[str],
    negative_hits: list[str],
    critical_hits: list[str],
    family: str,
) -> float:
    score = 0.55
    score += float(row.get("match_quality", 0.45)) * 0.25
    if row.get("sold_quantity") is not None:
        score += 0.10
    if row.get("seller_reputation"):
        score += 0.05
    if positive_hits:
        score += 0.05
    if negative_hits:
        score -= 0.08
    if critical_hits:
        score -= 0.22
    if bool(row.get("catalog_fallback_used")) and family in {"notebook_parts", "phones", "lots"}:
        score -= 0.10
    return clamp(score)


def compute_max_safe_purchase_price(
    estimated_resale: float,
    repair_cost: float,
    marketplace_fee: float,
    shipping_cost: float,
    settings: Settings,
) -> float:
    roi_target = settings.preferred_min_roi_percent / 100.0
    profit_target = settings.preferred_min_net_profit
    max_by_profit = estimated_resale - repair_cost - marketplace_fee - shipping_cost - profit_target
    max_by_roi = (
        estimated_resale - repair_cost - marketplace_fee - shipping_cost - (roi_target * repair_cost)
    ) / (1.0 + roi_target)
    return round(max(min(max_by_profit, max_by_roi, settings.absolute_max_purchase_price), 0.0), 2)


def compute_negotiation_target_price(max_safe_purchase_price: float, current_price: float) -> float:
    if max_safe_purchase_price <= 0:
        return 0.0
    return round(min(max_safe_purchase_price, current_price), 2)


def hard_budget_failures(preco_compra: float, investimento_total: float, repair_cost: float, settings: Settings) -> list[str]:
    failures: list[str] = []
    if preco_compra > settings.absolute_max_purchase_price:
        failures.append("price above absolute budget")
    if investimento_total > settings.initial_bankroll * settings.max_capital_share_per_item:
        failures.append("consumes too much capital")
    if repair_cost > preco_compra * settings.max_repair_cost_ratio:
        failures.append("repair cost too high")
    return failures


def classify_bucket(item: dict, settings: Settings) -> tuple[str, str]:
    if (
        item["lucro_liquido"] <= 0
        or item["repair_level"] == "HARD"
        or item["hard_budget_failures"]
        or item["critical_risk_flags"]
        or item["confidence_score"] < 0.45
    ):
        reason = item["hard_budget_failures"] or item["critical_risk_flags"] or [item["failure_reason_detected"]]
        return "evitaria", ", ".join(reason)

    if (
        item["lucro_liquido"] > 0
        and item["roi_percentual"] >= 25
        and item["confidence_score"] >= 0.6
        and item["repair_level"] in {"EASY", "MEDIUM"}
    ):
        reasons = []
        if item["preco_compra"] <= settings.preferred_max_purchase_price:
            reasons.append("cheap acquisition")
        if item["repair_level"] == "EASY":
            reasons.append("easy fix")
        if item["estimated_days_to_sell"] <= 12:
            reasons.append("fast resale")
        if item["positive_signals_detected"]:
            reasons.append(item["positive_signals_detected"][0])
        return "compraria", ", ".join(reasons or ["good risk/reward"])

    if item["negotiation_target_price"] > 0 and item["negotiation_target_price"] < item["preco_compra"]:
        return "negociaria", f"buy only below R${item['negotiation_target_price']:.2f}"

    return "negociaria", f"needs seller confirmation about {item['failure_reason_detected']}"


def analyze_listings(rows: list[dict], settings: Settings) -> dict:
    empty_result = {
        "all_results": [],
        "grouped_results": {"compraria": [], "negociaria": [], "evitaria": []},
        "summary": {"bucket_counts": {}, "term_counts": {}},
        "budget_profile": {
            "initial_bankroll": settings.initial_bankroll,
            "preferred_max_purchase_price": settings.preferred_max_purchase_price,
            "preferred_max_total_investment": settings.preferred_max_total_investment,
            "absolute_max_purchase_price": settings.absolute_max_purchase_price,
            "preferred_min_roi_percent": settings.preferred_min_roi_percent,
            "preferred_min_net_profit": settings.preferred_min_net_profit,
        },
    }
    if not rows:
        return empty_result

    frame = pd.DataFrame(rows)
    valid_frame = frame[frame["price"].notna()].copy()
    if valid_frame.empty:
        return empty_result

    valid_frame["price"] = valid_frame["price"].astype(float)
    analyzed_rows: list[dict] = []

    for search_term, group in valid_frame.groupby("search_term"):
        price_values = group["price"].tolist()
        group_median = float(median(price_values))
        group_mean = float(sum(price_values) / len(price_values))
        family = detect_query_family(search_term, settings)

        for _, row in group.iterrows():
            title = row.get("title") or ""
            combined_text = f"{search_term} {title}"
            positive_hits = detect_keywords(combined_text, settings.positive_signals)
            negative_hits = detect_keywords(combined_text, settings.negative_signals)
            critical_hits = detect_keywords(combined_text, settings.critical_risk_signals)
            repair_cost, repair_flags = estimate_repair_cost(title, search_term, settings)
            repair_level = detect_repair_level(combined_text, family, settings)
            estimated_resale = estimate_resale_price(row, group_median, negative_hits, positive_hits)
            marketplace_fee = round(estimated_resale * settings.ml_fee_percent, 2)
            shipping_cost = 0.0 if bool(row.get("shipping_free")) else settings.shipping_fallback
            purchase_price = float(row["price"])
            gross_profit = round(estimated_resale - purchase_price, 2)
            net_profit = round(
                estimated_resale - purchase_price - repair_cost - marketplace_fee - shipping_cost,
                2,
            )
            total_investment = round(purchase_price + repair_cost, 2)
            roi_ratio = net_profit / total_investment if total_investment > 0 else 0.0
            roi_percentual = round(roi_ratio * 100, 2)
            liquidity_score = compute_liquidity_score(row.get("sold_quantity"), family)
            estimated_days = estimate_days_to_sell(row.get("sold_quantity"), family, settings)
            discount_score = compute_discount_score(purchase_price, group_median)
            roi_score = compute_roi_score(roi_percentual)
            low_capital_score = compute_low_capital_score(purchase_price, total_investment, settings)
            repair_easy_score = compute_repair_easy_score(repair_level, positive_hits, negative_hits)
            confidence_score = compute_confidence_score(row, positive_hits, negative_hits, critical_hits, family)
            max_safe_purchase_price = compute_max_safe_purchase_price(
                estimated_resale,
                repair_cost,
                marketplace_fee,
                shipping_cost,
                settings,
            )
            negotiation_target_price = compute_negotiation_target_price(max_safe_purchase_price, purchase_price)
            final_score = (
                roi_score * 0.30
                + liquidity_score * 0.25
                + repair_easy_score * 0.20
                + low_capital_score * 0.15
                + discount_score * 0.10
            )
            if net_profit <= 0:
                final_score *= 0.20
            final_score *= max(0.35, confidence_score)
            hard_failures = hard_budget_failures(purchase_price, total_investment, repair_cost, settings)
            failure_reason = determine_failure_reason(critical_hits, negative_hits, repair_flags)

            item = {
                "provider": row["provider"],
                "search_term": search_term,
                "listing_id": row["listing_id"],
                "title": title,
                "permalink": row.get("permalink"),
                "preco_compra": round(purchase_price, 2),
                "preco_medio_grupo": round(group_mean, 2),
                "preco_revenda_estimado": round(estimated_resale, 2),
                "custo_reparo_estimado": round(repair_cost, 2),
                "taxa_marketplace": round(marketplace_fee, 2),
                "custo_frete_estimado": round(shipping_cost, 2),
                "lucro_bruto": round(gross_profit, 2),
                "lucro_liquido": round(net_profit, 2),
                "roi_percentual": roi_percentual,
                "investimento_total": round(total_investment, 2),
                "liquidity_score": round(liquidity_score, 4),
                "discount_score": round(discount_score, 4),
                "repair_easy_score": round(repair_easy_score, 4),
                "low_capital_score": round(low_capital_score, 4),
                "final_score": round(final_score, 4),
                "repair_level": repair_level,
                "estimated_days_to_sell": estimated_days,
                "required_skill": map_required_skill(repair_level, combined_text),
                "failure_reason_detected": failure_reason,
                "negotiation_target_price": negotiation_target_price,
                "max_safe_purchase_price": max_safe_purchase_price,
                "confidence_score": round(confidence_score, 4),
                "positive_signals_detected": positive_hits,
                "negative_signals_detected": negative_hits,
                "critical_risk_flags": critical_hits,
                "repair_flags": repair_flags,
                "hard_budget_failures": hard_failures,
                "query_family": family,
                "match_quality": round(float(row.get("match_quality", 0.45)), 4),
                "catalog_fallback_used": bool(row.get("catalog_fallback_used")),
                "seller_reputation": row.get("seller_reputation"),
            }
            decision_bucket, decision_reason = classify_bucket(item, settings)
            item["decision_bucket"] = decision_bucket
            item["decision_reason"] = decision_reason
            analyzed_rows.append(item)

    ranked = sorted(
        analyzed_rows,
        key=lambda item: (item["final_score"], item["roi_percentual"], item["lucro_liquido"]),
        reverse=True,
    )
    for index, row in enumerate(ranked, start=1):
        row["rank_position"] = index

    grouped_results = {"compraria": [], "negociaria": [], "evitaria": []}
    for row in ranked:
        grouped_results[row["decision_bucket"]].append(row)

    summary = {
        "bucket_counts": {bucket: len(items) for bucket, items in grouped_results.items()},
        "term_counts": dict(Counter(row["search_term"] for row in ranked)),
    }
    empty_result["all_results"] = ranked
    empty_result["grouped_results"] = grouped_results
    empty_result["summary"] = summary
    return empty_result
