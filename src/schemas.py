from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=60, pattern=r"^[A-Za-z0-9_.-]+$")
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email_shape(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or value.startswith("@") or value.endswith("@") or "." not in value.split("@", 1)[-1]:
            raise ValueError("Adresse email invalide")
        return value


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @model_validator(mode="before")
    @classmethod
    def accept_legacy_identifier(cls, value):
        if isinstance(value, dict) and "username" not in value and "username_or_email" in value:
            value = {**value, "username": value["username_or_email"]}
        return value


class LoginUserOut(BaseModel):
    id: int
    username: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: LoginUserOut


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: str
    role: str


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class CategoryUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    category_id: int
    unit: str = Field(min_length=1, max_length=50)
    active: bool = True


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    category_id: int | None = None
    unit: str | None = Field(default=None, min_length=1, max_length=50)
    active: bool | None = None


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    category_id: int
    unit: str
    active: bool


class MarketCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    area: str = Field(default="", max_length=160)
    zone: str = Field(default="", max_length=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    active: bool = True


class MarketUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    area: str | None = Field(default=None, max_length=160)
    zone: str | None = Field(default=None, max_length=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    active: bool | None = None


class MarketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    area: str
    zone: str
    latitude: float | None
    longitude: float | None
    active: bool


class PriceCreate(BaseModel):
    product_id: int
    market_id: int
    price: float = Field(gt=0, le=1_000_000_000)
    observed_at: datetime
    source_note: str = Field(min_length=1, max_length=2000)

    @field_validator("source_note")
    @classmethod
    def validate_source_note(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("La source ou la note est obligatoire")
        return value


class PriceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    product_id: int
    market_id: int
    contributor_id: int
    price: float
    observed_at: datetime
    source_note: str
    status: str
    created_at: datetime


class RejectRequest(BaseModel):
    reason: str = Field(min_length=2, max_length=2000)
