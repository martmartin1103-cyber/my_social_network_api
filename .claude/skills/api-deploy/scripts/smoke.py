#!/usr/bin/env python3
"""Test de fumée d'une API déployée.

  python smoke.py https://staging.example.com --health /api/health
  python smoke.py http://127.0.0.1:8000 --scenario scripts.scenario:STEPS --i-know-this-writes-data

Sans --scenario : contrôle en lecture seule (health, temps de réponse).
Avec --scenario : rejoue une liste d'étapes (attributs name, method, path, body, as_user, save,
expect, also_ok, comme scripts/scenario.py) contre l'URL avec httpx. Le scénario ÉCRIT des
données : réservé au local, au staging ou à un environnement éphémère, d'où le drapeau
obligatoire --i-know-this-writes-data.
"""
import argparse
import importlib
import re
import sys
import time

import httpx

VAR = re.compile(r"\{\{(\w+)\}\}")


def resolve(v, env):
    if isinstance(v, str):
        m = VAR.fullmatch(v)
        return env[m.group(1)] if m else VAR.sub(lambda x: str(env[x.group(1)]), v)
    if isinstance(v, dict):
        return {k: resolve(x, env) for k, x in v.items()}
    if isinstance(v, list):
        return [resolve(x, env) for x in v]
    return v


def extract(d, path):
    for p in path.split("."):
        d = d[int(p)] if p.lstrip("-").isdigit() else d[p]
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base_url")
    ap.add_argument("--health", default="/api/health")
    ap.add_argument("--scenario", help="module:ATTR d'une liste d'étapes")
    ap.add_argument("--i-know-this-writes-data", action="store_true")
    ap.add_argument("--max-ms", type=int, default=1500, help="temps de réponse maximal du health")
    a = ap.parse_args()

    c = httpx.Client(base_url=a.base_url.rstrip("/"), timeout=30, follow_redirects=False)
    t = time.perf_counter()
    r = c.get(a.health)
    ms = (time.perf_counter() - t) * 1000
    print(f"health {a.health} -> {r.status_code} en {ms:.0f} ms")
    if r.status_code != 200 or ms > a.max_ms:
        sys.exit(1)
    if not a.scenario:
        return
    if not a.i_know_this_writes_data:
        sys.exit("refusé : le scénario écrit des données. Ajoute --i-know-this-writes-data (jamais en production).")

    sys.path.insert(0, ".")
    mod, _, attr = a.scenario.partition(":")
    steps = getattr(importlib.import_module(mod), attr)
    env, fails = {}, 0
    for s in steps:
        h = {"Authorization": f"Bearer {env['token_' + s.as_user]}"} if getattr(s, "as_user", None) else {}
        body = resolve(s.body, env) if s.body is not None else None
        r = c.request(s.method, resolve(s.path, env), json=body, headers=h)
        exp = s.expect or (200 if s.path.endswith("/login") else {"POST": 201, "DELETE": 204}.get(s.method, 200))
        ok = r.status_code in (exp, *getattr(s, "also_ok", ()))
        fails += not ok
        if not ok:
            print(f"ÉCHEC {s.name} : {r.status_code} (attendu {exp}) {r.text[:200]}")
        elif r.status_code < 300 and s.save:
            data = r.json()
            for k, p in s.save.items():
                env[k] = extract(data, p)
    print(f"scénario : {len(steps) - fails}/{len(steps)} étapes conformes")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
