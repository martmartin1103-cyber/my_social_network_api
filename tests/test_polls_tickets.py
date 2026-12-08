POLL = {
    "title": "Organisation",
    "questions": [
        {"text": "Quel menu ?", "options": ["Pizza", "Sushi", "Barbecue"]},
        {"text": "Quelle musique ?", "options": ["Rock", "Jazz"]},
    ],
}


def test_poll_creation_rules(api):
    api.user("alice")
    bob = api.user("bob")
    ev = api.event("alice", participant_ids=[bob])
    assert api.post(f"/events/{ev['id']}/polls", "bob", json=POLL).status_code == 403
    assert api.post(f"/events/{ev['id']}/polls", "alice", json={"title": "x", "questions": []}).status_code == 422
    one_option = {"title": "x", "questions": [{"text": "q", "options": ["seule"]}]}
    assert api.post(f"/events/{ev['id']}/polls", "alice", json=one_option).status_code == 422
    r = api.post(f"/events/{ev['id']}/polls", "alice", json=POLL)
    assert r.status_code == 201
    assert len(r.json()["questions"]) == 2 and len(r.json()["questions"][0]["options"]) == 3


def test_vote_one_answer_per_question(api):
    api.user("alice")
    bob = api.user("bob")
    api.user("eve")
    ev = api.event("alice", participant_ids=[bob])
    poll = api.post(f"/events/{ev['id']}/polls", "alice", json=POLL).json()
    q1, q2 = poll["questions"]
    pizza, sushi = q1["options"][0]["id"], q1["options"][1]["id"]
    jazz = q2["options"][1]["id"]
    url = f"/polls/{poll['id']}/votes"

    # Deux réponses pour la même question → refusé
    two = {"answers": [{"question_id": q1["id"], "option_id": pizza}, {"question_id": q1["id"], "option_id": sushi}]}
    assert api.post(url, "bob", json=two).status_code == 422
    # Option d'une autre question → refusé
    wrong = {"answers": [{"question_id": q1["id"], "option_id": jazz}]}
    assert api.post(url, "bob", json=wrong).status_code == 400
    # Vote valide
    ok = {"answers": [{"question_id": q1["id"], "option_id": pizza}, {"question_id": q2["id"], "option_id": jazz}]}
    assert api.post(url, "bob", json=ok).status_code == 201
    # Second vote → 409
    assert api.post(url, "bob", json={"answers": [{"question_id": q1["id"], "option_id": sushi}]}).status_code == 409
    # Non participant → 403
    assert api.post(url, "eve", json=ok).status_code in (403, 404)
    # Modification du vote
    r = api.put(url, "bob", json={"answers": [{"question_id": q1["id"], "option_id": sushi}]})
    assert {v["option_id"] for v in r.json()} == {sushi, jazz}

    results = api.get(f"/polls/{poll['id']}/results", "alice").json()
    counts = {o["text"]: o["votes"] for o in results["questions"][0]["options"]}
    assert counts == {"Pizza": 0, "Sushi": 1, "Barbecue": 0}


def test_poll_crud(api):
    api.user("alice")
    ev = api.event("alice")
    poll = api.post(f"/events/{ev['id']}/polls", "alice", json=POLL).json()
    pid = poll["id"]
    assert api.put(f"/polls/{pid}", "alice", json={"title": "Nouveau"}).json()["title"] == "Nouveau"
    r = api.post(f"/polls/{pid}/questions", "alice", json={"text": "Heure ?", "options": ["19h", "20h"]})
    assert len(r.json()["questions"]) == 3
    for q in r.json()["questions"][:-1]:
        assert api.delete(f"/polls/{pid}/questions/{q['id']}", "alice").status_code == 204
    last = r.json()["questions"][-1]["id"]
    assert api.delete(f"/polls/{pid}/questions/{last}", "alice").status_code == 400
    assert api.delete(f"/polls/{pid}", "alice").status_code == 204


BUYER = {
    "first_name": "Jean",
    "last_name": "Dupont",
    "email": "jean@exterieur.fr",
    "address_line": "1 rue de la Paix",
    "postal_code": "75002",
    "city": "Paris",
    "country": "France",
}


def test_ticketing(api):
    api.user("alice")
    api.user("bob")
    ev = api.event("alice", has_ticketing=True)
    eid = ev["id"]
    assert api.post(f"/events/{eid}/ticket-types", "bob", json={"name": "VIP", "price": 50, "quantity": 1}).status_code == 403
    tt = api.post(f"/events/{eid}/ticket-types", "alice", json={"name": "VIP", "price": 50, "quantity": 1}).json()
    assert tt["remaining"] == 1

    # Achat sans compte
    r = api.post(f"/events/{eid}/tickets", json={**BUYER, "ticket_type_id": tt["id"]})
    assert r.status_code == 201 and r.json()["purchased_at"]
    # Même personne → 409
    assert api.post(f"/events/{eid}/tickets", json={**BUYER, "ticket_type_id": tt["id"]}).status_code == 409
    # Stock épuisé → 409
    other = {**BUYER, "email": "autre@example.fr"}
    assert api.post(f"/events/{eid}/tickets", json={**other, "ticket_type_id": tt["id"]}).status_code == 409
    assert api.get(f"/events/{eid}/ticket-types").json()[0]["remaining"] == 0

    # Organisateur : liste, quantité, annulation
    assert len(api.get(f"/events/{eid}/tickets", "alice").json()) == 1
    assert api.get(f"/events/{eid}/tickets", "bob").status_code == 403
    assert api.put(f"/ticket-types/{tt['id']}", "alice", json={"quantity": 0}).status_code == 400
    assert api.delete(f"/ticket-types/{tt['id']}", "alice").status_code == 409
    assert api.delete(f"/tickets/{r.json()['id']}", "alice").status_code == 204
    assert api.post(f"/events/{eid}/tickets", json={**other, "ticket_type_id": tt["id"]}).status_code == 201


def test_ticketing_requires_public_enabled_event(api):
    api.user("alice")
    ev = api.event("alice")  # billetterie non activée
    assert api.post(f"/events/{ev['id']}/ticket-types", "alice", json={"name": "A", "price": 1, "quantity": 1}).status_code == 400
    priv = api.event("alice", visibility="private")
    assert api.get(f"/events/{priv['id']}/ticket-types").status_code == 404
    ticketed = api.event("alice", has_ticketing=True)
    assert api.put(f"/events/{ticketed['id']}", "alice", json={"visibility": "private"}).status_code == 400
