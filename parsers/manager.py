from typing import List, Dict
from parsers.wb import parse_wildberries
from parsers.ozon import parse_ozon
from parsers.yandex import parse_yandex_market


def search_all_stores(query: str, limit_per_store: int = 5) -> Dict:
    """
    Общий менеджер парсинга: опрашивает Wildberries, Ozon и Яндекс Маркет,
    обновляет базу PostgreSQL и возвращает отсортированный список товаров.
    """
    clean_query = query.strip()
    if not clean_query:
        return {"query": "", "total_found": 0, "best_price": None, "items": []}

    print(f"\n=== Запуск общего поиска по запросу: «{clean_query}» ===")
    all_results: List[Dict] = []

    # 1. Опрашиваем Wildberries
    try:
        wb_items = parse_wildberries(query=clean_query, limit=limit_per_store)
        all_results.extend(wb_items)
    except Exception as e:
        print(f"[Manager] Ошибка в модуле Wildberries: {e}")

    # 2. Опрашиваем Ozon
    try:
        ozon_items = parse_ozon(query=clean_query, limit=limit_per_store)
        all_results.extend(ozon_items)
    except Exception as e:
        print(f"[Manager] Ошибка в модуле Ozon: {e}")

    # 3. Опрашиваем Яндекс Маркет
    try:
        ym_items = parse_yandex_market(query=clean_query, limit=limit_per_store)
        all_results.extend(ym_items)
    except Exception as e:
        print(f"[Manager] Ошибка в модуле Яндекс Маркет: {e}")

    # Сортируем все найденные товары по возрастанию цены (самые дешевые — в начале)
    all_results.sort(key=lambda item: item["price"])

    best_offer = all_results[0] if all_results else None

    return {
        "query": clean_query,
        "total_found": len(all_results),
        "best_price": best_offer,
        "items": all_results
    }


# Тестовый запуск из консоли для проверки
if __name__ == "__main__":
    data = search_all_stores("телефон", limit_per_store=3)
    print(f"\nИтого найдено: {data['total_found']} товаров.")
    if data["best_price"]:
        print(f"Самое выгодное предложение: {data['best_price']['title']} — {data['best_price']['price']} ₽ ({data['best_price']['shop']})")
