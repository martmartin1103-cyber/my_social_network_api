# Choisir la plateforme

Prix et quotas indicatifs (décembre 2026) : à revérifier sur les pages tarifaires au moment du choix.

| Option | Runtime | Base | TLS | Scaling | Coût/mois | Complexité | Gabarits du skill |
|---|---|---|---|---|---|---|---|
| **A1** Render free + Postgres gratuit (Neon, Supabase) | Docker | Postgres managé, quota limité | fourni | aucun (mise en veille, ~30 s de démarrage à froid) | 0 € | faible | `platforms/render.yaml`, `github/deploy-render.yml` |
| **A2** Fly.io, 1 machine + volume | Docker | SQLite sur volume ou Postgres | fourni | manuel | 0 à 5 € | faible à moyenne | `platforms/fly.toml`, `docker-compose.sqlite.yml` |
| **B1** Google Cloud Run + Cloud SQL ou Neon | conteneur serverless | Postgres managé | fourni | automatique, scale-to-zero | 10 à 40 € | moyenne | `github/deploy-cloudrun.yml` |
| **B2** Render ou Railway payant + Postgres managé | Docker | Postgres avec sauvegardes | fourni | instances | 15 à 40 € | faible | `platforms/render.yaml` (plan payant, `preDeployCommand`) |
| **B3** Azure Container Apps, AWS App Runner/ECS + base managée | conteneur | managé | fourni | automatique | 30 à 80 € | moyenne à élevée (IAM, réseau) | Dockerfile + CI, config à écrire |
| **B4** VPS + docker compose + Caddy | compose | Postgres auto-hébergé | Caddy (Let's Encrypt) | vertical | 5 à 10 € | élevée en exploitation | `docker-compose.postgres.yml` |

## Matrice de décision (pondérations par défaut, à ajuster avec l'utilisateur)

| Critère | Poids A (démo) | Poids B (prod) | A1 | A2 | B1 | B2 | B4 |
|---|---|---|---|---|---|---|---|
| Coût | 35 % | 15 % | 5 | 4 | 3 | 3 | 4 |
| Simplicité | 30 % | 20 % | 5 | 4 | 3 | 5 | 2 |
| Fiabilité et sauvegardes | 10 % | 30 % | 2 | 3 | 5 | 4 | 2 |
| Scaling | 5 % | 15 % | 1 | 3 | 5 | 3 | 2 |
| Portabilité | 20 % | 20 % | 4 | 5 | 5 | 4 | 5 |
| **Score** | | | **A 4,30** / B 3,30 | A 4,05 / B 3,75 | A 3,70 / **B 4,30** | A 3,90 / B 3,90 | A 3,30 / B 2,90 |

Score = somme(poids × note). Recalculer après tout changement de poids ou de note.

Recommandation par défaut : **A1** pour une démo ou une soutenance, **B1** pour une petite équipe en production (**B2** si l'équipe ne veut pas de GCP). La même image Docker sert partout : changer de plateforme ne coûte que la config d'hébergement.

## Règles qui ne dépendent pas de la plateforme
- Disque éphémère (Render free, Cloud Run, la plupart des PaaS) : SQLite y est **perdue à chaque redéploiement**. SQLite seulement avec un volume persistant **et** une seule instance **et** un seul worker.
- Workers = nombre de vCPU quand la connexion hache des mots de passe (CPU) ; ensuite ajouter des instances, pas des workers.
- Secrets dans le coffre de la plateforme (Render env, Fly secrets, Secret Manager, Key Vault), jamais dans l'image, le dépôt ou un `render.yaml` en clair.
- Images taguées par SHA de commit : le rollback revient à redéployer le tag précédent ; sauvegarde de la base **avant** toute migration.
- Supervision minimale : sonde d'uptime sur le health (UptimeRobot, Better Stack), suivi d'erreurs (Sentry), logs de la plateforme.

## Questions à poser avant de choisir
1. Budget mensuel maximal et durée de vie (soutenance ponctuelle ou service durable) ?
2. Données réelles (RGPD, hébergement en UE) ou seulement des comptes de démo ?
3. Compte cloud ou crédits existants (GCP, Azure for Students, AWS), contrainte d'entreprise ?
4. Domaine personnalisé ? Valeur de `PUBLIC_BASE_URL` ?
5. Charge attendue et tolérance au démarrage à froid ?
6. Dépôt et image publics ou privés ?
7. Qui assure l'exploitation (mises à jour, astreinte) ? Si personne, exclure le VPS.
8. Objectifs de restauration (perte de données tolérée, délai) et durée de rétention des sauvegardes ?
