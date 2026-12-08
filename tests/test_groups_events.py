def test_group_creator_is_admin_and_general_thread(api):
    alice = api.user("alice")
    g = api.group("alice")
    members = api.get(f"/groups/{g['id']}/members", "alice").json()
    assert members[0]["user_id"] == alice and members[0]["role"] == "admin"
    threads = api.get(f"/groups/{g['id']}/threads", "alice").json()
    assert threads[0]["title"] == "Discussion générale"


def test_secret_group_hidden(api):
    api.user("alice")
    api.user("bob")
    g = api.group("alice", name="Club secret", group_type="secret")
    assert api.get(f"/groups/{g['id']}", "bob").status_code == 404
    assert all(x["id"] != g["id"] for x in api.get("/groups", "bob").json())
    assert any(x["id"] == g["id"] for x in api.get("/groups", "alice").json())


def test_private_group_content_reserved(api):
    api.user("alice")
    api.user("bob")
    g = api.group("alice", group_type="private")
    assert api.get(f"/groups/{g['id']}", "bob").status_code == 200
    assert api.get(f"/groups/{g['id']}/members", "bob").status_code == 403
    assert api.get(f"/groups/{g['id']}/threads", "bob").status_code == 403


def test_join_and_admin_rules(api):
    api.user("alice")
    bob = api.user("bob")
    carol = api.user("carol")
    pub = api.group("alice")
    priv = api.group("alice", group_type="private")

    assert api.post(f"/groups/{pub['id']}/members", "bob", json={"user_id": bob}).status_code == 201
    assert api.post(f"/groups/{priv['id']}/members", "bob", json={"user_id": bob}).status_code == 403
    # Impossible de s'auto-promouvoir administrateur, ni de rejoindre deux fois
    assert api.post(f"/groups/{pub['id']}/members", "bob", json={"user_id": bob, "role": "admin"}).status_code == 403
    assert api.post(f"/groups/{pub['id']}/members", "bob", json={"user_id": bob}).status_code == 409
    assert api.post(f"/groups/{pub['id']}/members", "bob", json={"user_id": carol}).status_code == 403
    assert api.post(f"/groups/{priv['id']}/members", "alice", json={"user_id": carol}).status_code == 201

    assert api.put(f"/groups/{pub['id']}", "bob", json={"name": "x"}).status_code == 403
    assert api.put(f"/groups/{pub['id']}", "alice", json={"name": "Nouveau"}).json()["name"] == "Nouveau"


def test_last_admin_protected(api):
    alice = api.user("alice")
    bob = api.user("bob")
    g = api.group("alice")
    gid = g["id"]
    assert api.delete(f"/groups/{gid}/members/{alice}", "alice").status_code == 400
    assert api.patch(f"/groups/{gid}/members/{alice}", "alice", json={"role": "member"}).status_code == 400
    api.post(f"/groups/{gid}/members", "alice", json={"user_id": bob, "role": "admin"})
    assert api.delete(f"/groups/{gid}/members/{alice}", "alice").status_code == 204


def test_group_event_invites_all_members(api):
    alice = api.user("alice")
    bob = api.user("bob")
    carol = api.user("carol")
    g = api.group("alice")
    for uid, name in ((bob, "bob"), (carol, "carol")):
        api.post(f"/groups/{g['id']}/members", name, json={"user_id": uid})
    ev = api.event("alice", group_id=g["id"])
    parts = {p["user_id"]: p for p in api.get(f"/events/{ev['id']}/participants", "alice").json()}
    assert parts[alice]["role"] == "organizer" and parts[alice]["status"] == "accepted"
    assert parts[bob]["status"] == "pending" and parts[carol]["role"] == "participant"


def test_group_event_permissions(api):
    api.user("alice")
    bob = api.user("bob")
    api.user("eve")
    g = api.group("alice", allow_member_events=False)
    api.post(f"/groups/{g['id']}/members", "bob", json={"user_id": bob})
    body = {"name": "x", "start_date": "2027-01-01T10:00:00", "end_date": "2027-01-01T11:00:00", "location": "L"}
    assert api.post(f"/groups/{g['id']}/events", "bob", json=body).status_code == 403
    assert api.post(f"/groups/{g['id']}/events", "eve", json=body).status_code == 403


def test_event_validation(api):
    api.user("alice")
    bad_dates = {"name": "x", "start_date": "2027-01-02T10:00:00", "end_date": "2027-01-01T10:00:00", "location": "L"}
    assert api.post("/events", "alice", json=bad_dates).status_code == 422
    priv_ticket = {
        "name": "x",
        "start_date": "2027-01-01T10:00:00",
        "end_date": "2027-01-01T12:00:00",
        "location": "L",
        "visibility": "private",
        "has_ticketing": True,
    }
    assert api.post("/events", "alice", json=priv_ticket).status_code == 422


def test_multiple_organizers_and_invitations(api):
    alice = api.user("alice")
    bob = api.user("bob")
    carol = api.user("carol")
    ev = api.event("alice", visibility="private", organizer_ids=[bob], participant_ids=[carol])
    eid = ev["id"]
    orgs = api.get(f"/events/{eid}/participants", "alice", params={"role": "organizer"}).json()
    assert {o["user_id"] for o in orgs} == {alice, bob}

    # Bob (co-organisateur) peut modifier, Carol non
    assert api.put(f"/events/{eid}", "bob", json={"location": "Lyon"}).status_code == 200
    assert api.put(f"/events/{eid}", "carol", json={"location": "Nice"}).status_code == 403

    # Carol répond à son invitation
    r = api.patch(f"/events/{eid}/participants/{carol}", "carol", json={"status": "accepted"})
    assert r.json()["status"] == "accepted"
    assert api.patch(f"/events/{eid}/participants/{carol}", "bob", json={"status": "declined"}).status_code == 403

    # Dernier organisateur protégé
    assert api.patch(f"/events/{eid}/participants/{bob}", "alice", json={"role": "participant"}).status_code == 200
    assert api.delete(f"/events/{eid}/participants/{alice}", "alice").status_code == 400


def test_private_event_visibility(api):
    api.user("alice")
    bob = api.user("bob")
    api.user("eve")
    ev = api.event("alice", visibility="private", participant_ids=[bob])
    assert api.get(f"/events/{ev['id']}", "bob").status_code == 200
    assert api.get(f"/events/{ev['id']}", "eve").status_code == 404
    assert all(e["id"] != ev["id"] for e in api.get("/events", "eve").json())
    assert any(e["id"] == ev["id"] for e in api.get("/events", "bob").json())


def test_self_join_public_event(api):
    api.user("alice")
    bob = api.user("bob")
    carol = api.user("carol")
    ev = api.event("alice")
    r = api.post(f"/events/{ev['id']}/participants", "bob", json={"user_id": bob})
    assert r.status_code == 201 and r.json()["status"] == "accepted"
    assert api.post(f"/events/{ev['id']}/participants", "bob", json={"user_id": carol}).status_code == 403
    assert api.post(f"/events/{ev['id']}/participants", "bob", json={"user_id": bob}).status_code == 409
    assert api.delete(f"/events/{ev['id']}/participants/{bob}", "bob").status_code == 204


def test_event_search_and_my_events(api):
    alice = api.user("alice")
    api.event("alice", name="Concert de jazz", location="Bordeaux")
    api.event("alice", name="Pique-nique", location="Paris")
    r = api.get("/events", "alice", params={"q": "jazz"}).json()
    assert [e["name"] for e in r] == ["Concert de jazz"]
    assert len(api.get(f"/users/{alice}/events", "alice").json()) == 2


def test_share_links(api):
    api.user("alice")
    ev = api.event("alice", name="Fête")
    r = api.get(f"/events/{ev['id']}/share", "alice")
    assert r.status_code == 200 and "facebook.com" in r.json()["facebook"]
    priv_group = api.group("alice", group_type="private")
    ev2 = api.event("alice", group_id=priv_group["id"])
    assert api.get(f"/events/{ev2['id']}/share", "alice").status_code == 400


def test_delete_group_cascades(api):
    api.user("alice")
    g = api.group("alice")
    ev = api.event("alice", group_id=g["id"])
    assert api.delete(f"/groups/{g['id']}", "alice").status_code == 204
    assert api.get(f"/events/{ev['id']}", "alice").status_code == 404
