"""Insert fictional SunuPrix catalogue and 45 sample observations (idempotent)."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import secrets

from sqlalchemy import select, func

from src.database import Base, engine, SessionLocal
from src.models import Category, Product, Market, User, PriceRecord
from src.security import hash_password

Base.metadata.create_all(bind=engine)
db = SessionLocal()
try:
    category_names = ["Céréales", "Huiles et condiments", "Légumes", "Produits laitiers"]
    categories = {}
    for name in category_names:
        item = db.scalar(select(Category).where(Category.name == name))
        if item is None:
            item = Category(name=name)
            db.add(item)
            db.flush()
        categories[name] = item

    product_specs = [
        ("Riz brisé", "Céréales", "kg"), ("Mil", "Céréales", "kg"),
        ("Maïs", "Céréales", "kg"), ("Farine de blé", "Céréales", "kg"),
        ("Pâtes alimentaires", "Céréales", "paquet"),
        ("Huile végétale", "Huiles et condiments", "litre"),
        ("Sucre", "Huiles et condiments", "kg"),
        ("Sel", "Huiles et condiments", "kg"),
        ("Oignon", "Légumes", "kg"), ("Pomme de terre", "Légumes", "kg"),
        ("Carotte", "Légumes", "kg"), ("Lait en poudre", "Produits laitiers", "paquet"),
    ]
    products = []
    for name, category_name, unit in product_specs:
        item = db.scalar(select(Product).where(Product.name == name))
        if item is None:
            item = Product(name=name, category_id=categories[category_name].id, unit=unit, active=True)
            db.add(item)
            db.flush()
        products.append(item)

    market_specs = [
        ("Sandaga", "Dakar", "Centre-ville", 14.670, -17.432),
        ("Tilène", "Dakar", "Médina", 14.681, -17.443),
        ("Castors", "Dakar", "Grand Dakar", 14.703, -17.451),
        ("Thiaroye", "Pikine", "Banlieue Est", 14.737, -17.286),
        ("Marché Pikine", "Pikine", "Banlieue", 14.754, -17.392),
    ]
    markets = []
    for name, area, zone, lat, lon in market_specs:
        item = db.scalar(select(Market).where(Market.name == name))
        if item is None:
            item = Market(name=name, area=area, zone=zone, latitude=lat, longitude=lon, active=True)
            db.add(item)
            db.flush()
        markets.append(item)

    contributor = db.scalar(select(User).where(User.username == "demo_contributor"))
    if contributor is None:
        contributor = User(username="demo_contributor", email="demo_contributor@sunuprix.invalid",
                           password_hash=hash_password(secrets.token_urlsafe(32)), role="CONTRIBUTOR")
        db.add(contributor)
        db.flush()

    existing = db.scalar(select(func.count(PriceRecord.id))) or 0
    if existing == 0:
        # 12 products x 5 markets = 60 fictional observations; statuses demonstrate workflow.
        for p_index, product in enumerate(products):
            base_price = Decimal(500 + p_index * 375)
            for m_index, market in enumerate(markets):
                price = base_price + Decimal((m_index - 2) * (25 + p_index * 3))
                status = "PENDING" if (p_index + m_index) % 9 == 0 else ("REJECTED" if (p_index + m_index) % 13 == 0 else "APPROVED")
                db.add(PriceRecord(
                    product_id=product.id, market_id=market.id, contributor_id=contributor.id,
                    price=max(price, Decimal("1.00")),
                    observed_at=datetime.now(timezone.utc) - timedelta(days=(p_index + m_index) % 24),
                    source_note="DONNÉE FICTIVE — démonstration académique uniquement",
                    status=status,
                ))
    db.commit()
    print("Seed SunuPrix terminé : catalogue de démonstration et jusqu'à 60 observations fictives.")
finally:
    db.close()
