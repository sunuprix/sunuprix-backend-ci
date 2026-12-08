# SunuPrix — Backend B1

API REST FastAPI + PostgreSQL pour consulter et comparer des observations de prix dans les marchés sénégalais. Les données de démonstration sont explicitement fictives. Les photos facultatives sont validées, stockées hors SQL sous un nom généré et servies avec un lien signé temporaire.

## Compatibilité avec le dépôt d'équipe / CI B3

- Entrée ASGI : `src.main:app`
- Application : `src/main.py`
- Tests : `tests/`
- Dépendances : `requirements.txt` à la racine
- Health check conservé : `GET /health`
- Ne pas déplacer ces éléments ni modifier Dockerfile/workflows sans coordination avec B3.

## Installation locale (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Modifier `.env` pour PostgreSQL local. Exemple :

```env
DATABASE_URL=postgresql+psycopg://sunuprix_user:mot_de_passe@localhost:5432/sunuprix
JWT_SECRET=une_cle_aleatoire_longue_et_privee
JWT_ALGORITHM=HS256
ACCESS_TOKEN_MINUTES=480
ANOMALY_THRESHOLD_PERCENT=40
STALE_AFTER_DAYS=30
```

Pour un premier test sans PostgreSQL, conserver `sqlite:///./sunuprix.db` (valeur par défaut). En environnement équipe/CI, utiliser PostgreSQL.

## Lancer l'API

```powershell
uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
```

- Swagger : http://127.0.0.1:8000/docs
- OpenAPI JSON : http://127.0.0.1:8000/openapi.json
- Health : http://127.0.0.1:8000/health

## Modélisation et création DB

Le MCD/MLD, cardinalités, contraintes et index sont documentés dans `MODELISATION.md`. Le schéma PostgreSQL de référence est `database_schema.sql`. Au démarrage, SQLAlchemy crée les tables absentes (`create_all`); pour un déploiement évolutif, prévoir Alembic avant les changements de schéma futurs.

## Données de démonstration

Après configuration de la base :

```powershell
python -m src.seed_demo
```

Le seed est idempotent pour les référentiels et n'ajoute les observations que si la table des observations est vide. Il crée 12 produits, 5 marchés et jusqu'à 60 observations fictives de statuts variés. Le compte contributeur de démonstration est créé avec un mot de passe hashé généré aléatoirement (non communiqué); créez un compte de test via /api/auth/register pour vos essais. Ne pas utiliser ces prix comme données réelles.

## Créer le premier administrateur

```powershell
python -m src.create_admin
```

Le script demande username, email et mot de passe. Une inscription publique crée toujours un compte `CONTRIBUTOR`; aucun payload public ne peut attribuer le rôle ADMIN.

## Tests

```powershell
pytest -q
```

Les tests utilisent SQLite en mémoire et remplacent la dépendance DB; ils ne nécessitent pas un serveur PostgreSQL. Les tests PostgreSQL de déploiement doivent aussi être effectués dans l'environnement de l'équipe.

Les uploads sont enregistrés dans `UPLOAD_DIR` (par défaut `uploads/`, exclu de Git). En production, configurez ce chemin vers un volume de fichiers persistant et sauvegardé.

## Contrat API implémenté

| Méthode | Route | Accès | Fonction |
|---|---|---|---|
| GET | `/health` | Public | Sonde CI/Kubernetes |
| GET | `/api/products` | Public | Catalogue, filtre `category_id`, recherche `q` |
| GET | `/api/categories` | Public | Catégories |
| GET | `/api/markets` | Public | Marchés |
| GET | `/api/prices` | Public | Observations APPROVED uniquement |
| GET | `/api/prices/compare/{product_id}` | Public | Comparaison APPROVED triée par prix croissant + plus bas relevé |
| GET | `/api/prices/search?q=...&category_id=...` | Public | Recherche de produits, filtrable par catégorie |
| POST | `/api/auth/register` | Public | Inscription CONTRIBUTOR seulement |
| POST | `/api/auth/login` | Public | Connexion et émission JWT |
| POST | `/api/prices` | Contributor | Soumission PENDING, contrôles prix/date/produit/marché/doublon/anomalie et photo multipart facultative |
| GET | `/api/me/prices` | Contributor | Ses observations et statuts |
| GET | `/api/admin/prices/pending` | Admin | File de modération |
| POST | `/api/admin/prices/{id}/approve` | Admin | Approbation et audit |
| POST | `/api/admin/prices/{id}/reject` | Admin | Rejet avec motif et audit |
| POST | `/api/admin/categories` | Admin | Ajouter catégorie |
| PATCH | `/api/admin/categories/{id}` | Admin | Renommer catégorie |
| DELETE | `/api/admin/categories/{id}` | Admin | Supprimer si aucun produit lié |
| POST | `/api/admin/products` | Admin | Ajouter produit |
| PATCH | `/api/admin/products/{id}` | Admin | Modifier produit |
| DELETE | `/api/admin/products/{id}` | Admin | Désactiver produit (soft delete) |
| POST | `/api/admin/markets` | Admin | Ajouter marché |
| PATCH | `/api/admin/markets/{id}` | Admin | Modifier marché |
| DELETE | `/api/admin/markets/{id}` | Admin | Désactiver marché (soft delete) |

### Règles métier importantes

- Lecture publique sans connexion; contribution et modération protégées par JWT et rôle côté serveur.
- Les prix doivent être strictement positifs; les dates futures sont refusées.
- Produit et marché doivent exister et être actifs.
- Doublon potentiel même produit/marché/contributeur/prix/date → HTTP 409.
- Une variation importante par rapport aux relevés APPROVED récents est signalée (`anomaly_flag`) sans auto-approbation ni suppression.
- Toute contribution commence en `PENDING`; seuls les relevés `APPROVED` sont publics.
- Comparaison d'un même produit entre marchés; prix croissant; date, unité, marché, source et fraîcheur sont renvoyés.
- Les prix sont datés et ne sont jamais présentés comme garantis ou officiels.
- Les photos acceptées sont JPEG, PNG ou WebP valides (5 Mo maximum); seuls les identifiants de fichiers sont enregistrés en base.

## CI / GitHub

La CI du dépôt d'équipe doit installer `requirements.txt`, exécuter `pytest`, puis construire et publier l'image uniquement si les tests passent. Les secrets Docker Hub et les secrets de déploiement restent dans GitHub Secrets/Kubernetes Secrets, jamais dans le dépôt. Cette livraison ne modifie pas les workflows ni le Dockerfile de B3.

## Liens du projet
- Backend : https://github.com/sunuprix/sunuprix-backend-ci
- Frontend : https://github.com/sunuprix/sunuprix-frontend-ci
- Déploiement : https://github.com/sunuprix/sunuprix-deployment-cd
- Image backend : https://hub.docker.com/r/dijachou/sunuprix-backend
- Image frontend : https://hub.docker.com/r/dijachou/sunuprix-frontend
- Tableau Trello : https://trello.com/b/EIsQVfoG/sunuprix-projet-devops-l3-big-data
