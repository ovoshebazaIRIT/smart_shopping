from fastapi import FastAPI, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from database import SessionLocal, ItemDB, Base, engine
from parsers.manager import search_all_stores

# Автоматически создаем таблицу items с новыми колонками, если её ещё нет в БД
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Умный шоппинг API",
    description="Бэкенд сервиса сравнения цен с парсингом Wildberries, Ozon и Яндекс Маркета"
)

# Разрешаем запросы с фронтенда (веб-платформы)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def root():
    return {"status": "online", "service": "Умный шоппинг"}


@app.get("/search")
def search_products(
    query: str = Query(..., min_length=2, description="Запрос из поисковой строки сайта (например, наушники)"),
    force_parse: bool = Query(True, description="True — собрать свежие цены с сайтов; False — взять только из БД"),
    limit: int = Query(5, ge=1, le=20, description="Сколько товаров брать с каждого магазина"),
    db: Session = Depends(get_db)
):
    """
    Обрабатывает запрос из поисковой строки веб-платформы:
    1. При force_parse=True запускает парсеры WB, Ozon и Яндекс Маркета и обновляет БД.
    2. Возвращает единый отсортированный список товаров со ссылками, фото, рейтингом и отзывами.
    """
    clean_query = query.strip()

    if force_parse:
        parsed_data = search_all_stores(query=clean_query, limit_per_store=limit)
        if parsed_data["items"]:
            return parsed_data

    # Резервный или быстрый поиск по уже сохраненным товарам в PostgreSQL
    db_items = (
        db.query(ItemDB)
        .filter(ItemDB.name.ilike(f"%{clean_query}%"))
        .order_by(ItemDB.price.asc())
        .all()
    )

    formatted_items = [
        {
            "id": item.id,
            "title": item.name,
            "shop": item.shop_name,
            "price": item.price,
            "product_url": item.product_url,
            "image_url": item.image_url,
            "rating": item.rating,
            "reviews_count": item.reviews_count,
        }
        for item in db_items
    ]

    return {
        "query": clean_query,
        "total_found": len(formatted_items),
        "best_price": formatted_items if formatted_items else None,
        "items": formatted_items,
    }


@app.get("/items")
def get_all_saved_items(limit: int = 50, db: Session = Depends(get_db)):
    db_items = db.query(ItemDB).order_by(ItemDB.id.desc()).limit(limit).all()
    return [
        {
            "id": item.id,
            "title": item.name,
            "shop": item.shop_name,
            "price": item.price,
            "product_url": item.product_url,
            "image_url": item.image_url,
            "rating": item.rating,
            "reviews_count": item.reviews_count,
        }
        for item in db_items
    ]
