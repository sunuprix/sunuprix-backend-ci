from getpass import getpass
from sqlalchemy import select
from src.database import SessionLocal, Base, engine
from src.models import User
from src.security import hash_password

Base.metadata.create_all(bind=engine)
db = SessionLocal()
try:
    username = input("Admin username: ").strip()
    email = input("Admin email: ").strip().lower()
    password = getpass("Admin password (min. 8 chars): ")
    if len(password) < 8:
        raise SystemExit("Mot de passe trop court (8 caractères minimum).")
    if db.scalar(select(User).where((User.username == username) | (User.email == email))):
        raise SystemExit("Cet username ou email existe déjà.")
    user = User(username=username, email=email, password_hash=hash_password(password), role="ADMIN")
    db.add(user); db.commit()
    print("Compte ADMIN créé. Gardez les identifiants hors du dépôt.")
finally:
    db.close()
