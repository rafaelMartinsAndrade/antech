from __future__ import annotations

from providers.base import MarketplaceProvider


class OLXProvider(MarketplaceProvider):
    name = "olx"

    def search_products(self, term: str, limit: int) -> list[dict]:
        raise NotImplementedError("OLX provider is a stub in V1.")

    def get_product_detail(self, item_id: str) -> dict | None:
        raise NotImplementedError("OLX provider is a stub in V1.")

    def normalize_product(self, raw_item: dict, search_term: str) -> dict:
        raise NotImplementedError("OLX provider is a stub in V1.")
