"""Charge les prix officiels du Bulletin mensuel ANSD de juillet 2026 (idempotent).

Source : ANSD, Bulletin mensuel des statistiques économiques et financières, juillet 2026.
  - tableaux I.2-1 à I.2-12 : prix de détail moyens mensuels par région (source primaire : CSAR) ;
  - tableau IV.2-2 : prix moyens à la consommation dans l'agglomération de Dakar (ANSD).
Chaque ligne du fichier CSV est une moyenne mensuelle de juillet 2026, enregistrée comme observation
APPROVED, avec le tableau d'origine dans source_note. Aucune valeur n'est inventée : les cases du
bulletin marquées « - » (valeur non disponible) n'ont pas été importées.

Usage :
    python -m src.seed_ansd                 # ajoute les prix officiels
    python -m src.seed_ansd --purge-fictive # supprime d'abord les données fictives de seed_demo
"""
import csv
import secrets
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from src.database import Base, engine, SessionLocal
from src.models import Category, Market, PriceRecord, Product, User
from src.security import hash_password

CSV_PATH = Path(__file__).parent / "data" / "ansd_prix_juillet_2026.csv"
SOURCE_USER = "ansd_source"
FICTIVE_PRODUCTS = ["Riz brisé", "Mil", "Maïs", "Farine de blé", "Pâtes alimentaires", "Huile végétale", "Sucre",
                    "Sel", "Oignon", "Pomme de terre", "Carotte", "Lait en poudre"]
FICTIVE_MARKETS = ["Sandaga", "Tilène", "Castors", "Thiaroye", "Marché Pikine"]
FICTIVE_CATEGORIES = ["Céréales", "Huiles et condiments", "Légumes", "Produits laitiers"]


def purge_fictive(db):
    """Supprime les observations fictives de seed_demo, puis le catalogue fictif devenu inutilisé."""
    records = db.scalars(select(PriceRecord).where(PriceRecord.source_note.like("DONNÉE FICTIVE%"))).all()
    for record in records:
        db.delete(record)
    db.flush()
    removed = {"observations": len(records), "produits": 0, "marchés": 0, "catégories": 0}
    for model, names, key in ((Product, FICTIVE_PRODUCTS, "produits"), (Market, FICTIVE_MARKETS, "marchés")):
        for item in db.scalars(select(model).where(model.name.in_(names))).all():
            if not item.price_records:
                db.delete(item)
                removed[key] += 1
    db.flush()
    for item in db.scalars(select(Category).where(Category.name.in_(FICTIVE_CATEGORIES))).all():
        if not item.products:
            db.delete(item)
            removed["catégories"] += 1
    db.flush()
    return removed


def main(purge: bool) -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if purge:
            print("Suppression des données fictives :", purge_fictive(db))
        source_user = db.scalar(select(User).where(User.username == SOURCE_USER))
        if source_user is None:
            source_user = User(username=SOURCE_USER, email=f"{SOURCE_USER}@sunuprix.invalid",
                               password_hash=hash_password(secrets.token_urlsafe(32)), role="CONTRIBUTOR")
            db.add(source_user)
            db.flush()
        categories, products, markets = {}, {}, {}
        created = skipped = 0
        with CSV_PATH.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                category = categories.get(row["categorie"]) or db.scalar(select(Category).where(Category.name == row["categorie"]))
                if category is None:
                    category = Category(name=row["categorie"])
                    db.add(category)
                    db.flush()
                categories[row["categorie"]] = category
                product = products.get(row["produit"]) or db.scalar(select(Product).where(Product.name == row["produit"]))
                if product is None:
                    product = Product(name=row["produit"], category_id=category.id, unit=row["unite"], active=True)
                    db.add(product)
                    db.flush()
                products[row["produit"]] = product
                market = markets.get(row["marche"]) or db.scalar(select(Market).where(Market.name == row["marche"]))
                if market is None:
                    market = Market(name=row["marche"], area=row["region"], zone=row["zone"],
                                    latitude=float(row["latitude"]), longitude=float(row["longitude"]), active=True)
                    db.add(market)
                    db.flush()
                markets[row["marche"]] = market
                observed = datetime.fromisoformat(row["date_observation"]).replace(hour=12, tzinfo=timezone.utc)
                exists = db.scalar(select(PriceRecord.id).where(
                    PriceRecord.product_id == product.id, PriceRecord.market_id == market.id,
                    PriceRecord.observed_at == observed, PriceRecord.contributor_id == source_user.id))
                if exists:
                    skipped += 1
                    continue
                db.add(PriceRecord(product_id=product.id, market_id=market.id, contributor_id=source_user.id,
                                   price=Decimal(row["prix_fcfa"]), observed_at=observed,
                                   source_note=row["source"], status="APPROVED"))
                created += 1
        db.commit()
        print(f"Seed ANSD terminé : {created} prix officiels ajoutés, {skipped} déjà présents.")
    finally:
        db.close()


if __name__ == "__main__":
    main(purge="--purge-fictive" in sys.argv)
