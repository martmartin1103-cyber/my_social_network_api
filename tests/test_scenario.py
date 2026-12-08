"""Exécute tout le scénario de démo (celui de la collection Postman) : chaque requête doit répondre le code attendu."""
from scripts.scenario import STEPS, run


def test_full_scenario(client):
    results = run(client)
    assert len(results) == len(STEPS)
