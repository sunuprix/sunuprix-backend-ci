# SunuPrix — cartes Trello proposées pour le Backend B1

Les cartes ne passent en **Terminé** qu'après code intégré, tests exécutés et résultat vérifié. Aucune photo ni donnée sensible ne doit être ajoutée.


## B1-01 — Modélisation et schéma PostgreSQL
- [ ] Valider MCD/MLD et cardinalités
- [ ] Définir PK/FK, contraintes et index
- [ ] Tables users, categories, products, markets, price_records, price_reviews, audit_log
- [ ] SQL/schema et documentation MODELISATION.md
- [ ] Confirmer que photo/photo_path n'existent pas
- Validation: schéma créé sur DB locale et contraintes vérifiées

## B1-02 — Connexion DB et configuration backend
- [ ] Structure src/main.py, src/, tests/, requirements.txt conservée
- [ ] Configuration via variables d'environnement
- [ ] Connexion SQLAlchemy PostgreSQL et mode SQLite de test
- [ ] GET /health répond 200
- Validation: démarrage local et health check

## B1-03 — Catalogue, catégories et marchés
- [ ] GET /api/categories
- [ ] GET /api/products (filtre q et category_id)
- [ ] GET /api/markets
- [ ] Admin create/update/delete catégorie
- [ ] Admin create/update/deactivate produit
- [ ] Admin create/update/deactivate marché
- [ ] Données fictives 12 produits / 5 marchés / catégories
- Validation: endpoints testés, catalogue filtre correctement

## B1-04 — Recherche et comparaison des observations
- [ ] GET /api/prices (APPROVED uniquement, filtres/pagination)
- [ ] GET /api/prices/search?q=...
- [ ] GET /api/prices/compare/{product_id}
- [ ] Tri ascendant par prix
- [ ] lowest_observation renvoyé
- [ ] Dates, marché, unité, source et fraîcheur exposés
- Validation: pending/rejected jamais exposés; plus bas prix correct

## B1-05 — Authentification et autorisations
- [ ] POST /api/auth/register (CONTRIBUTOR uniquement)
- [ ] POST /api/auth/login
- [ ] Hash de mot de passe
- [ ] Token bearer JWT
- [ ] Routes privées protégées
- [ ] Admin créé par procédure de bootstrap, jamais par registration
- Validation: login, mauvais mot de passe, anonyme, rôle admin/contributor

## B1-06 — Soumission et validation automatique des prix
- [ ] POST /api/prices réservé contributeur
- [ ] Produit et marché existants/actifs
- [ ] Prix strictement positif
- [ ] Date non future
- [ ] source_note
- [ ] Détection de doublon potentiel
- [ ] Signalement anomalie par seuil configurable
- [ ] Nouveau relevé PENDING
- Validation: soumission valide et invalides testées

## B1-07 — Suivi contributeur et modération admin
- [ ] GET /api/me/prices
- [ ] GET /api/admin/prices/pending
- [ ] Approve: statut APPROVED et audit/review
- [ ] Reject: motif obligatoire, statut REJECTED et audit/review
- [ ] Statuts terminaux protégés contre re-review
- Validation: seuls APPROVED visibles dans l'API publique

## B1-08 — Tests, documentation et PR
- [ ] Tests pytest des endpoints et règles métier
- [ ] Vérifier génération OpenAPI/Swagger
- [ ] README commandes et configuration
- [ ] .env.example sans secret réel
- [ ] CI backend compatible (requirements à la racine, import src.main:app)
- [ ] Branch feature et PR, pas de push direct main
- Validation: tests verts, PR ouverte, captures/logs attachés à Trello
