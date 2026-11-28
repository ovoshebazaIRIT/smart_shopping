import os
import re
import sys
import time
import subprocess
import urllib.request
from typing import List, Dict

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from playwright.sync_api import sync_playwright, Page
from database import SessionLocal, ItemDB


class BaseStoreParser:
    SHOP_NAME = "Unknown"
    BASE_URL = ""

    def __init__(self, debug_port: int = 9222):
        self.debug_port = debug_port
        self.endpoint = f"http://127.0.0.1:{self.debug_port}"
        self.profile_path = r"C:\SmartShoppingChrome"

    def _is_port_open(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.endpoint}/json/version", timeout=1.5) as resp:
                return resp.status == 200
        except Exception:
            return False

    def ensure_chrome(self, timeout: int = 12) -> None:
        if self._is_port_open():
            return

        candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        chrome_bin = next((p for p in candidates if os.path.isfile(p)), None)
        if not chrome_bin:
            raise FileNotFoundError("Google Chrome не найден на диске C.")

        os.makedirs(self.profile_path, exist_ok=True)
        subprocess.Popen(
            [
                chrome_bin,
                f"--remote-debugging-port={self.debug_port}",
                f"--user-data-dir={self.profile_path}",
                "--no-first-run",
                "--no-default-browser-check",
                "--window-size=1366,768",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        for _ in range(timeout):
            if self._is_port_open():
                time.sleep(1.0)
                return
            time.sleep(1.0)
        raise TimeoutError("Не удалось дождаться запуска Chrome.")

    @staticmethod
    def clean_price(raw_text: str, take_last: bool = False) -> float:
        matches = re.findall(r"(\d[\d\s\xa0]*)\s*₽", raw_text)
        if not matches:
            return 0.0
        target = matches[-1] if take_last else matches[0]
        digits = re.sub(r"[^\d]", "", target)
        return float(digits) if digits else 0.0

    @staticmethod
    def extract_rating_and_reviews(text: str) -> tuple[float, int]:
        rating = 0.0
        reviews = 0

        rating_match = re.search(r"\b([1-5][.,]\d)\b", text)
        if rating_match:
            rating = float(rating_match.group(1).replace(",", "."))

        rev_match = re.search(r"(\d[\d\s\xa0]*)\s*(?:отзыв|оцен)", text, re.IGNORECASE)
        if not rev_match:
            rev_match = re.search(r"\((\d[\d\s\xa0]*)\)", text)

        if rev_match:
            digits = re.sub(r"[^\d]", "", rev_match.group(1))
            reviews = int(digits) if digits else 0

        return rating, reviews

    def normalize_url(self, href: str) -> str:
        if not href:
            return ""
        if href.startswith("//"):
            return "https:" + href
        if href.startswith("/") and self.BASE_URL:
            return self.BASE_URL.rstrip("/") + href
        return href

    def save_to_db(self, items: List[Dict]) -> None:
        if not items:
            return

        db = SessionLocal()
        added, updated = 0, 0
        try:
            for item in items:
                existing = (
                    db.query(ItemDB)
                    .filter(ItemDB.name == item["title"], ItemDB.shop_name == self.SHOP_NAME)
                    .first()
                )
                if existing:
                    existing.price = item["price"]
                    existing.product_url = item.get("product_url", existing.product_url)
                    existing.image_url = item.get("image_url", existing.image_url)
                    existing.rating = item.get("rating", existing.rating)
                    existing.reviews_count = item.get("reviews_count", existing.reviews_count)
                    updated += 1
                else:
                    db.add(
                        ItemDB(
                            name=item["title"],
                            shop_name=self.SHOP_NAME,
                            price=item["price"],
                            product_url=item.get("product_url", ""),
                            image_url=item.get("image_url", ""),
                            rating=item.get("rating", 0.0),
                            reviews_count=item.get("reviews_count", 0),
                        )
                    )
                    added += 1
            db.commit()
            print(f"[{self.SHOP_NAME}] БД обновлена: +{added} новых, ~{updated} обновлено.")
        except Exception as e:
            db.rollback()
            print(f"[{self.SHOP_NAME}] Ошибка записи в БД: {e}")
        finally:
            db.close()

    def extract_cards(self, page: Page, card_selector: str, limit: int, take_last_price: bool = False) -> List[Dict]:
        results = []
        seen = set()
        cards = page.query_selector_all(card_selector)
        print(f"[{self.SHOP_NAME}] Найдено карточек в HTML: {len(cards)}")

        for card in cards:
            if len(results) >= limit:
                break

            text = card.inner_text()
            price = self.clean_price(text, take_last=take_last_price)
            if price <= 0:
                continue

            link_el = card.query_selector("a[href]")
            raw_href = link_el.get_attribute("href") if link_el else ""
            product_url = self.normalize_url(raw_href.split("?")[0])

            img_el = card.query_selector("img")
            raw_img = ""
            if img_el:
                raw_img = img_el.get_attribute("src") or img_el.get_attribute("data-src") or ""
            image_url = self.normalize_url(raw_img)

            rating, reviews_count = self.extract_rating_and_reviews(text)

            lines = [
                line.strip()
                for line in text.split("\n")
                if len(line.strip()) > 12
                and "₽" not in line
                and "%" not in line
                and "отзыв" not in line.lower()
                and "корзин" not in line.lower()
                and "купить" not in line.lower()
            ]
            title = max(lines, key=len) if lines else ""

            if title and title not in seen:
                seen.add(title)
                results.append({
                    "title": title,
                    "shop": self.SHOP_NAME,
                    "price": price,
                    "product_url": product_url,
                    "image_url": image_url,
                    "rating": rating,
                    "reviews_count": reviews_count,
                })

        return results
