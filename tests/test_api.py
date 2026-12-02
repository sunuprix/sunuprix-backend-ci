import os
from decimal import Decimal
from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from src.database import Base, get_db
from src.main import app

@pytest.fixture()
def client():
    test_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=test_engine)
    def override_db():
        db = TestSession()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as c:
        yield c, TestSession
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def seed(client):
    c, Session = client
    from src.models import User, Category, Product, Market
    from src.security import hash_password
    db = Session()
    admin_user = User(username="admin", email="admin@test.local", password_hash=hash_password("AdminPass123!"), role="ADMIN")
    contributor = User(username="contrib", email="contrib@test.local", password_hash=hash_password("ContribPass123!"), role="CONTRIBUTOR")
    category = Category(name="Céréales")
    market = Market(name="Sandaga", area="Dakar", zone="Centre", latitude=14.67, longitude=-17.43)
    db.add_all([admin_user, contributor, category, market]); db.commit(); db.refresh(category); db.refresh(market); db.refresh(admin_user); db.refresh(contributor)
    product = Product(name="Riz test", category_id=category.id, unit="kg")
    db.add(product); db.commit(); db.refresh(product)
    ids = {"admin": admin_user.id, "contributor": contributor.id, "product": product.id, "market": market.id}
    db.close(); return ids


def token(c, user, password):
    response = c.post("/api/auth/login", json={"username": user, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_health_and_public_catalog(client):
    c, _ = client
    assert c.get("/health").status_code == 200
    ids = seed(client)
    assert len(c.get("/api/categories").json()) == 1
    assert c.get("/api/products").json()[0]["id"] == ids["product"]
    assert c.get("/api/markets").json()[0]["name"] == "Sandaga"


def test_submit_pending_then_admin_approve_and_public_compare(client):
    c, Session = client; ids = seed(client)
    contrib_token = token(c, "contrib", "ContribPass123!")
    admin_token = token(c, "admin", "AdminPass123!")
    payload = {"product_id": ids["product"], "market_id": ids["market"], "price": 1000, "observed_at": datetime.now(timezone.utc).isoformat(), "source_note": "Observation fictive test"}
    submitted = c.post("/api/prices", json=payload, headers={"Authorization": f"Bearer {contrib_token}"})
    assert submitted.status_code == 201, submitted.text
    rec_id = submitted.json()["id"]
    assert submitted.json()["status"] == "PENDING"
    assert c.get("/api/prices").json() == []
    approved_response = c.post(f"/api/admin/prices/{rec_id}/approve", headers={"Authorization": f"Bearer {admin_token}"})
    assert approved_response.status_code == 200, approved_response.text
    assert approved_response.json()["reason"] is None
    public = c.get(f"/api/prices/compare/{ids['product']}").json()
    assert len(public["observations"]) == 1
    assert public["lowest_observation"]["price"] == 1000.0
    from src.models import AuditLog, PriceReview
    db = Session()
    assert db.query(PriceReview).filter_by(price_record_id=rec_id, decision="APPROVED").count() == 1
    assert db.query(AuditLog).filter_by(action="APPROVE_PRICE", entity_id=rec_id).count() == 1
    db.close()


def test_anonymous_submit_and_non_admin_moderation_forbidden(client):
    c, _ = client; ids = seed(client)
    payload = {"product_id": ids["product"], "market_id": ids["market"], "price": 500, "observed_at": datetime.now(timezone.utc).isoformat(), "source_note": "test"}
    assert c.post("/api/prices", json=payload).status_code == 401
    contributor_token = token(c, "contrib", "ContribPass123!")
    submission = c.post("/api/prices", json=payload, headers={"Authorization": f"Bearer {contributor_token}"})
    assert submission.status_code == 201
    pending = c.get("/api/admin/prices/pending", headers={"Authorization": f"Bearer {token(c, 'admin', 'AdminPass123!')}"}).json()[0]
    assert pending["contributor_username"] == "contrib"
    assert isinstance(pending["alerts"], list)
    assert pending["photo_url"] is None
    assert c.get("/api/admin/prices/pending", headers={"Authorization": f"Bearer {contributor_token}"}).status_code == 403
    admin_token = token(c, "admin", "AdminPass123!")
    assert c.post("/api/prices", json=payload, headers={"Authorization": f"Bearer {admin_token}"}).status_code == 403


def test_duplicate_submission_rejected(client):
    c, _ = client; ids = seed(client)
    contrib_token = token(c, "contrib", "ContribPass123!")
    payload = {"product_id": ids["product"], "market_id": ids["market"], "price": 1200, "observed_at": datetime.now(timezone.utc).isoformat(), "source_note": "dup test"}
    assert c.post("/api/prices", json=payload, headers={"Authorization": f"Bearer {contrib_token}"}).status_code == 201
    assert c.post("/api/prices", json=payload, headers={"Authorization": f"Bearer {contrib_token}"}).status_code == 409


def test_search_and_rejection(client):
    c, Session = client; ids = seed(client)
    contributor_token = token(c, "contrib", "ContribPass123!")
    admin_token = token(c, "admin", "AdminPass123!")
    payload = {"product_id": ids["product"], "market_id": ids["market"], "price": 900, "observed_at": datetime.now(timezone.utc).isoformat(), "source_note": "test rejection"}
    record_id = c.post("/api/prices", json=payload, headers={"Authorization": f"Bearer {contributor_token}"}).json()["id"]
    response = c.post(f"/api/admin/prices/{record_id}/reject", json={"reason": "Motif test"}, headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    assert c.get("/api/prices/search?q=Riz").json()[0]["id"] == ids["product"]
    from src.models import AuditLog, PriceReview
    db = Session()
    assert db.query(PriceReview).filter_by(price_record_id=record_id, decision="REJECTED", reason="Motif test").count() == 1
    assert db.query(AuditLog).filter_by(action="REJECT_PRICE", entity_id=record_id).count() == 1
    db.close()


def test_register_always_creates_contributor_and_password_is_hashed(client):
    c, Session = client
    response = c.post("/api/auth/register", json={"username":"newuser", "email":"NEW@TEST.LOCAL", "password":"StrongPass123!"})
    assert response.status_code == 201, response.text
    assert response.json()["role"] == "CONTRIBUTOR"
    db = Session()
    from src.models import User
    user = db.scalar(__import__('sqlalchemy').select(User).where(User.username == "newuser"))
    assert user.password_hash != "StrongPass123!"
    db.close()


def test_future_price_is_rejected(client):
    c, _ = client; ids = seed(client)
    contributor_token = token(c, "contrib", "ContribPass123!")
    payload = {"product_id": ids["product"], "market_id": ids["market"], "price": 1000,
               "observed_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(), "source_note": "test"}
    response = c.post("/api/prices", json=payload, headers={"Authorization": f"Bearer {contributor_token}"})
    assert response.status_code == 422


def test_rejected_record_never_appears_in_public_prices(client):
    c, _ = client; ids = seed(client)
    contributor_token = token(c, "contrib", "ContribPass123!")
    admin_token = token(c, "admin", "AdminPass123!")
    payload = {"product_id": ids["product"], "market_id": ids["market"], "price": 750,
               "observed_at": datetime.now(timezone.utc).isoformat(), "source_note": "test rejection"}
    record_id = c.post("/api/prices", json=payload, headers={"Authorization": f"Bearer {contributor_token}"}).json()["id"]
    assert c.post(f"/api/admin/prices/{record_id}/reject", json={"reason":"Prix non vérifiable"}, headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200
    assert c.get("/api/prices").json() == []
    assert c.get(f"/api/prices/compare/{ids['product']}").json()["observations"] == []


def test_search_rejects_blank_query_and_openapi_is_available(client):
    c, _ = client
    assert c.get("/api/prices/search?q=%20%20").status_code == 422
    assert c.get("/openapi.json").status_code == 200
    assert "/api/prices/compare/{product_id}" in c.get("/openapi.json").json()["paths"]


def test_registration_never_grants_admin_and_email_login_is_case_insensitive(client):
    c, _ = client
    response = c.post("/api/auth/register", json={
        "username": "newmember", "email": "NewMember@example.test", "password": "StrongPass123!", "role": "ADMIN"
    })
    assert response.status_code == 201, response.text
    assert response.json()["role"] == "CONTRIBUTOR"
    login_response = c.post("/api/auth/login", json={"username_or_email": "NEWMEMBER@example.test", "password": "StrongPass123!"})
    # Email lookup is normalized; usernames remain case-sensitive by design.
    assert login_response.status_code == 200, login_response.text
    assert login_response.json()["user"] == {"id": response.json()["id"], "username": "newmember", "role": "CONTRIBUTOR"}
    assert login_response.json()["token_type"] == "bearer"


def test_multipart_photo_submission_is_validated_and_returns_enriched_records(client, tmp_path, monkeypatch):
    from io import BytesIO
    from PIL import Image
    from src.config import settings
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    c, _ = client; ids = seed(client)
    auth = {"Authorization": f"Bearer {token(c, 'contrib', 'ContribPass123!')}"}
    image = BytesIO()
    Image.new("RGB", (2, 2), "red").save(image, format="PNG")
    data = {"product_id": str(ids["product"]), "market_id": str(ids["market"]), "price": "500",
            "observed_at": datetime.now(timezone.utc).isoformat(), "source_note": "Ticket de caisse"}
    response = c.post("/api/prices", data=data, files={"photo": ("preuve.bin", image.getvalue(), "application/octet-stream")}, headers=auth)
    assert response.status_code == 201, response.text
    record = c.get("/api/me/prices", headers=auth).json()[0]
    assert record["product_name"] == "Riz test"
    assert record["market_name"] == "Sandaga"
    assert record["photo_url"].startswith("/api/photos/")
    assert "PHOTO" in record["reliability_labels"]
    photo = c.get(record["photo_url"])
    assert photo.status_code == 200
    assert photo.headers["content-type"] == "image/png"
    invalid = c.post("/api/prices", data={**data, "price": "501"}, files={"photo": ("bad.png", b"not an image", "image/png")}, headers=auth)
    assert invalid.status_code == 422
    oversized = c.post("/api/prices", data={**data, "price": "502"}, files={"photo": ("large.png", b"x" * (5 * 1024 * 1024 + 1), "image/png")}, headers=auth)
    assert oversized.status_code == 413


def test_search_returns_products_with_optional_category_filter(client):
    c, _ = client; ids = seed(client)
    assert [p["id"] for p in c.get("/api/prices/search?q=Riz&category_id=1").json()] == [ids["product"]]
    assert c.get("/api/prices/search?q=Riz&category_id=999").json() == []


def test_comparison_is_approved_only_sorted_and_has_lowest(client):
    c, Session = client; ids = seed(client)
    from src.models import PriceRecord
    db = Session()
    base = datetime.now(timezone.utc)
    db.add_all([
        PriceRecord(product_id=ids["product"], market_id=ids["market"], contributor_id=ids["contributor"], price=Decimal("2000"), observed_at=base, source_note="approved higher", status="APPROVED"),
        PriceRecord(product_id=ids["product"], market_id=ids["market"], contributor_id=ids["contributor"], price=Decimal("800"), observed_at=base-timedelta(hours=1), source_note="approved lowest", status="APPROVED"),
        PriceRecord(product_id=ids["product"], market_id=ids["market"], contributor_id=ids["contributor"], price=Decimal("100"), observed_at=base, source_note="pending excluded", status="PENDING"),
    ])
    db.commit(); db.close()
    response = c.get(f"/api/prices/compare/{ids['product']}")
    assert response.status_code == 200
    data = response.json()
    assert [item["price"] for item in data["observations"]] == [800.0, 2000.0]
    assert data["lowest_observation"]["price"] == 800.0


def test_invalid_price_future_date_and_unknown_market_rejected(client):
    c, _ = client; ids = seed(client)
    contributor_token = token(c, "contrib", "ContribPass123!")
    auth = {"Authorization": f"Bearer {contributor_token}"}
    base = {"product_id": ids["product"], "market_id": ids["market"], "observed_at": datetime.now(timezone.utc).isoformat(), "source_note": "test"}
    assert c.post("/api/prices", json={**base, "price": -1}, headers=auth).status_code == 422
    assert c.post("/api/prices", json={**base, "price": 100, "observed_at": (datetime.now(timezone.utc)+timedelta(days=1)).isoformat()}, headers=auth).status_code == 422
    assert c.post("/api/prices", json={**base, "market_id": 999999, "price": 100}, headers=auth).status_code == 422


def test_admin_can_manage_reference_data_and_deactivate_market(client):
    c, _ = client; seed(client)
    admin_token = token(c, "admin", "AdminPass123!")
    auth = {"Authorization": f"Bearer {admin_token}"}
    category_response = c.post("/api/admin/categories", json={"name": "Boissons"}, headers=auth)
    assert category_response.status_code == 201, category_response.text
    category_id = category_response.json()["id"]
    assert c.patch(f"/api/admin/categories/{category_id}", json={"name": "Boissons non alcoolisées"}, headers=auth).status_code == 200
    product_response = c.post("/api/admin/products", json={"name": "Eau", "category_id": category_id, "unit": "bouteille"}, headers=auth)
    assert product_response.status_code == 201, product_response.text
    product_id = product_response.json()["id"]
    assert c.patch(f"/api/admin/products/{product_id}", json={"active": False}, headers=auth).status_code == 200
    market_response = c.post("/api/admin/markets", json={"name": "Marché Test", "area": "Dakar", "zone": "Test"}, headers=auth)
    assert market_response.status_code == 201, market_response.text
    market_id = market_response.json()["id"]
    assert c.delete(f"/api/admin/markets/{market_id}", headers=auth).status_code == 200
    assert market_id not in [market["id"] for market in c.get("/api/markets").json()]


def test_openapi_has_core_api_contract_paths(client):
    c, _ = client
    paths = c.get("/openapi.json").json()["paths"]
    expected = ["/health", "/api/products", "/api/categories", "/api/markets", "/api/prices",
                "/api/prices/compare/{product_id}", "/api/prices/search", "/api/auth/login",
                "/api/prices", "/api/me/prices", "/api/admin/prices/pending",
                "/api/admin/prices/{price_id}/approve", "/api/admin/prices/{price_id}/reject"]
    for path in expected:
        assert path in paths, f"Route missing from OpenAPI: {path}"
    assert "multipart/form-data" in paths["/api/prices"]["post"]["requestBody"]["content"]
