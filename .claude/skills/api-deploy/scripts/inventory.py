#!/usr/bin/env python3
"""Inventaire de déploiement d'un dépôt d'API (lecture seule).

  python .claude/skills/api-deploy/scripts/inventory.py [racine] [--json]

Détecte : langage et framework, point d'entrée ASGI/WSGI, variables d'environnement lues (avec
leur valeur par défaut), base de données, migrations, endpoints de santé, scripts de seed,
tests, conteneurisation, CI, fichiers sensibles suivis par git. Sert d'entrée commune aux
sous-agents d'analyse : ils partent des mêmes faits.
"""
import json
import os
import re
import subprocess
import sys

SKIP = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", "dist", "build", ".claude"}


def files(root):
    for d, dirs, fs in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP]
        for f in fs:
            yield os.path.relpath(os.path.join(d, f), root)


def read(root, rel):
    try:
        return open(os.path.join(root, rel), encoding="utf-8", errors="ignore").read()
    except OSError:
        return ""


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = os.path.abspath(args[0] if args else ".")
    allf = sorted(files(root))
    py = [f for f in allf if f.endswith(".py")]
    inv = {"root": root, "files": len(allf)}

    reqs = read(root, "requirements.txt") + read(root, "pyproject.toml")
    pkg = read(root, "package.json")
    fw = [n for n, pat in [("fastapi", r"\bfastapi\b"), ("flask", r"\bflask\b"), ("django", r"\bdjango\b"),
                           ("starlette", r"\bstarlette\b")] if re.search(pat, reqs, re.I)]
    if pkg:
        fw += [n for n in ("express", "fastify", "@nestjs/core", "next") if f'"{n}"' in pkg]
    inv["language"] = "python" if py else ("node" if pkg else "inconnu")
    inv["frameworks"] = fw
    inv["pinned_dependencies"] = bool(re.search(r"==\d", reqs))
    inv["dev_deps_mixed_in_runtime"] = bool(re.search(r"^(pytest|httpx|black|ruff|mypy)\b", read(root, "requirements.txt"), re.M))
    inv["servers"] = [n for n in ("uvicorn", "gunicorn", "hypercorn", "daphne") if re.search(rf"\b{n}\b", reqs, re.I)]
    inv["db_drivers"] = [n for n in ("psycopg", "psycopg2", "asyncpg", "pymysql", "mysqlclient", "aiosqlite") if re.search(rf"\b{n}\b", reqs, re.I)]

    entry, envs, health, create_all, cors, mw = [], {}, [], [], False, []
    for f in py:
        src = read(root, f)
        for m in re.finditer(r"^(\w+)\s*=\s*(FastAPI|Flask|Starlette)\(", src, re.M):
            entry.append(f"{f[:-3].replace(os.sep, '.')}:{m.group(1)}")
        for m in re.finditer(r"(?:os\.getenv|os\.environ\.get)\(\s*[\"'](\w+)[\"'](?:\s*,\s*([^)]+))?\)", src):
            envs.setdefault(m.group(1), {"default": (m.group(2) or "").strip()[:80] or None, "where": []})["where"].append(f)
        for m in re.finditer(r"os\.environ\[\s*[\"'](\w+)[\"']\s*\]", src):
            envs.setdefault(m.group(1), {"default": None, "where": []})["where"].append(f)
        for m in re.finditer(r"@\w+\.get\(\s*[\"']([^\"']*(health|ready|live|status)[^\"']*)[\"']", src):
            health.append(f"{m.group(1)} ({f})")
        if "create_all(" in src:
            create_all.append(f)
        cors |= "CORSMiddleware" in src
        mw += [n for n in ("TrustedHostMiddleware", "HTTPSRedirectMiddleware", "GZipMiddleware", "SlowAPI", "Limiter") if n in src]
    inv["entrypoints"] = sorted(set(entry))
    inv["env_vars"] = envs
    inv["hardcoded_secret_defaults"] = [k for k, v in envs.items() if re.search(r"SECRET|PASSWORD|PRIVATE|(_KEY|_TOKEN)$", k) and v["default"]]
    inv["health_endpoints"] = health
    inv["schema_created_at_startup"] = create_all
    inv["migrations"] = [d for d in ("alembic", "migrations", "alembic.ini") if os.path.exists(os.path.join(root, d))]
    inv["docs_exposed_by_default"] = any("FastAPI(" in read(root, f) and "docs_url" not in read(root, f) for f in py)
    inv["cors"] = cors
    inv["security_middlewares"] = sorted(set(mw))
    inv["rate_limiting"] = bool(re.search(r"slowapi|ratelimit|limiter", reqs, re.I))
    dburl = envs.get("DATABASE_URL", {}).get("default") or ""
    inv["default_database"] = "sqlite" if "sqlite" in dburl else (dburl or "non détecté")
    inv["seed_scripts"] = [f for f in allf if re.search(r"(seed|fixture|demo)", os.path.basename(f), re.I) and f.endswith((".py", ".js", ".sql"))]
    inv["start_scripts_reset_data"] = [f for f in ("start.sh", "start.bat", "Procfile") if re.search(r"--reset|drop_all|seed", read(root, f))]
    inv["tests"] = {"files": [f for f in allf if re.match(r"(tests?/|.*test_.*\.py$)", f)][:50], "runner": "pytest" if "pytest" in reqs else None}
    inv["container"] = [f for f in allf if os.path.basename(f) in ("Dockerfile", "docker-compose.yml", "compose.yaml", ".dockerignore")]
    inv["platform_configs"] = [f for f in allf if os.path.basename(f) in ("render.yaml", "fly.toml", "app.yaml", "railway.json", "Procfile", "vercel.json")]
    inv["ci"] = [f for f in allf if f.startswith(".github/workflows/") or f in (".gitlab-ci.yml", "azure-pipelines.yml")]
    inv["devcontainer"] = os.path.exists(os.path.join(root, ".devcontainer"))
    try:
        tracked = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True).stdout.split()
        inv["sensitive_tracked_files"] = [f for f in tracked if re.search(r"(^|/)\.env$|\.db$|\.sqlite3?$|\.pem$|id_rsa", f)]
        inv["git_remote"] = subprocess.run(["git", "-C", root, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    except OSError:
        pass

    if "--json" in sys.argv:
        print(json.dumps(inv, ensure_ascii=False, indent=1))
        return
    print(f"# Inventaire de déploiement : {os.path.basename(root)}\n")
    for k, v in inv.items():
        if k == "env_vars":
            print("- env_vars :")
            for name, d in v.items():
                print(f"    - {name} (défaut : {d['default']}) — {', '.join(sorted(set(d['where'])))}")
        else:
            print(f"- {k} : {v}")


if __name__ == "__main__":
    main()
