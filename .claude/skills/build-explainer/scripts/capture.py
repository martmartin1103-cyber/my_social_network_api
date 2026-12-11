#!/usr/bin/env python3
"""Rejoue un scénario métier contre une API et enregistre les VRAIES requêtes et réponses.

Deux cibles possibles :
  --app module:attr     appli ASGI importée et appelée en mémoire (fastapi.testclient.TestClient)
  --base-url URL        API déjà lancée (httpx)

Deux sources de scénario :
  --scenario fichier.json   liste d'étapes (voir references/explainer-schema.md, section « Scénario »)
  --python module:ATTR      liste d'objets Python avec les attributs name, method, path, body,
                            as_user, save, expect, also_ok (ex : scripts.scenario:STEPS)

Les {{variables}} des chemins et des corps sont remplacées par les valeurs enregistrées via `save`.
Le jeton d'un acteur est lu dans la variable token_<acteur> (modifiable avec --token-var).

Exemple :
  python .claude/skills/build-explainer/scripts/capture.py \
      --app app.main:app --python scripts.scenario:STEPS \
      --env DATABASE_URL=sqlite:////tmp/explainer.db --out /tmp/captures.json
"""
import argparse
import dataclasses
import importlib
import json
import os
import re
import sys

VAR_RE = re.compile(r"\{\{(\w+)\}\}")


def resolve(value, variables):
    if isinstance(value, str):
        whole = VAR_RE.fullmatch(value)
        if whole:
            return variables[whole.group(1)]
        return VAR_RE.sub(lambda m: str(variables[m.group(1)]), value)
    if isinstance(value, dict):
        return {k: resolve(v, variables) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, variables) for v in value]
    return value


def extract(data, path):
    for part in path.split("."):
        data = data[int(part)] if part.lstrip("-").isdigit() else data[part]
    return data


def load_object(spec):
    module, _, attr = spec.partition(":")
    obj = importlib.import_module(module)
    for part in attr.split("."):
        obj = getattr(obj, part)
    return obj


def normalize(step):
    if isinstance(step, dict):
        d = dict(step)
    elif dataclasses.is_dataclass(step):
        d = dataclasses.asdict(step)
    else:
        d = {k: getattr(step, k, None) for k in ("name", "method", "path", "body", "as_user", "save", "expect", "also_ok", "folder")}
    d.setdefault("save", {})
    d["save"] = d.get("save") or {}
    d["also_ok"] = list(d.get("also_ok") or [])
    d["method"] = d["method"].upper()
    return d


def expected(step):
    if step.get("expect"):
        return step["expect"]
    if step["path"].rstrip("/").endswith(("/login", "/token")):
        return 200
    return {"POST": 201, "DELETE": 204}.get(step["method"], 200)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    target = ap.add_mutually_exclusive_group(required=True)
    target.add_argument("--app", help="appli ASGI, ex : app.main:app")
    target.add_argument("--base-url", help="URL d'une API lancée, ex : http://127.0.0.1:8000")
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--scenario", help="fichier JSON d'étapes")
    source.add_argument("--python", help="liste Python d'étapes, ex : scripts.scenario:STEPS")
    ap.add_argument("--env", action="append", default=[], help="KEY=VALUE posé avant l'import de l'appli")
    ap.add_argument("--token-var", default="token_{user}", help="nom de la variable qui contient le jeton d'un acteur")
    ap.add_argument("--root", default=".", help="racine du projet (ajoutée au sys.path)")
    ap.add_argument("--out", required=True, help="fichier captures.json à écrire")
    ap.add_argument("--keep-going", action="store_true", help="continuer après un code inattendu")
    args = ap.parse_args()

    for item in args.env:
        key, _, value = item.partition("=")
        os.environ[key] = value
    sys.path.insert(0, os.path.abspath(args.root))
    os.chdir(os.path.abspath(args.root))

    if args.scenario:
        with open(args.scenario, encoding="utf-8") as f:
            steps = [normalize(s) for s in json.load(f)]
    else:
        steps = [normalize(s) for s in load_object(args.python)]

    if args.app:
        from fastapi.testclient import TestClient  # starlette.testclient fonctionne aussi
        client = TestClient(load_object(args.app))
    else:
        import httpx
        client = httpx.Client(base_url=args.base_url.rstrip("/"), timeout=30)

    variables, captures, failures = {}, {}, []
    for step in steps:
        headers = {}
        if step.get("as_user"):
            headers["Authorization"] = f"Bearer {variables[args.token_var.format(user=step['as_user'])]}"
        url = resolve(step["path"], variables)
        body = resolve(step.get("body"), variables) if step.get("body") is not None else None
        r = client.request(step["method"], url, json=body, headers=headers)
        ok = r.status_code in (expected(step), *step["also_ok"])
        try:
            payload = r.json() if r.content else None
        except ValueError:
            payload = r.text
        if not ok:
            failures.append(f"{step['name']} : {step['method']} {url} -> {r.status_code} (attendu {expected(step)})")
            if not args.keep_going:
                print("ÉCHEC :", failures[-1], "\n", r.text[:500], file=sys.stderr)
                sys.exit(1)
        if r.status_code < 300:
            for var, path in step["save"].items():
                variables[var] = extract(payload, path)
        if step["name"] in captures:
            print(f"attention : nom d'étape en double « {step['name']} », la dernière gagne", file=sys.stderr)
        captures[step["name"]] = {
            "folder": step.get("folder"),
            "method": step["method"],
            "url": url,
            "actor": step.get("as_user"),
            "body": body,
            "status": r.status_code,
            "response": payload,
        }

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(captures, f, ensure_ascii=False, indent=1)
    print(f"{len(captures)} étapes capturées, {len(failures)} échec(s) -> {args.out}")
    for line in failures:
        print("  ÉCHEC", line)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
