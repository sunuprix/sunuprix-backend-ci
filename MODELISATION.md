# SunuPrix — Modélisation B1

## MCD (entités et cardinalités)
- CATEGORY (1) — (N) PRODUCT
- PRODUCT (1) — (N) PRICE_RECORD
- MARKET (1) — (N) PRICE_RECORD
- USER (1) — (N) PRICE_RECORD via contributor
- PRICE_RECORD (1) — (N) PRICE_REVIEW (historique des reviews)
- USER (1) — (N) PRICE_REVIEW via admin
- USER (0..1) — (N) AUDIT_LOG selon acteur

## Règle structurante
Un prix n'est pas une propriété du produit. Il est une observation datée et localisée. Un même produit peut donc avoir plusieurs relevés à des marchés et dates différents.

## Tables
### users
`id PK`, `username UNIQUE`, `email UNIQUE`, `password_hash`, `role`, `created_at`

### categories
`id PK`, `name UNIQUE`

### products
`id PK`, `name`, `category_id FK`, `unit`, `active`

### markets
`id PK`, `name`, `area`, `zone`, `latitude NULL`, `longitude NULL`, `active`

### price_records
`id PK`, `product_id FK`, `market_id FK`, `contributor_id FK`, `price NUMERIC(12,2) CHECK > 0`, `observed_at`, `source_note`, `photo_path NULL`, `status`, `created_at`

### price_reviews
`id PK`, `price_record_id FK`, `admin_id FK`, `decision`, `reason`, `reviewed_at`

### audit_log (option du cahier, incluse)
`id PK`, `actor_id nullable FK`, `action`, `entity`, `entity_id`, `timestamp`, `metadata_json`

## Photo
La photo est facultative. L'API accepte les images JPEG, PNG et WebP valides (5 Mo maximum), génère un nom aléatoire et stocke le fichier hors SQL. Seul ce nom est conservé dans `photo_path`; l'API émet une URL signée temporaire sans exposer le chemin local.


## Statuts
- PENDING : soumise, non publique
- APPROVED : visible publiquement
- REJECTED : rejetée, non publique


## Index proposés
- `products(category_id, name)` pour catalogue/filtre
- `price_records(product_id, market_id, observed_at, status)` pour comparaison/filtrage
- Index sur username/email, nom produit, market name et status pour accès courant.

## Diagramme ER (Mermaid)
```mermaid
erDiagram
 CATEGORY ||--o{ PRODUCT : classifies
 PRODUCT ||--o{ PRICE_RECORD : observed_for
 MARKET ||--o{ PRICE_RECORD : observed_at
 USER ||--o{ PRICE_RECORD : contributes
 PRICE_RECORD ||--o{ PRICE_REVIEW : review_history
 USER ||--o{ PRICE_REVIEW : reviews_as_admin
 USER ||--o{ AUDIT_LOG : acts
```
