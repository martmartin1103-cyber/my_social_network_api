#!/usr/bin/env python3
"""Assemble la page explicative à partir de explainer.json + captures.json + code du dépôt.

  python .claude/skills/build-explainer/scripts/build_page.py \
      --explainer docs/explainer/explainer.json --captures /tmp/captures.json \
      --root . --out docs/explainer/index.html

Ce script garantit que la page ne montre que du vrai :
  * chaque requête d'une étape est référencée par son NOM de capture et recopiée telle quelle ;
  * chaque extrait de code est lu dans le dépôt (fichier + marqueurs de début et de fin) ;
  * les textes de l'écran simulé peuvent citer une réponse : {{Nom de l'étape|chemin.vers.champ}}.
Toute référence introuvable fait échouer la construction, avec la liste des erreurs.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "assets", "template.html")
REF_RE = re.compile(r"\{\{([^|{}]+)\|([^{}]+)\}\}")
errors: list[str] = []


def extract(data, path):
    for part in path.split("."):
        data = data[int(part)] if part.lstrip("-").isdigit() else data[part]
    return data


def capture(captures, name, where):
    if name not in captures:
        errors.append(f"{where} : capture « {name} » introuvable dans captures.json")
        return None
    c = dict(captures[name])
    c["name"] = name
    return c


def fill_refs(value, captures, where):
    """Remplace {{Étape|chemin}} par la valeur réelle de la réponse capturée."""
    if isinstance(value, str):
        def sub(m):
            name, path = m.group(1).strip(), m.group(2).strip()
            if name not in captures:
                errors.append(f"{where} : référence vers une capture inconnue « {name} »")
                return m.group(0)
            try:
                return str(extract(captures[name]["response"], path))
            except (KeyError, IndexError, TypeError, ValueError):
                errors.append(f"{where} : champ « {path} » absent de la réponse « {name} »")
                return m.group(0)
        return REF_RE.sub(sub, value)
    if isinstance(value, list):
        return [fill_refs(v, captures, where) for v in value]
    if isinstance(value, dict):
        return {k: fill_refs(v, captures, where) for k, v in value.items()}
    return value


def snippet(root, spec, where):
    path = os.path.join(root, spec["file"])
    if not os.path.isfile(path):
        errors.append(f"{where} : fichier {spec['file']} introuvable")
        return None
    lines = open(path, encoding="utf-8").read().split("\n")
    start = next((i for i, l in enumerate(lines) if spec["from"] in l), None)
    if start is None:
        errors.append(f"{where} : marqueur de début « {spec['from']} » absent de {spec['file']}")
        return None
    end = start
    if spec.get("to"):
        end = next((i for i in range(start, len(lines)) if spec["to"] in lines[i]), None)
        if end is None:
            errors.append(f"{where} : marqueur de fin « {spec['to']} » absent après la ligne {start + 1}")
            return None
    code = "\n".join(lines[start:end + 1] + spec.get("append", []))
    if len(code.split("\n")) > 40:
        print(f"attention : {where} : extrait de {len(code.splitlines())} lignes, viser 25 au plus", file=sys.stderr)
    lang = spec.get("lang") or os.path.splitext(spec["file"])[1].lstrip(".")
    return {"file": spec["file"], "line": start + 1, "lang": lang, "code": code}


def require(obj, keys, where):
    for k in keys:
        if obj.get(k) in (None, "", []):
            errors.append(f"{where} : champ obligatoire « {k} » manquant")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--explainer", required=True)
    ap.add_argument("--captures", required=True)
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", required=True)
    ap.add_argument("--template", default=TEMPLATE)
    a = ap.parse_args()

    ex = json.load(open(a.explainer, encoding="utf-8"))
    captures = json.load(open(a.captures, encoding="utf-8"))

    require(ex.get("meta", {}), ["title", "h1", "lead", "search"], "meta")
    actors = ex.get("actors", {})
    stations = ex.get("stations", [])
    if not 4 <= len(stations) <= 12:
        errors.append(f"stations : {len(stations)} étapes, il en faut entre 4 et 12")
    for i, st in enumerate(stations):
        w = f"étape {i + 1} ({st.get('id', '?')})"
        require(st, ["id", "short", "title", "actor", "story", "requests", "code", "concept", "screen"], w)
        if st.get("actor") and st["actor"] not in actors:
            errors.append(f"{w} : acteur « {st['actor']} » absent de actors")
        st["requests"] = [c for c in (capture(captures, n, w) for n in st.get("requests", [])) if c]
        st["code"] = [c for c in (snippet(a.root, s, w) for s in st.get("code", [])) if c]
        st["screen"] = fill_refs(st.get("screen", []), captures, w)
        st["story"] = fill_refs(st.get("story", ""), captures, w)
        require(st.get("concept", {}), ["title", "text"], w + " concept")

    layers = ex.get("layers", [])
    cases = []
    for i, c in enumerate(ex.get("cases", [])):
        w = f"cas {i + 1}"
        cap = capture(captures, c.get("capture", ""), w)
        if cap is None:
            continue
        stop = c.get("stop")
        if cap["status"] >= 300 and not (isinstance(stop, int) and 0 <= stop < len(layers)):
            errors.append(f"{w} : « stop » doit être l'index (0..{len(layers) - 1}) de la couche qui refuse")
        if cap["status"] < 300:
            stop = None
        cases.append({**cap, "label": c.get("label") or cap["name"], "stop": stop, "why": c.get("why", "")})
    ex["cases"] = cases
    if cases and cases[0]["status"] >= 300:
        errors.append("cas 1 : le premier cas doit être un succès (le trajet complet)")

    tok = ex.get("token")
    if tok and tok.get("capture"):
        cap = captures.get(tok["capture"])
        if cap is None:
            errors.append(f"token : capture « {tok['capture']} » introuvable")
        else:
            try:
                tok["raw"] = extract(cap["response"], tok.get("path", "access_token"))
            except (KeyError, IndexError, TypeError):
                errors.append("token : chemin du jeton introuvable dans la réponse")

    for i, q in enumerate(ex.get("quiz", [])):
        if not 0 <= q.get("answer", -1) < len(q.get("options", [])):
            errors.append(f"quiz {i + 1} : « answer » doit être l'index d'une option")
    if len(ex.get("quiz", [])) < 5:
        errors.append("quiz : 5 questions minimum")

    if errors:
        print("Construction refusée :", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        sys.exit(1)

    page = open(a.template, encoding="utf-8").read()
    meta = ex["meta"]
    esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
    page = page.replace("__TITLE__", esc(meta["title"])).replace("__SEARCH__", esc(meta["search"]))
    page = page.replace("__LANG__", esc(meta.get("lang", "fr")))
    page = page.replace("__DATA__", json.dumps(ex, ensure_ascii=False).replace("</", "<\\/"))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w", encoding="utf-8").write(page)
    print(f"Page écrite : {a.out} ({len(stations)} étapes, {len(cases)} cas, {len(ex.get('quiz', []))} questions)")


if __name__ == "__main__":
    main()
