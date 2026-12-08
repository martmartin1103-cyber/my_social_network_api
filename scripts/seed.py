"""
Remplit la base locale avec les données de démonstration (scénario de la collection Postman).

Usage : python -m scripts.seed          (refuse si la base contient déjà des utilisateurs)
        python -m scripts.seed --reset  (vide la base avant)
"""
import os
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Le scénario enchaîne plus de 100 requêtes en interne : pas de rate limiting ici
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from scripts.scenario import run  # noqa: E402


def main() -> None:
    if "--reset" in sys.argv:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.query(User).count():
            sys.exit("La base contient déjà des données : relancez avec --reset pour la vider.")
    with TestClient(app) as client:
        results = run(client, verbose=True)
    print(f"\n{len(results)} requêtes exécutées. Comptes de démo (mot de passe : motdepasse123) :")
    print("  alice@example.com · bob@example.com · carol@example.com")


if __name__ == "__main__":
    main()
