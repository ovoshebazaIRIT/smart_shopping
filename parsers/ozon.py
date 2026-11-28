import re
import json
import time
import urllib.parse
from typing import List, Dict
from playwright.sync_api import sync_playwright, Response
from parsers.base_parser import BaseStoreParser


class OzonParser(BaseStoreParser):
    SHOP_NAME = "Ozon"
    BASE_URL = "https://www.ozon.\u0072\u0075"

    def __init__(self, debug_port: int = 9222):
        super().__init__(debug_port=debug_port)
        self._api_items: List[Dict] = []

    def _intercept_api(self, response: Response) -> None:
        if "entrypoint-api.bx/page/json/v2" not in response.url or response.status != 200:
            return

        try:
            data = response.json()
            for key, raw_widget in data.get("widgetStates", {}).items():
                if "searchResultsV2" not in key or not isinstance(raw_widget, str):
                    continue

                widget_json = json.loads(raw_widget)
                for item in widget_json.get("items", []):
                    title, price, rating, reviews_count = "", 0.0, 0.0, 0

                    raw_link = item.get("action", {}).get("link", "")
                    product_url = self.normalize_url(raw_link.split("?")[0])

                    images = item.get("tileImage", {}).get("items", [])
                    image_url = images[0].get("image", {}).get("link", "") if images else ""

                    for state in item.get("mainState", []):
                        s_type = state.get("type")
                        if s_type == "textAtom" and state.get("id") == "name":
                            title = state.get("textAtom", {}).get("text", "").strip()
                        elif s_type == "priceV2":
                            prices = state.get("priceV2", {}).get("price", [])
                            if prices:
                                price = self.clean_price(prices[0].get("text", "") + " ₽")
                        elif s_type == "labelList":
                            for lbl in state.get("labelList", {}).get("items", []):
                                lbl_text = lbl.get("title", "").strip()
                                if re.fullmatch(r"[1-5][.,]\d", lbl_text):
                                    rating = float(lbl_text.replace(",", "."))
                                elif "отзыв" in lbl_text.lower() or re.fullmatch(r"[\d\s\xa0]+", lbl_text):
                                    digits = re.sub(r"[^\d]", "", lbl_text)
                                    if digits:
                                        reviews_count = int(digits)

                    if title and price > 0:
                        self._api_items.append({
                            "title": title,
                            "shop": self.SHOP_NAME,
                            "price": price,
                            "product_url": product_url,
                            "image_url": image_url,
                            "rating": rating,
                            "reviews_count": reviews_count,
                        })
        except Exception:
            pass

    def parse(self, query: str, limit: int = 10, retries: int = 2) -> List[Dict]:
        self.ensure_chrome()
        encoded_query = urllib.parse.quote(query)
        target_url = f"{self.BASE_URL}/search/?text={encoded_query}"
        final_results: List[Dict] = []

        for attempt in range(1, retries + 1):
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
                            "div[data-widget='searchResultsV2'] > div > div, div.tile-root",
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


def parse_ozon(query: str, limit: int = 10) -> List[Dict]:
    return OzonParser().parse(query=query, limit=limit)


if __name__ == "__main__":
    for item in parse_ozon("наушники", limit=5):
        print(f"- {item['title']} | {item['price']} ₽ | Рейтинг: {item['rating']} ({item['reviews_count']} отзывов)")
