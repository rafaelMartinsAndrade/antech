from __future__ import annotations

import re
from typing import Any

import requests

from config import normalize_portuguese_text
from providers.base import MarketplaceProvider
from providers.mercado_livre.auth import build_auth_headers
from providers.mercado_livre.parser import normalize_listing


class MercadoLivreProvider(MarketplaceProvider):
    name = "mercado_livre"
    base_url = "https://api.mercadolibre.com"

    def __init__(self, timeout: int = 15, access_token: str = "") -> None:
        self.timeout = timeout
        self.session = requests.Session()
        self.headers = {
            "Accept": "application/json",
            "User-Agent": "antech-resale-analyzer/1.0",
            **build_auth_headers(access_token),
        }
        self.access_token = access_token
        self.seller_cache: dict[int, dict] = {}

    def search_products(self, term: str, limit: int) -> list[dict]:
        response = self.session.get(
            f"{self.base_url}/sites/MLB/search",
            params={"q": term, "limit": limit},
            headers=self.headers,
            timeout=self.timeout,
        )
        if response.status_code == 403:
            return self._search_products_via_catalog(term, limit)

        response.raise_for_status()
        payload: dict[str, Any] = response.json()
        return payload.get("results", []) or []

    def get_product_detail(self, item_id: str) -> dict | None:
        response = self.session.get(
            f"{self.base_url}/items/{item_id}",
            headers=self.headers,
            timeout=self.timeout,
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()

    def normalize_product(self, raw_item: dict, search_term: str) -> dict:
        return normalize_listing(raw_item, search_term)

    def _search_products_via_catalog(self, term: str, limit: int) -> list[dict]:
        if not self.access_token:
            raise requests.HTTPError("Mercado Livre listing search returned 403 and no access token is configured.")

        response = self.session.get(
            f"{self.base_url}/products/search",
            params={"site_id": "MLB", "q": term, "limit": max(5, min(12, limit))},
            headers=self.headers,
            timeout=self.timeout,
        )
        response.raise_for_status()
        payload: dict[str, Any] = response.json()
        products = payload.get("results", []) or []

        offers: list[dict] = []
        seen_items: set[str] = set()
        visited_products: set[str] = set()

        for product in products:
            candidate_product_ids = [product.get("id"), *(product.get("children_ids") or [])]
            for candidate_product_id in candidate_product_ids:
                if not candidate_product_id or candidate_product_id in visited_products:
                    continue
                visited_products.add(candidate_product_id)

                product_offers = self._fetch_product_offers(candidate_product_id)
                if not product_offers:
                    continue

                product_name = self._resolve_product_name(candidate_product_id, product)
                if not self._matches_search_term(term, product_name):
                    continue

                for offer in product_offers:
                    item_id = offer.get("item_id")
                    if not item_id or item_id in seen_items:
                        continue
                    seen_items.add(item_id)

                    seller_id = offer.get("seller_id")
                    seller_info = self._get_seller_info(seller_id) if seller_id else {}
                    enriched_offer = {
                        **offer,
                        "id": item_id,
                        "title": product_name,
                        "product_name": product_name,
                        "seller": seller_info,
                        "seller_nickname": seller_info.get("nickname"),
                        "catalog_product_id": candidate_product_id,
                        "catalog_fallback": True,
                        "match_quality": self._estimate_match_quality(term, product_name),
                        "query_family": self._detect_query_family(term),
                    }
                    offers.append(enriched_offer)
                    if len(offers) >= limit:
                        return offers

        return offers

    def _fetch_product_offers(self, product_id: str) -> list[dict]:
        response = self.session.get(
            f"{self.base_url}/products/{product_id}/items",
            headers=self.headers,
            timeout=self.timeout,
        )
        if response.status_code == 404:
            return []
        response.raise_for_status()
        payload: dict[str, Any] = response.json()
        return payload.get("results", []) or []

    def _resolve_product_name(self, candidate_product_id: str, fallback_product: dict) -> str:
        if fallback_product.get("id") == candidate_product_id:
            return fallback_product.get("name") or ""

        response = self.session.get(
            f"{self.base_url}/products/{candidate_product_id}",
            headers=self.headers,
            timeout=self.timeout,
        )
        if response.status_code != 200:
            return fallback_product.get("name") or ""
        payload: dict[str, Any] = response.json()
        return payload.get("name") or fallback_product.get("name") or ""

    def _get_seller_info(self, seller_id: int) -> dict:
        if seller_id in self.seller_cache:
            return self.seller_cache[seller_id]

        response = self.session.get(
            f"{self.base_url}/users/{seller_id}",
            headers=self.headers,
            timeout=self.timeout,
        )
        if response.status_code != 200:
            self.seller_cache[seller_id] = {}
            return {}

        payload: dict[str, Any] = response.json()
        self.seller_cache[seller_id] = payload
        return payload

    def _matches_search_term(self, term: str, title: str) -> bool:
        required_tokens = self._required_tokens(term)
        if not required_tokens:
            return True

        term_tokens = set(self._tokenize(term))
        title_tokens = set(self._tokenize(title))
        if not all(token in title_tokens for token in required_tokens):
            return False
        if "lote" in term_tokens and "lote" not in title_tokens:
            return False
        if not self._matches_defect_intent(term_tokens, title_tokens):
            return False
        if not self._matches_controller_shape(term, title):
            return False
        if not self._matches_term_family(term, title_tokens):
            return False
        return not self._is_accessory_noise(term, title_tokens)

    def _required_tokens(self, text: str) -> list[str]:
        stopwords = {
            "com",
            "sem",
            "para",
            "de",
            "da",
            "do",
            "e",
            "usado",
            "defeito",
            "lote",
            "quebrada",
            "quebrado",
        }
        tokens = [token for token in self._tokenize(text) if token not in stopwords]
        if "ps4" in tokens or "ps5" in tokens:
            return tokens
        return tokens[:3]

    def _tokenize(self, text: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", normalize_portuguese_text(text))

    def _detect_query_family(self, term: str) -> str:
        joined = " ".join(self._tokenize(term))
        if any(token in joined for token in ("roteador", "switch", "access", "mesh", "wifi")):
            return "networking"
        if any(token in joined for token in ("controle", "joycon", "xbox", "ps4", "ps5")):
            return "controllers"
        if any(token in joined for token in ("mini", "thin", "optiplex", "thinkcentre", "prodesk")):
            return "mini_pc"
        if any(token in joined for token in ("notebook", "carcaca", "fonte")):
            return "notebook_parts"
        if any(token in joined for token in ("memoria", "placa", "processador", "cooler")):
            return "pc_components"
        if any(token in joined for token in ("ssd", "hd")):
            return "storage"
        if any(token in joined for token in ("celular", "xiaomi", "iphone")):
            return "phones"
        if any(token in joined for token in ("webcam", "fone", "teclado", "mouse")):
            return "accessories"
        if any(token in joined for token in ("lote", "sucata", "retirada")):
            return "lots"
        return "generic"

    def _estimate_match_quality(self, term: str, title: str) -> float:
        term_tokens = set(self._required_tokens(term))
        title_tokens = set(self._tokenize(title))
        if not term_tokens:
            return 0.45
        overlap = len(term_tokens.intersection(title_tokens)) / max(len(term_tokens), 1)
        return round(min(0.95, 0.30 + overlap * 0.65), 4)

    def _matches_term_family(self, term: str, title_tokens: set[str]) -> bool:
        family = self._detect_query_family(term)
        if family == "phones":
            return bool({"celular", "iphone", "xiaomi", "smartphone"}.intersection(title_tokens))
        if family == "storage":
            return bool({"ssd", "hd", "externo"}.intersection(title_tokens))
        if family == "lots":
            return bool({"lote", "sucata", "pecas", "peca", "informatica", "eletronicos"}.intersection(title_tokens))
        if family == "notebook_parts":
            return bool({"notebook", "memoria", "fonte", "carcaca", "tela"}.intersection(title_tokens))
        if family == "pc_components":
            if "processador" in title_tokens:
                return bool({"intel", "amd", "ryzen", "core", "i3", "i5", "i7", "i9", "xeon", "athlon", "pentium", "cpu"}.intersection(title_tokens))
            return bool({"cpu", "placa", "memoria", "cooler", "ddr4", "socket", "intel", "amd", "ryzen"}.intersection(title_tokens))
        return True

    def _matches_defect_intent(self, term_tokens: set[str], title_tokens: set[str]) -> bool:
        defect_markers = {
            "defeito",
            "drift",
            "quebrada",
            "quebrado",
            "nao",
            "liga",
            "sucata",
            "retirada",
            "pecas",
            "peca",
            "tela",
        }
        if defect_markers.isdisjoint(term_tokens):
            return True
        return not defect_markers.isdisjoint(title_tokens)

    def _is_accessory_noise(self, term: str, title_tokens: set[str]) -> bool:
        common_noise = {
            "capa",
            "case",
            "coldre",
            "almofada",
            "adesivo",
            "suporte",
            "organizador",
            "carcaca",
            "bone",
            "cofre",
            "bolsa",
            "mochila",
            "mesa",
            "base",
            "cabide",
            "pelucia",
        }
        if common_noise.intersection(title_tokens):
            return True

        term_tokens = set(self._tokenize(term))
        if "controle" in term_tokens and {"dualsense", "joystick", "gamepad", "manete"}.isdisjoint(title_tokens):
            if {"suporte", "capa", "case", "almofada", "base", "tapete", "reparo", "botao", "borracha", "placa", "kit", "cabide"}.intersection(title_tokens):
                return True

        if "notebook" in term_tokens and {"mochila", "case", "capa", "cofre", "suporte"}.intersection(title_tokens):
            return True

        return False

    def _matches_controller_shape(self, term: str, title: str) -> bool:
        term_tokens = set(self._tokenize(term))
        if "controle" not in term_tokens:
            return True

        normalized_title = normalize_portuguese_text(title).strip()
        if normalized_title.startswith("controle"):
            return True

        title_tokens = set(self._tokenize(title))
        controller_markers = {"joystick", "dualsense", "gamepad", "manete"}
        return bool(controller_markers.intersection(title_tokens))
