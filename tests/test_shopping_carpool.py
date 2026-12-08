ITEM = {"name": "Chips", "quantity": 3, "arrival_time": "2027-06-01T19:30:00"}


def test_shopping_list(api):
    api.user("alice")
    bob = api.user("bob")
    api.user("eve")
    ev = api.event("alice", participant_ids=[bob], has_shopping_list=True)
    eid = ev["id"]
    r = api.post(f"/events/{eid}/shopping-items", "bob", json=ITEM)
    assert r.status_code == 201
    item = r.json()
    # Chaque chose est unique par événement (insensible à la casse)
    assert api.post(f"/events/{eid}/shopping-items", "alice", json={**ITEM, "name": " chips "}).status_code == 409
    assert api.post(f"/events/{eid}/shopping-items", "eve", json={**ITEM, "name": "Jus"}).status_code in (403, 404)

    assert api.put(f"/shopping-items/{item['id']}", "alice", json={"quantity": 1}).status_code == 403
    assert api.put(f"/shopping-items/{item['id']}", "bob", json={"quantity": 5}).json()["quantity"] == 5
    assert len(api.get(f"/events/{eid}/shopping-items", "alice").json()) == 1
    assert api.delete(f"/shopping-items/{item['id']}", "alice").status_code == 204


def test_shopping_list_disabled(api):
    api.user("alice")
    ev = api.event("alice")
    assert api.post(f"/events/{ev['id']}/shopping-items", "alice", json=ITEM).status_code == 400


CARPOOL = {
    "departure_location": "Gare de Lyon",
    "departure_time": "2027-06-01T16:30:00",
    "price": 12.5,
    "seats": 1,
    "max_detour_minutes": 30,
}


def test_carpooling(api):
    api.user("alice")
    bob = api.user("bob")
    carol = api.user("carol")
    ev = api.event("alice", participant_ids=[bob, carol], has_carpooling=True)
    r = api.post(f"/events/{ev['id']}/carpools", "alice", json=CARPOOL)
    assert r.status_code == 201 and r.json()["remaining_seats"] == 1
    cid = r.json()["id"]

    assert api.post(f"/carpools/{cid}/bookings", "alice").status_code == 400  # conducteur
    assert api.post(f"/carpools/{cid}/bookings", "bob").status_code == 201
    assert api.post(f"/carpools/{cid}/bookings", "bob").status_code == 409
    assert api.post(f"/carpools/{cid}/bookings", "carol").status_code == 409  # complet
    detail = api.get(f"/carpools/{cid}", "carol").json()
    assert detail["remaining_seats"] == 0 and detail["passenger_ids"] == [bob]

    assert api.put(f"/carpools/{cid}", "bob", json={"price": 1}).status_code == 403
    assert api.delete(f"/carpools/{cid}/bookings/{bob}", "carol").status_code == 403
    assert api.delete(f"/carpools/{cid}/bookings/{bob}", "bob").status_code == 204
    assert api.post(f"/carpools/{cid}/bookings", "carol").status_code == 201
    assert carol in api.get(f"/carpools/{cid}", "alice").json()["passenger_ids"]
    assert api.delete(f"/carpools/{cid}", "alice").status_code == 204


def test_carpooling_disabled(api):
    api.user("alice")
    ev = api.event("alice")
    assert api.post(f"/events/{ev['id']}/carpools", "alice", json=CARPOOL).status_code == 400
