def test_thread_must_have_exactly_one_parent(api):
    api.user("alice")
    g = api.group("alice")
    ev = api.event("alice")
    assert api.post("/threads", "alice", json={"title": "x"}).status_code == 422
    both = {"title": "x", "group_id": g["id"], "event_id": ev["id"]}
    assert api.post("/threads", "alice", json=both).status_code == 422
    assert api.post("/threads", "alice", json={"title": "x", "event_id": ev["id"]}).status_code == 201


def test_group_thread_messages_and_comments(api):
    api.user("alice")
    bob = api.user("bob")
    api.user("eve")
    g = api.group("alice")
    api.post(f"/groups/{g['id']}/members", "bob", json={"user_id": bob})
    thread = api.get(f"/groups/{g['id']}/threads", "alice").json()[0]

    r = api.post(f"/threads/{thread['id']}/messages", "bob", json={"content": "Salut !"})
    assert r.status_code == 201
    msg = r.json()
    # Eve n'est pas membre : lecture OK (groupe public), écriture refusée
    assert api.get(f"/threads/{thread['id']}/messages", "eve").status_code == 200
    assert api.post(f"/threads/{thread['id']}/messages", "eve", json={"content": "x"}).status_code == 403

    c = api.post(f"/messages/{msg['id']}/comments", "alice", json={"content": "Bienvenue"})
    assert c.status_code == 201
    assert api.post(f"/messages/{msg['id']}/comments", "eve", json={"content": "x"}).status_code == 403
    assert len(api.get(f"/messages/{msg['id']}/comments", "bob").json()) == 1

    # Seul l'auteur modifie ; l'admin peut modérer
    assert api.put(f"/messages/{msg['id']}", "alice", json={"content": "x"}).status_code == 403
    assert api.put(f"/messages/{msg['id']}", "bob", json={"content": "Salut à tous"}).status_code == 200
    assert api.delete(f"/messages/{msg['id']}/comments/{c.json()['id']}", "bob").status_code == 403
    assert api.delete(f"/messages/{msg['id']}", "alice").status_code == 204


def test_allow_member_posts(api):
    api.user("alice")
    bob = api.user("bob")
    g = api.group("alice", allow_member_posts=False)
    api.post(f"/groups/{g['id']}/members", "bob", json={"user_id": bob})
    thread = api.get(f"/groups/{g['id']}/threads", "alice").json()[0]
    assert api.post(f"/threads/{thread['id']}/messages", "bob", json={"content": "x"}).status_code == 403
    assert api.post(f"/threads/{thread['id']}/messages", "alice", json={"content": "x"}).status_code == 201


def test_event_thread_reserved_to_participants(api):
    api.user("alice")
    bob = api.user("bob")
    api.user("eve")
    ev = api.event("alice", participant_ids=[bob])
    t = api.post("/threads", "alice", json={"title": "Infos", "event_id": ev["id"]}).json()
    assert api.post(f"/threads/{t['id']}/messages", "bob", json={"content": "OK"}).status_code == 201
    assert api.post(f"/threads/{t['id']}/messages", "eve", json={"content": "x"}).status_code == 403
    assert len(api.get(f"/events/{ev['id']}/threads", "bob").json()) == 1


def test_albums_photos_comments(api):
    api.user("alice")
    bob = api.user("bob")
    api.user("eve")
    ev = api.event("alice", participant_ids=[bob])
    album = api.post(f"/events/{ev['id']}/albums", "alice", json={"title": "Souvenirs"})
    assert album.status_code == 201
    aid = album.json()["id"]

    p = api.post(f"/albums/{aid}/photos", "bob", json={"url": "https://img.example.com/1.jpg", "caption": "Top"})
    assert p.status_code == 201
    pid = p.json()["id"]
    assert api.post(f"/albums/{aid}/photos", "eve", json={"url": "https://x"}).status_code == 403

    assert api.post(f"/photos/{pid}/comments", "alice", json={"content": "Belle photo"}).status_code == 201
    assert api.post(f"/photos/{pid}/comments", "eve", json={"content": "x"}).status_code == 403
    assert len(api.get(f"/photos/{pid}/comments", "bob").json()) == 1

    assert api.put(f"/photos/{pid}", "alice", json={"caption": "x"}).status_code == 403
    assert api.put(f"/photos/{pid}", "bob", json={"caption": "Super"}).json()["caption"] == "Super"
    assert api.delete(f"/photos/{pid}", "alice").status_code == 204  # organisateur
    assert api.delete(f"/albums/{aid}", "alice").status_code == 204


def test_declined_participant_cannot_post_photo(api):
    api.user("alice")
    bob = api.user("bob")
    ev = api.event("alice", participant_ids=[bob])
    api.patch(f"/events/{ev['id']}/participants/{bob}", "bob", json={"status": "declined"})
    aid = api.post(f"/events/{ev['id']}/albums", "alice", json={"title": "A"}).json()["id"]
    assert api.post(f"/albums/{aid}/photos", "bob", json={"url": "https://x"}).status_code == 403
