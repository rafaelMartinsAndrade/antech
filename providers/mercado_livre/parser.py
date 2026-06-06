from __future__ import annotations

import json


def normalize_listing(raw_item: dict, search_term: str) -> dict:
    seller = raw_item.get("seller") or {}
    seller_reputation = seller.get("seller_reputation") or {}
    shipping = raw_item.get("shipping") or {}
    address = raw_item.get("address") or {}
    seller_address = raw_item.get("seller_address") or {}
    city_info = seller_address.get("city") or {}
    state_info = seller_address.get("state") or {}

    listing_id = raw_item.get("id") or raw_item.get("item_id")
    title = raw_item.get("title") or raw_item.get("product_name") or raw_item.get("name")
    permalink = raw_item.get("permalink")
    if not permalink and listing_id:
        permalink = f"https://produto.mercadolivre.com.br/{str(listing_id).replace('MLB', 'MLB-')}"

    return {
        "provider": "mercado_livre",
        "search_term": search_term,
        "listing_id": listing_id,
        "title": title,
        "price": raw_item.get("price"),
        "condition": raw_item.get("condition"),
        "permalink": permalink,
        "seller_name": seller.get("nickname") or raw_item.get("seller_nickname"),
        "seller_reputation": seller_reputation.get("level_id"),
        "shipping_free": bool(shipping.get("free_shipping", False)),
        "city": address.get("city_name") or city_info.get("name"),
        "state": address.get("state_name") or state_info.get("name"),
        "sold_quantity": raw_item.get("sold_quantity"),
        "thumbnail": raw_item.get("thumbnail"),
        "available_quantity": raw_item.get("available_quantity"),
        "match_quality": raw_item.get("match_quality", 0.45),
        "query_family": raw_item.get("query_family"),
        "catalog_fallback_used": bool(raw_item.get("catalog_fallback", False)),
        "raw_json": json.dumps(raw_item, ensure_ascii=False),
    }
