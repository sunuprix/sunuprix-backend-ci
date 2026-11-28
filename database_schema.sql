-- SunuPrix PostgreSQL schema. Mirrors SQLAlchemy models in src/models.py.
-- Demo values, if seeded, are fictitious and never guaranteed current.
CREATE TABLE users (
  id SERIAL PRIMARY KEY,
  username VARCHAR(60) NOT NULL UNIQUE,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(20) NOT NULL DEFAULT 'CONTRIBUTOR' CHECK (role IN ('CONTRIBUTOR', 'ADMIN')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_users_username ON users(username);
CREATE INDEX ix_users_email ON users(email);

CREATE TABLE categories (
  id SERIAL PRIMARY KEY,
  name VARCHAR(120) NOT NULL UNIQUE
);
CREATE INDEX ix_categories_name ON categories(name);

CREATE TABLE products (
  id SERIAL PRIMARY KEY,
  name VARCHAR(160) NOT NULL,
  category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
  unit VARCHAR(50) NOT NULL,
  active BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE INDEX ix_products_name ON products(name);
CREATE INDEX ix_products_category_id ON products(category_id);
CREATE INDEX ix_products_category_name ON products(category_id, name);

CREATE TABLE markets (
  id SERIAL PRIMARY KEY,
  name VARCHAR(160) NOT NULL,
  area VARCHAR(160) NOT NULL DEFAULT '',
  zone VARCHAR(100) NOT NULL DEFAULT '',
  latitude DOUBLE PRECISION CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
  longitude DOUBLE PRECISION CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180),
  active BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE INDEX ix_markets_name ON markets(name);

CREATE TABLE price_records (
  id SERIAL PRIMARY KEY,
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
  market_id INTEGER NOT NULL REFERENCES markets(id) ON DELETE RESTRICT,
  contributor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  price NUMERIC(12,2) NOT NULL CHECK (price > 0),
  observed_at TIMESTAMPTZ NOT NULL,
  source_note TEXT NOT NULL DEFAULT '',
  status VARCHAR(20) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_price_records_product_id ON price_records(product_id);
CREATE INDEX ix_price_records_market_id ON price_records(market_id);
CREATE INDEX ix_price_records_contributor_id ON price_records(contributor_id);
CREATE INDEX ix_price_records_observed_at ON price_records(observed_at);
CREATE INDEX ix_price_records_status ON price_records(status);
CREATE INDEX ix_price_records_product_market_observed_status
  ON price_records(product_id, market_id, observed_at, status);

CREATE TABLE price_reviews (
  id SERIAL PRIMARY KEY,
  price_record_id INTEGER NOT NULL REFERENCES price_records(id) ON DELETE CASCADE,
  admin_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  decision VARCHAR(20) NOT NULL CHECK (decision IN ('APPROVED', 'REJECTED')),
  reason TEXT NOT NULL DEFAULT '',
  reviewed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_price_reviews_price_record_id ON price_reviews(price_record_id);

CREATE TABLE audit_log (
  id SERIAL PRIMARY KEY,
  actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  action VARCHAR(100) NOT NULL,
  entity VARCHAR(100) NOT NULL,
  entity_id INTEGER,
  timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX ix_audit_log_actor_id ON audit_log(actor_id);
-- No photo/photo_path column by project decision.
