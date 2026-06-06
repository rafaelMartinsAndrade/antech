from __future__ import annotations

from abc import ABC, abstractmethod


class MarketplaceProvider(ABC):
    name: str

    @abstractmethod
    def search_products(self, term: str, limit: int) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    def get_product_detail(self, item_id: str) -> dict | None:
        raise NotImplementedError

    @abstractmethod
    def normalize_product(self, raw_item: dict, search_term: str) -> dict:
        raise NotImplementedError
