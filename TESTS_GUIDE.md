# Guide de test local SunuPrix Backend

Ce guide accompagne l'archive B1. Les tests automatisés ont été exécutés sur SQLite en mémoire. Le test avec PostgreSQL doit être fait sur votre machine/environnement de groupe.


## 1. Prérequis
- Python 3.11 ou 3.12 recommandé
- Git
- PostgreSQL pour le test d'intégration réel (SQLite est utilisé par pytest)

## 2. Ouvrir le projet
Dans PowerShell, placer le dossier `sunuprix_backend_bundle` dans le dossier de travail, puis :

```powershell
cd sunuprix_backend_bundle
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```
Si l'activation est bloquée par PowerShell, utilisez pour cette session :
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 3. Configurer l'environnement
```powershell
Copy-Item .env.example .env
```
- Pour démarrer sans PostgreSQL, conservez le mode SQLite par défaut.
- Pour PostgreSQL, modifiez `DATABASE_URL` dans `.env` et utilisez une base locale dédiée.
- Changez `JWT_SECRET` en une chaîne longue et aléatoire. Ne committez jamais `.env`.

## 4. Exécuter les tests automatisés
```powershell
pytest -v
```
Résultat attendu: la suite de tests doit se terminer par `passed`. Si une erreur apparaît, copiez tout le message d'erreur, pas seulement la dernière ligne.

## 5. Démarrer le backend
```powershell
uvicorn src.main:app --reload --port 8000
```
Gardez ce terminal ouvert. Naviguez vers:
- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

Health doit retourner HTTP 200 et un JSON indiquant `status: ok`.

## 6. Ajouter les données fictives
Dans un second terminal (dans le même dossier, environnement activé):
```powershell
python -m src.seed_demo
```
Le seed crée 4 catégories, 12 produits, 5 marchés et jusqu'à 60 relevés fictifs. Réexécuter le seed ne doit pas créer de doublons dans les observations si elles existent déjà.


## 7. Créer un administrateur local
```powershell
python -m src.create_admin
```
Choisissez un identifiant, une adresse email et un mot de passe local. Ne partagez pas les identifiants dans les captures, Trello ou GitHub.


## 8. Vérifications Swagger (parcours conseillé)
1. `GET /health` — 200.
2. `GET /api/categories` — catégories.
3. `GET /api/products` — catalogue; tester `category_id` et `q`.
4. `GET /api/markets` — marchés.
5. `POST /api/auth/register` — créer un compte contributor avec username, email, password; ne pas envoyer de rôle ADMIN.
6. `POST /api/auth/login` — utiliser `username_or_email` et `password`; copier le `access_token`.
7. Cliquer **Authorize** dans Swagger et coller le token (sans écrire `Bearer` si Swagger l'ajoute automatiquement).
8. `POST /api/prices` — soumettre product_id, market_id, prix positif, date ISO non future et source_note. La réponse doit être `PENDING`.
9. `GET /api/me/prices` — vérifier que la contribution apparaît pour ce compte.
10. Se connecter avec le token Admin obtenu via le compte créé par `python -m src.create_admin`.
11. `GET /api/admin/prices/pending` — la contribution doit apparaître.
12. Tester `POST /api/admin/prices/{id}/approve` — la contribution devient APPROVED et visible dans `/api/prices` et le comparateur.
13. Refaire une contribution, puis tester le rejet avec `POST /api/admin/prices/{id}/reject` et un motif. REJECTED ne doit pas apparaître dans l'API publique.
14. `GET /api/prices/compare/{product_id}` — observations approuvées triées du prix le plus bas au plus élevé; `lowest_observation` doit correspondre à la première.
15. `GET /api/prices/search?q=Riz` — recherche de produits, avec uniquement relevés approuvés.


## 9. Avant la Pull Request
- [ ] `pytest -v` passe.
- [ ] `/health` répond 200.
- [ ] `/docs` s'ouvre.
- [ ] Les parcours contribution/approbation/rejet ont été vérifiés.
- [ ] Pas de `.env`, token, mot de passe ou secret dans Git.
- [ ] Structure conservée: `src/main.py`, `tests/`, `requirements.txt` à la racine.
- [ ] Ne pas modifier Dockerfile ou CI B3 sans accord.
- [ ] Commit sur une branche feature, push, puis Pull Request; jamais de push direct sur main.
