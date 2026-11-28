import time
import urllib.parse
from typing import List, Dict
from playwright.sync_api import sync_playwright, Response
from parsers.base_parser import BaseStoreParser


class YandexMarketParser(BaseStoreParser):
    SHOP_NAME = "Яндекс Маркет"
    BASE_URL = "https://market.yandex.\u0072\u0075"

    def __init__(self, debug_port: int = 9222):
        super().__init__(debug_port=debug_port)
        self._api_items: List[Dict] = []

    def _extract_recursive(self, obj) -> None:
        if isinstance(obj, dict):
            title = obj.get("rawTitle") or (
                obj.get("titles", {}).get("raw") if isinstance(obj.get("titles"), dict) else None
            )
            prices = obj.get("prices", {})

            if title and isinstance(prices, dict):
                raw_val = (
                    prices.get("value")
                    or prices.get("min")
                    or (prices.get("discount", {}).get("current") if isinstance(prices.get("discount"), dict) else None)
                )
                if raw_val:
                    price = self.clean_price(str(raw_val) + " ₽")
                    if price > 0:
                        raw_url = obj.get("urls", {}).get("direct") or obj.get("slug") or ""
                        if raw_url and not raw_url.startswith("http") and not raw_url.startswith("/"):
                            product_id = obj.get("id") or obj.get("productId")
                            raw_url = f"/product--{raw_url}/{product_id}" if product_id else ""
                        product_url = self.normalize_url(raw_url.split("?")[0])

                        pictures = obj.get("pictures", [])
                        raw_img = ""
                        if pictures and isinstance(pictures, list) and isinstance(pictures[0], dict):
                            raw_img = pictures[0].get("url") or pictures[0].get("original", {}).get("url", "")
                        image_url = self.normalize_url(raw_img)

                        rating = float(obj.get("rating", 0.0) or 0.0)
                        reviews_count = int(obj.get("reviews", 0) or obj.get("opinions", 0) or 0)

                        self._api_items.append({
                            "title": str(title).strip(),
                            "shop": self.SHOP_NAME,
                            "price": price,
                            "product_url": product_url,
                            "image_url": image_url,
                            "rating": rating,
                            "reviews_count": reviews_count,
                        })

            for value in obj.values():
                self._extract_recursive(value)
        elif isinstance(obj, list):
            for item in obj:
                self._extract_recursive(item)

    def _intercept_api(self, response: Response) -> None:
        if "api/resolve" not in response.url or response.status != 200:
            return
        try:
            data = response.json()
            self._extract_recursive(data)
        except Exception:
            pass

    def parse(self, query: str, limit: int = 10, retries: int = 2) -> List[Dict]:
        self.ensure_chrome()
        encoded_query = urllib.parse.quote(query)
        target_url = f"{self.BASE_URL}/search?text={encoded_query}"
        final_results: List[Dict] = []

        for attempt in range(1, retries + 1):
            print(f"[{self.SHOP_NAME}] Попытка {attempt}/{retries}...")
            self._api_items.clear()

            with sync_playwright() as p:
                browser = p.chromium.connect_over_cdp(self.endpoint)
                context = browser.contexts[0] if browser.contexts else browser.new_context()
                page = context.new_page()
                page.on("response", self._intercept_api)

                try:
                    page.goto(target_url, wait_until="domcontentloaded", timeout=35000)
                    page.wait_for_timeout(4500)
                    page.mouse.wheel(0, 1400)
                    page.wait_for_timeout(2500)

                    if self._api_items:
                        seen = set()
                        for item in self._api_items:
                            if item["title"] not in seen and len(final_results) < limit:
                                seen.add(item["title"])
                                final_results.append(item)

                    if len(final_results) < limit:
                        dom_items = self.extract_cards(
                            page,
                            "article[data-autotest-id='product-snippet'], div[data-zone-name='productSnippet'], article",
                            limit - len(final_results),
                        )
                        existing = {x["title"] for x in final_results}
                        for item in dom_items:
                            if item["title"] not in existing:
                                final_results.append(item)

                except Exception as e:
                    print(f"[{self.SHOP_NAME}] Сбой на попытке {attempt}: {e}")
                finally:
                    page.remove_listener("response", self._intercept_api)
                    page.close()

            if final_results:
                break
            time.sleep(2)

        if final_results:
            self.save_to_db(final_results)

        return final_results


def parse_yandex_market(query: str, limit: int = 10) -> List[Dict]:
    return YandexMarketParser().parse(query=query, limit=limit)
