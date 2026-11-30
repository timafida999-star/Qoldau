"""Phone numbers are shared only between the owner and the accepted requester.

The number is private until a reservation is accepted, like the exact meeting
point. After that each side sees the other's number in the chat and on the
exchange page; cancelling the reservation hides it again. Public profiles
never expose it.
"""


def _with_phone(client, user, phone):
    resp = client.patch("/users/me", headers=user["headers"], json={"phone": phone})
    assert resp.status_code == 200, resp.text
    return user


def _reserve(client, requester, listing_id):
    resp = client.post(f"/listings/{listing_id}/reservations", headers=requester["headers"])
    assert resp.status_code == 201, resp.text
    return resp.json()


def _act(client, actor, reservation_id, action):
    resp = client.patch(f"/reservations/{reservation_id}", headers=actor["headers"], json={"action": action})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _accepted_pair(client, make_user, make_listing):
    owner = _with_phone(client, make_user(), "+7 701 111 22 33")
    requester = _with_phone(client, make_user(), "+7 702 444 55 66")
    listing = make_listing(owner)
    reservation = _reserve(client, requester, listing["id"])
    accepted = _act(client, owner, reservation["id"], "accept")
    return owner, requester, accepted


def test_chat_shows_each_side_the_other_phone(client, make_user, make_listing):
    owner, requester, accepted = _accepted_pair(client, make_user, make_listing)

    as_owner = client.get(f"/chats/{accepted['chat_id']}", headers=owner["headers"]).json()
    as_requester = client.get(f"/chats/{accepted['chat_id']}", headers=requester["headers"]).json()

    assert as_owner["other_participant_phone"] == "+7 702 444 55 66"
    assert as_requester["other_participant_phone"] == "+7 701 111 22 33"
    assert "phone" not in as_owner["other_participant"]


def test_exchange_shows_each_side_the_other_phone(client, make_user, make_listing):
    owner, requester, accepted = _accepted_pair(client, make_user, make_listing)

    as_owner = client.get(f"/exchanges/{accepted['exchange_id']}", headers=owner["headers"]).json()
    as_requester = client.get(f"/exchanges/{accepted['exchange_id']}", headers=requester["headers"]).json()

    assert as_owner["other_participant_phone"] == "+7 702 444 55 66"
    assert as_requester["other_participant_phone"] == "+7 701 111 22 33"


def test_cancelling_the_reservation_hides_the_phone(client, make_user, make_listing):
    owner, requester, accepted = _accepted_pair(client, make_user, make_listing)

    _act(client, requester, accepted["id"], "cancel")

    chat = client.get(f"/chats/{accepted['chat_id']}", headers=owner["headers"]).json()
    exchange = client.get(f"/exchanges/{accepted['exchange_id']}", headers=owner["headers"]).json()
    assert chat["other_participant_phone"] is None
    assert exchange["other_participant_phone"] is None


def test_missing_or_blank_phone_is_null(client, make_user, make_listing):
    owner = make_user()
    requester = _with_phone(client, make_user(), "   ")
    listing = make_listing(owner)
    accepted = _act(client, owner, _reserve(client, requester, listing["id"])["id"], "accept")

    as_owner = client.get(f"/chats/{accepted['chat_id']}", headers=owner["headers"]).json()
    as_requester = client.get(f"/chats/{accepted['chat_id']}", headers=requester["headers"]).json()

    assert as_owner["other_participant_phone"] is None
    assert as_requester["other_participant_phone"] is None


def test_public_profile_never_exposes_the_phone(client, make_user, make_listing):
    owner, requester, _ = _accepted_pair(client, make_user, make_listing)

    profile = client.get(f"/users/{owner['id']}", headers=requester["headers"]).json()

    assert "phone" not in profile


def test_phone_can_be_given_at_registration(client):
    resp = client.post(
        "/auth/register",
        json={"email": "phone-at-signup@example.com", "password": "password123", "full_name": "With Phone", "phone": "+7 705 000 11 22"},
    )
    assert resp.status_code == 201, resp.text
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}

    assert client.get("/auth/me", headers=headers).json()["phone"] == "+7 705 000 11 22"


def test_registration_without_phone_still_works(client):
    resp = client.post(
        "/auth/register",
        json={"email": "no-phone@example.com", "password": "password123", "full_name": "No Phone"},
    )
    assert resp.status_code == 201, resp.text
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}

    assert client.get("/auth/me", headers=headers).json()["phone"] is None


def test_registration_rejects_an_overlong_phone(client):
    resp = client.post(
        "/auth/register",
        json={"email": "long-phone@example.com", "password": "password123", "full_name": "Long Phone", "phone": "1" * 40},
    )
    assert resp.status_code == 422
