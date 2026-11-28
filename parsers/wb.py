import re
import json
import urllib.parse
import urllib.request
from typing import List, Dict
from playwright.sync_api import sync_playwright, Response
from parsers.base_parser import BaseStoreParser


class WildberriesParser(BaseStoreParser):
    SHOP_NAME = "Wildberries"
    BASE_URL = "https://www.wildberries.\u0072\u0075"

    def __init__(self, debug_port: int = 9222):
        super().__init__(debug_port=debug_port)
        self._api_items: List[Dict] = []

    def _intercept_wb_api(self, response: Response) -> None:
        if ("search.wb.ru" in response.url or "u-search.wb.ru" in response.url) and response.status == 200:
            try:
                data = response.json()
                products = data.get("data", {}).get("products", []) or data.get("products", [])
                for prod in products:
                    nm_id = prod.get("id")
                    brand = prod.get("brand", "").strip()
                    name = prod.get("name", "").strip()
                    title = f"{brand} / {name}".strip(" /") if brand else name

                    price = 0.0
                    sizes = prod.get("sizes", [])
                    if sizes and isinstance(sizes, list) and isinstance(sizes[0], dict):
                        price = sizes[0].get("price", {}).get("product", 0) / 100.0
                    if price <= 0 and "salePriceU" in prod:
                        price = prod.get("salePriceU", 0) / 100.0

                    rating = float(
                        prod.get("nmReviewRating")
                        or prod.get("reviewRating")
                        or prod.get("supplierRating")
                        or prod.get("rating")
                        or 0.0
                    )
                    reviews_count = int(prod.get("feedbacks", 0) or prod.get("nmFeedbacks", 0) or 0)

                    if nm_id and (rating == 0.0 or reviews_count == 0):
                        r_card, rev_card = self._fetch_wb_card_json(nm_id)
                        if rating == 0.0:
                            rating = r_card
                        if reviews_count == 0:
                            reviews_count = rev_card

                    if title and price > 0:
                        self._api_items.append({
                            "title": title,
                            "shop": self.SHOP_NAME,
                            "price": price,
                            "product_url": f"{self.BASE_URL}/catalog/{nm_id}/detail.aspx" if nm_id else "",
                            "image_url": self._build_wb_image_url(nm_id) if nm_id else "",
                            "rating": rating,
                            "reviews_count": reviews_count,
                        })
            except Exception:
                pass

    @staticmethod
    def _get_basket(vol: int) -> str:
        if vol <= 143: return "01"
        elif vol <= 287: return "02"
        elif vol <= 431: return "03"
        elif vol <= 719: return "04"
        elif vol <= 1007: return "05"
        elif vol <= 1061: return "06"
        elif vol <= 1115: return "07"
        elif vol <= 1169: return "08"
        elif vol <= 1313: return "09"
        elif vol <= 1601: return "10"
        elif vol <= 1655: return "11"
        elif vol <= 1919: return "12"
        elif vol <= 2045: return "13"
        elif vol <= 2189: return "14"
        elif vol <= 2405: return "15"
        elif vol <= 2621: return "16"
        elif vol <= 2837: return "17"
        elif vol <= 3053: return "18"
        elif vol <= 3269: return "19"
        elif vol <= 3485: return "20"
        elif vol <= 3701: return "21"
        elif vol <= 3917: return "22"
        elif vol <= 4133: return "23"
        elif vol <= 4349: return "24"
        else: return "25"

    def _build_wb_image_url(self, nm_id: int) -> str:
        vol = nm_id // 100000
        part = nm_id // 1000
        basket = self._get_basket(vol)
        return f"https://basket-{basket}.wbbasket.ru/vol{vol}/part{part}/{nm_id}/images/c516x688/1.webp"

    def _fetch_wb_card_json(self, nm_id: int) -> tuple[float, int]:
        vol = nm_id // 100000
        part = nm_id // 1000
        basket = self._get_basket(vol)
        url = f"https://basket-{basket}.wbbasket.ru/vol{vol}/part{part}/{nm_id}/info/ru/card.json"
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    rating = float(data.get("nm_review_rating") or data.get("rating") or 0.0)
                    reviews = int(data.get("feedbacks") or data.get("nm_feedbacks") or 0)
                    return rating, reviews
        except Exception:
            pass
        return 0.0, 0

    def _fetch_rating_from_page(self, page, url: str) -> tuple[float, int]:
        if not url:
            return 0.0, 0
        detail_page = page.context.new_page()
        try:
            detail_page.goto(url, wait_until="domcontentloaded", timeout=20000)
            detail_page.wait_for_timeout(2500)
            text = detail_page.inner_text("body")
            rating, reviews = 0.0, 0
            m_rate = re.search(r"([1-5][.,]\d)\s*(?:на основе|•|\n)", text)
            if m_rate:
                rating = float(m_rate.group(1).replace(",", "."))
            m_rev = re.search(r"(\d[\d\s\xa0]*)\s*(?:оцен|отзыв)", text, re.IGNORECASE)
            if m_rev:
                digits = re.sub(r"[^\d]", "", m_rev.group(1))
                if digits:
                    reviews = int(digits)
            return rating, reviews
        except Exception:
            return 0.0, 0
        finally:
            detail_page.close()

    def parse(self, query: str, limit: int = 10) -> List[Dict]:
        self.ensure_chrome()
        results: List[Dict] = []
        self._api_items.clear()
        encoded_query = urllib.parse.quote(query)
        search_url = f"{self.BASE_URL}/catalog/0/search.aspx?search={encoded_query}"

        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(self.endpoint)
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            page = context.new_page()
            page.on("response", self._intercept_wb_api)

            try:
                page.goto(search_url, wait_until="domcontentloaded", timeout=35000)
                page.wait_for_timeout(4500)
                page.mouse.wheel(0, 1200)
                page.wait_for_timeout(2500)

                seen = set()
                if self._api_items:
                    for item in self._api_items:
                        if item["title"] not in seen and len(results) < limit:
                            seen.add(item["title"])
                            results.append(item)

                if len(results) < limit:
                    cards = page.query_selector_all("article.product-card")
                    for card in cards:
                        if len(results) >= limit:
                            break
                        card_text = card.inner_text()
                        price = self.clean_price(card_text)
                        if price <= 0:
                            continue

                        link_el = card.query_selector("a.product-card__link, a[href*='/catalog/']")
                        img_el = card.query_selector("img")
                        title = ((link_el.get_attribute("aria-label") if link_el else "") or (img_el.get_attribute("alt") if img_el else "")).strip()
                        if not title or title in seen:
                            continue

                        href = link_el.get_attribute("href") if link_el else ""
                        nm_match = re.search(r"/catalog/(\d+)/", href)
                        nm_id = int(nm_match.group(1)) if nm_match else 0

                        rating, reviews_count = 0.0, 0
                        if nm_id:
                            rating, reviews_count = self._fetch_wb_card_json(nm_id)

                        raw_href = href.split("?")[0]
                        raw_img = (img_el.get_attribute("src") or img_el.get_attribute("data-src") or "") if img_el else ""

                        seen.add(title)
                        results.append({
                            "title": title,
                            "shop": self.SHOP_NAME,
                            "price": price,
                            "product_url": self.normalize_url(raw_href),
                            "image_url": self.normalize_url(raw_img),
                            "rating": rating,
                            "reviews_count": reviews_count,
                        })

                for item in results:
                    if item["rating"] == 0.0 or item["reviews_count"] == 0:
                        r, rev = self._fetch_rating_from_page(page, item["product_url"])
                        if r > 0:
                            item["rating"] = r
                        if rev > 0:
                            item["reviews_count"] = rev

            except Exception as e:
                print(f"[{self.SHOP_NAME}] Ошибка: {e}")
            finally:
                page.remove_listener("response", self._intercept_wb_api)
                page.close()

        if results:
            self.save_to_db(results)

        return results


def parse_wildberries(query: str, limit: int = 10) -> List[Dict]:
    return WildberriesParser().parse(query=query, limit=limit)


if __name__ == "__main__":
    for item in parse_wildberries("наушники", limit=5):
        print(f"- {item['title']} | {item['price']} ₽ | Рейтинг: {item['rating']} ({item['reviews_count']} отзывов)")
