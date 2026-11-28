from datetime import datetime, timezone, timedelta
from decimal import Decimal
from fastapi import FastAPI, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload
from src.database import Base, engine, get_db
from src.models import User, Category, Product, Market, PriceRecord, PriceReview, AuditLog
from src.schemas import (UserCreate, LoginRequest, TokenResponse, UserOut, CategoryCreate, CategoryOut,
                        ProductCreate, ProductUpdate, ProductOut, MarketCreate, MarketUpdate, MarketOut, PriceCreate, PriceOut, RejectRequest, CategoryUpdate)
from src.security import hash_password, verify_password, create_access_token
from src.dependencies import current_user, contributor, admin
from src.config import settings


app = FastAPI(title="SunuPrix API", version="1.0.0", description="API de consultation et comparaison des prix observés. Les données de démonstration sont fictives.")


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "service": "sunuprix-backend"}


@app.post("/api/auth/register", response_model=UserOut, status_code=201, tags=["auth"])
def register(payload: UserCreate, db: Session = Depends(get_db)):
    if db.scalar(select(User).where((User.username == payload.username) | (User.email == payload.email))):
        raise HTTPException(409, "Username ou email déjà utilisé")
    user = User(username=payload.username, email=payload.email.lower(), password_hash=hash_password(payload.password), role="CONTRIBUTOR")
    db.add(user); db.commit(); db.refresh(user)
    return user


@app.post("/api/auth/login", response_model=TokenResponse, tags=["auth"])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where((User.username == payload.username_or_email) | (User.email == payload.username_or_email.lower())))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Identifiants incorrects")
    token, expires = create_access_token(user.id, user.role)
    return TokenResponse(access_token=token, expires_in=expires)


@app.get("/api/categories", response_model=list[CategoryOut], tags=["catalogue"])
def categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.name)).all()


@app.get("/api/products", response_model=list[ProductOut], tags=["catalogue"])
def products(category_id: int | None = None, q: str | None = None, active: bool = True, db: Session = Depends(get_db)):
    stmt = select(Product).where(Product.active == active)
    if category_id is not None: stmt = stmt.where(Product.category_id == category_id)
    if q and q.strip(): stmt = stmt.where(Product.name.ilike(f"%{q.strip()}%"))
    return db.scalars(stmt.order_by(Product.name)).all()


@app.get("/api/markets", response_model=list[MarketOut], tags=["catalogue"])
def markets(active: bool = True, db: Session = Depends(get_db)):
    return db.scalars(select(Market).where(Market.active == active).order_by(Market.name)).all()


def _record_out(record: PriceRecord, db: Session):
    product = record.product
    market = record.market
    age_days = (datetime.now(timezone.utc) - (record.observed_at.replace(tzinfo=timezone.utc) if record.observed_at.tzinfo is None else record.observed_at)).days
    reliability = "FRESH" if age_days <= 7 else ("RECENT" if age_days <= settings.stale_after_days else "STALE")
    return {"id": record.id, "product_id": record.product_id, "market_id": record.market_id,
            "contributor_id": record.contributor_id, "product": product.name, "market": market.name,
            "area": market.area, "zone": market.zone, "price": float(record.price), "unit": product.unit,
            "observed_at": record.observed_at, "source_note": record.source_note, "status": record.status,
            "created_at": record.created_at, "reliability": reliability, "age_days": max(age_days, 0)}

@app.get("/api/prices", tags=["prices"])
def public_prices(product_id: int | None = None, market_id: int | None = None, limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    stmt = select(PriceRecord).options(joinedload(PriceRecord.product), joinedload(PriceRecord.market)).where(PriceRecord.status == "APPROVED")
    if product_id is not None: stmt = stmt.where(PriceRecord.product_id == product_id)
    if market_id is not None: stmt = stmt.where(PriceRecord.market_id == market_id)
    stmt = stmt.order_by(PriceRecord.observed_at.desc()).offset(offset).limit(limit)
    return [_record_out(r, db) for r in db.scalars(stmt).all()]


@app.get("/api/prices/compare/{product_id}", tags=["prices"])
def compare_prices(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product or not product.active: raise HTTPException(404, "Produit introuvable")
    records = db.scalars(select(PriceRecord).options(joinedload(PriceRecord.market), joinedload(PriceRecord.product)).where(PriceRecord.product_id == product_id, PriceRecord.status == "APPROVED").order_by(PriceRecord.price.asc(), PriceRecord.observed_at.desc())).all()
    observations = [_record_out(r, db) for r in records]
    return {"product": {"id": product.id, "name": product.name, "unit": product.unit}, "observations": observations,
            "lowest_observation": observations[0] if observations else None,
            "notice": "Prix observés et datés; ils ne garantissent pas le prix actuel."}


@app.get("/api/prices/search", tags=["prices"])
def search_prices(q: str = Query(min_length=1), db: Session = Depends(get_db)):
    if not q.strip():
        raise HTTPException(422, "Le terme de recherche ne peut pas être vide")
    products_found = db.scalars(select(Product).where(Product.active == True, Product.name.ilike(f"%{q.strip()}%"))).all()  # noqa: E712
    out = []
    for product in products_found:
        records = db.scalars(select(PriceRecord).options(joinedload(PriceRecord.product), joinedload(PriceRecord.market)).where(PriceRecord.product_id == product.id, PriceRecord.status == "APPROVED").order_by(PriceRecord.price)).all()
        out.append({"product": {"id": product.id, "name": product.name, "unit": product.unit}, "observations": [_record_out(r, db) for r in records], "lowest_observation": _record_out(records[0], db) if records else None})
    return {"query": q, "results": out}


@app.post("/api/prices", status_code=201, tags=["contributions"])
def submit_price(payload: PriceCreate, user: User = Depends(contributor), db: Session = Depends(get_db)):
    product = db.get(Product, payload.product_id); market = db.get(Market, payload.market_id)
    if not product or not product.active: raise HTTPException(422, "Produit inconnu ou inactif")
    if not market or not market.active: raise HTTPException(422, "Marché inconnu ou inactif")
    observed = payload.observed_at
    if observed.tzinfo is None: observed = observed.replace(tzinfo=timezone.utc)
    if observed > datetime.now(timezone.utc): raise HTTPException(422, "La date d'observation ne peut pas être future")
    dupe = db.scalar(select(PriceRecord).where(PriceRecord.product_id == payload.product_id, PriceRecord.market_id == payload.market_id, PriceRecord.contributor_id == user.id, PriceRecord.price == Decimal(str(payload.price)), func.date(PriceRecord.observed_at) == observed.date()))
    if dupe: raise HTTPException(409, "Doublon potentiel : observation déjà soumise")
    # Anomalies are flagged in response; submissions always remain pending for review.
    recent = db.scalars(select(PriceRecord.price).where(PriceRecord.product_id == payload.product_id, PriceRecord.market_id == payload.market_id, PriceRecord.status == "APPROVED", PriceRecord.observed_at >= datetime.now(timezone.utc) - timedelta(days=30))).all()
    anomaly = False
    if recent:
        avg = sum(float(p) for p in recent) / len(recent)
        anomaly = avg > 0 and abs(payload.price - avg) / avg * 100 > settings.anomaly_threshold_percent
    record = PriceRecord(product_id=payload.product_id, market_id=payload.market_id, contributor_id=user.id, price=Decimal(str(payload.price)), observed_at=observed, source_note=payload.source_note.strip(), status="PENDING")
    db.add(record); db.commit(); db.refresh(record)
    return {"id": record.id, "status": record.status, "message": "Observation soumise; elle sera visible après modération.", "anomaly_flag": anomaly}


@app.get("/api/me/prices", tags=["contributions"])
def my_prices(user: User = Depends(contributor), db: Session = Depends(get_db)):
    records = db.scalars(select(PriceRecord).options(joinedload(PriceRecord.product), joinedload(PriceRecord.market)).where(PriceRecord.contributor_id == user.id).order_by(PriceRecord.created_at.desc())).all()
    return [_record_out(r, db) for r in records]


@app.get("/api/admin/prices/pending", tags=["admin"])
def pending_prices(user: User = Depends(admin), db: Session = Depends(get_db)):
    records = db.scalars(select(PriceRecord).options(joinedload(PriceRecord.product), joinedload(PriceRecord.market), joinedload(PriceRecord.contributor)).where(PriceRecord.status == "PENDING").order_by(PriceRecord.created_at)).all()
    return [{**_record_out(r, db), "contributor_username": r.contributor.username} for r in records]


@app.post("/api/admin/prices/{price_id}/approve", tags=["admin"])
def approve_price(price_id: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    record = db.get(PriceRecord, price_id)
    if not record: raise HTTPException(404, "Observation introuvable")
    if record.status != "PENDING": raise HTTPException(409, "Cette observation n'est plus en attente")
    record.status = "APPROVED"
    review = PriceReview(price_record_id=record.id, admin_id=user.id, decision="APPROVED", reason="")
    db.add(review); db.add(AuditLog(actor_id=user.id, action="APPROVE_PRICE", entity="price_record", entity_id=record.id))
    db.commit()
    return {"id": record.id, "status": record.status, "message": "Observation approuvée"}


@app.post("/api/admin/prices/{price_id}/reject", tags=["admin"])
def reject_price(price_id: int, payload: RejectRequest, user: User = Depends(admin), db: Session = Depends(get_db)):
    record = db.get(PriceRecord, price_id)
    if not record: raise HTTPException(404, "Observation introuvable")
    if record.status != "PENDING": raise HTTPException(409, "Cette observation n'est plus en attente")
    record.status = "REJECTED"
    db.add(PriceReview(price_record_id=record.id, admin_id=user.id, decision="REJECTED", reason=payload.reason.strip()))
    db.add(AuditLog(actor_id=user.id, action="REJECT_PRICE", entity="price_record", entity_id=record.id, metadata_json='{"reason":"provided"}'))
    db.commit()
    return {"id": record.id, "status": record.status, "message": "Observation rejetée", "reason": payload.reason}


# Admin-only reference data endpoints for the MVP scope.
@app.post("/api/admin/categories", response_model=CategoryOut, status_code=201, tags=["admin-reference"])
def create_category(payload: CategoryCreate, user: User = Depends(admin), db: Session = Depends(get_db)):
    if db.scalar(select(Category).where(func.lower(Category.name) == payload.name.strip().lower())): raise HTTPException(409, "Catégorie déjà existante")
    item = Category(name=payload.name.strip()); db.add(item); db.commit(); db.refresh(item); return item

@app.post("/api/admin/products", response_model=ProductOut, status_code=201, tags=["admin-reference"])
def create_product(payload: ProductCreate, user: User = Depends(admin), db: Session = Depends(get_db)):
    if not db.get(Category, payload.category_id): raise HTTPException(422, "Catégorie inconnue")
    if db.scalar(select(Product).where(func.lower(Product.name) == payload.name.strip().lower())): raise HTTPException(409, "Produit déjà existant")
    item = Product(name=payload.name.strip(), category_id=payload.category_id, unit=payload.unit.strip(), active=payload.active); db.add(item); db.commit(); db.refresh(item); return item
@app.post("/api/admin/markets", response_model=MarketOut, status_code=201, tags=["admin-reference"])
def create_market(payload: MarketCreate, user: User = Depends(admin), db: Session = Depends(get_db)):
    if db.scalar(select(Market).where(func.lower(Market.name) == payload.name.strip().lower())): raise HTTPException(409, "Marché déjà existant")
    item = Market(**payload.model_dump()); db.add(item); db.commit(); db.refresh(item); return item


@app.patch("/api/admin/categories/{category_id}", response_model=CategoryOut, tags=["admin-reference"])
def update_category(category_id: int, payload: CategoryUpdate, user: User = Depends(admin), db: Session = Depends(get_db)):
    item = db.get(Category, category_id)
    if item is None:
        raise HTTPException(404, "Catégorie introuvable")
    name = payload.name.strip()
    if db.scalar(select(Category).where(func.lower(Category.name) == name.lower(), Category.id != category_id)):
        raise HTTPException(409, "Catégorie déjà existante")
    item.name = name
    db.add(AuditLog(actor_id=user.id, action="UPDATE_CATEGORY", entity="category", entity_id=item.id))
    db.commit(); db.refresh(item)
    return item


@app.delete("/api/admin/categories/{category_id}", status_code=204, tags=["admin-reference"])
def delete_category(category_id: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    item = db.get(Category, category_id)
    if item is None:
        raise HTTPException(404, "Catégorie introuvable")
    if db.scalar(select(Product.id).where(Product.category_id == category_id).limit(1)):
        raise HTTPException(409, "Cette catégorie contient encore des produits")
    db.add(AuditLog(actor_id=user.id, action="DELETE_CATEGORY", entity="category", entity_id=item.id))
    db.delete(item); db.commit()
    return None


@app.patch("/api/admin/products/{product_id}", response_model=ProductOut, tags=["admin-reference"])
def update_product(product_id: int, payload: ProductUpdate, user: User = Depends(admin), db: Session = Depends(get_db)):
    item = db.get(Product, product_id)
    if item is None:
        raise HTTPException(404, "Produit introuvable")
    data = payload.model_dump(exclude_unset=True)
    for required_field in ("name", "category_id", "unit"):
        if required_field in data and data[required_field] is None:
            raise HTTPException(422, f"{required_field} ne peut pas être null")
    if "category_id" in data and data["category_id"] is not None and not db.get(Category, data["category_id"]):
        raise HTTPException(422, "Catégorie inconnue")
    if "name" in data and data["name"] is not None and db.scalar(select(Product).where(func.lower(Product.name) == data["name"].strip().lower(), Product.id != product_id)):
        raise HTTPException(409, "Produit déjà existant")
    for key, value in data.items():
        if key == "name" and value is not None:
            value = value.strip()
        if key == "unit" and value is not None:
            value = value.strip()
        setattr(item, key, value)
    db.add(AuditLog(actor_id=user.id, action="UPDATE_PRODUCT", entity="product", entity_id=item.id))
    db.commit(); db.refresh(item)
    return item


@app.delete("/api/admin/products/{product_id}", response_model=ProductOut, tags=["admin-reference"])
def deactivate_product(product_id: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    item = db.get(Product, product_id)
    if item is None:
        raise HTTPException(404, "Produit introuvable")
    item.active = False
    db.add(AuditLog(actor_id=user.id, action="DEACTIVATE_PRODUCT", entity="product", entity_id=item.id))
    db.commit(); db.refresh(item)
    return item


@app.patch("/api/admin/markets/{market_id}", response_model=MarketOut, tags=["admin-reference"])
def update_market(market_id: int, payload: MarketUpdate, user: User = Depends(admin), db: Session = Depends(get_db)):
    item = db.get(Market, market_id)
    if item is None:
        raise HTTPException(404, "Marché introuvable")
    data = payload.model_dump(exclude_unset=True)
    for required_field in ("name", "area", "zone"):
        if required_field in data and data[required_field] is None:
            raise HTTPException(422, f"{required_field} ne peut pas être null")
    if "name" in data and data["name"] is not None and db.scalar(select(Market).where(func.lower(Market.name) == data["name"].strip().lower(), Market.id != market_id)):
        raise HTTPException(409, "Marché déjà existant")
    for key, value in data.items():
        if key in ("name", "area", "zone") and value is not None:
            value = value.strip()
        setattr(item, key, value)
    db.add(AuditLog(actor_id=user.id, action="UPDATE_MARKET", entity="market", entity_id=item.id))
    db.commit(); db.refresh(item)
    return item


@app.delete("/api/admin/markets/{market_id}", response_model=MarketOut, tags=["admin-reference"])
def deactivate_market(market_id: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    item = db.get(Market, market_id)
    if item is None:
        raise HTTPException(404, "Marché introuvable")
    item.active = False
    db.add(AuditLog(actor_id=user.id, action="DEACTIVATE_MARKET", entity="market", entity_id=item.id))
    db.commit(); db.refresh(item)
    return item
