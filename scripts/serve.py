"""
Lance l'API en HTTPS (étape 5).

Usage : python -m scripts.serve [--host 127.0.0.1] [--port 8443] [--reload]

Génère au besoin un certificat auto-signé (scripts/gen_cert.py), puis démarre uvicorn avec TLS.
Le navigateur affichera un avertissement (certificat non reconnu) : normal pour un certificat de test.
Avec curl : `curl --cacert certs/cert.pem https://127.0.0.1:8443/api/health` (ou `-k` pour ignorer).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402

from app.config import SSL_CERTFILE, SSL_KEYFILE  # noqa: E402
from scripts.gen_cert import generate  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Lance l'API en HTTPS")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()

    cert, key = ROOT / SSL_CERTFILE, ROOT / SSL_KEYFILE
    if generate(cert, key):
        print(f"Certificat auto-signé créé : {SSL_CERTFILE}")

    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        ssl_certfile=str(cert),
        ssl_keyfile=str(key),
        server_header=False,  # n'annonce pas « uvicorn » (équivalent de x-powered-by désactivé)
        date_header=False,
    )


if __name__ == "__main__":
    main()
