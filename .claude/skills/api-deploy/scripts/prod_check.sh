#!/usr/bin/env bash
# Vérification « prêt pour la prod » d'une API déployée, en LECTURE SEULE (aucune donnée écrite).
#   bash prod_check.sh https://api.example.com [--health /api/health] [--ready /api/ready]
#        [--login /api/v1/auth/login] [--demo-email alice@example.com] [--demo-password motdepasse123]
#        [--skip-ratelimit] [--allow-docs]
# Code de sortie = nombre de contrôles bloquants en échec (0 = OK).
set -u
BASE="${1:?usage : prod_check.sh BASE_URL [options]}"; shift
BASE="${BASE%/}"
HEALTH=/api/health; READY=""; LOGIN=/api/v1/auth/login
DEMO_EMAIL=alice@example.com; DEMO_PW=motdepasse123; RL=1; DOCS=0
while [ $# -gt 0 ]; do case "$1" in
  --health) HEALTH="$2"; shift;; --ready) READY="$2"; shift;; --login) LOGIN="$2"; shift;;
  --demo-email) DEMO_EMAIL="$2"; shift;; --demo-password) DEMO_PW="$2"; shift;;
  --skip-ratelimit) RL=0;; --allow-docs) DOCS=1;; *) echo "option inconnue : $1"; exit 2;; esac; shift; done

FAIL=0; WARN=0
code() { curl -s -o /dev/null -m 15 -w "%{http_code}" "$@"; }
ok()   { printf "  \033[32mOK\033[0m    %s\n" "$1"; }
ko()   { printf "  \033[31mÉCHEC\033[0m %s (%s)\n" "$1" "$2"; FAIL=$((FAIL+1)); }
warn() { printf "  \033[33mÀ VOIR\033[0m %s (%s)\n" "$1" "$2"; WARN=$((WARN+1)); }

echo "Vérification de $BASE"
c=$(code "$BASE$HEALTH"); [ "$c" = 200 ] && ok "health $HEALTH répond 200" || ko "health $HEALTH" "reçu $c"
if [ -n "$READY" ]; then c=$(code "$BASE$READY"); [ "$c" = 200 ] && ok "readiness $READY (base joignable)" || ko "readiness $READY" "reçu $c"; fi

case "$BASE" in https://*)
  h=$(curl -s -o /dev/null -m 15 -w "%{http_code} %{redirect_url}" "http://${BASE#https://}$HEALTH")
  case "$h" in 30[1278]\ https://*) ok "HTTP redirige vers HTTPS";; *) warn "redirection HTTP→HTTPS" "reçu $h";; esac;;
*) ko "HTTPS" "l'URL n'est pas en https";; esac

if [ "$DOCS" = 0 ]; then for p in /docs /redoc /openapi.json; do
  c=$(code "$BASE$p"); [ "$c" = 404 ] && ok "$p fermé" || ko "$p exposé" "reçu $c (passer --allow-docs si c'est voulu)"; done; fi

c=$(code -X POST "$BASE$LOGIN" -H 'Content-Type: application/json' -d "{\"email\":\"$DEMO_EMAIL\",\"password\":\"$DEMO_PW\"}")
[ "$c" = 200 ] && ko "compte de démo actif ($DEMO_EMAIL)" "le seed a été chargé en prod" || ok "compte de démo inactif (reçu $c)"

hdr=$(curl -sI -m 15 "$BASE$HEALTH" | tr -d '\r' | tr 'A-Z' 'a-z')
for h in strict-transport-security x-content-type-options; do
  echo "$hdr" | grep -q "^$h:" && ok "en-tête $h" || warn "en-tête $h absent" "à poser par l'appli ou le proxy"; done
echo "$hdr" | grep -q "^server: uvicorn" && warn "en-tête server: uvicorn" "ajouter --no-server-header" || ok "pas de fuite de version serveur"

c=$(code -H 'Host: evil.example' "$BASE$HEALTH")
case "$c" in 400|421|403|404) ok "Host inconnu refusé ($c)";; *) warn "Host inconnu accepté" "reçu $c, poser TrustedHostMiddleware/ALLOWED_HOSTS";; esac

if [ "$RL" = 1 ]; then
  n=0; for i in $(seq 25); do c=$(code -X POST "$BASE$LOGIN" -H 'Content-Type: application/json' -d '{"email":"nobody@invalid.test","password":"wrong-password"}'); [ "$c" = 429 ] && n=$((n+1)); done
  [ "$n" -gt 0 ] && ok "rate limit sur $LOGIN ($n × 429 sur 25)" || ko "pas de rate limit sur $LOGIN" "0 × 429 sur 25 essais"
fi

echo "Résultat : $FAIL bloquant(s), $WARN point(s) à voir"
exit "$FAIL"
