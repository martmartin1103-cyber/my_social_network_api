"""
Génère un certificat SSL auto-signé pour tester l'API en HTTPS en local (étape 5).

Usage : python -m scripts.gen_cert            (ne fait rien si le certificat existe déjà)
        python -m scripts.gen_cert --force    (régénère)

Crée certs/key.pem (clé privée, à ne jamais publier) et certs/cert.pem (certificat valable 1 an
pour localhost et 127.0.0.1). Équivalent de :
  openssl req -x509 -newkey rsa:2048 -nodes -keyout certs/key.pem -out certs/cert.pem -days 365 -subj "/CN=localhost"
"""
import ipaddress
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).resolve().parent.parent


def generate(cert_path: Path, key_path: Path, force: bool = False) -> bool:
    if cert_path.exists() and key_path.exists() and not force:
        return False
    cert_path.parent.mkdir(parents=True, exist_ok=True)

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "My Social Networks API (dev)"),
    ])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)  # auto-signé : émetteur = sujet
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName("localhost"),
                x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                x509.IPAddress(ipaddress.ip_address("::1")),
            ]),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )

    key_path.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    ))
    try:
        key_path.chmod(0o600)  # lisible par le seul propriétaire
    except OSError:
        pass
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return True


def main() -> None:
    from app.config import SSL_CERTFILE, SSL_KEYFILE

    created = generate(ROOT / SSL_CERTFILE, ROOT / SSL_KEYFILE, force="--force" in sys.argv)
    print(("Certificat créé : " if created else "Certificat déjà présent : ") + SSL_CERTFILE)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    main()
