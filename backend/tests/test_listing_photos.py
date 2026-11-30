"""A published listing must keep at least one photo.

Photos are uploaded right after the listing is created, so creation itself
cannot require them; what the API can guarantee is that the owner never
deletes the last remaining photo of a listing.
"""
from tests.test_image_processing import _jpeg, upload_images


def _delete_image(client, owner, listing_id, image_id):
    return client.delete(f"/listings/{listing_id}/images/{image_id}", headers=owner["headers"])


def test_last_photo_cannot_be_deleted(client, make_user, make_listing):
    owner = make_user()
    listing = make_listing(owner)
    image = upload_images(client, owner, listing["id"], [_jpeg((400, 300))]).json()[0]

    resp = _delete_image(client, owner, listing["id"], image["id"])

    assert resp.status_code == 400
    assert resp.json()["detail"] == "A listing must keep at least one photo"
    images = client.get(f"/listings/{listing['id']}").json()["images"]
    assert [img["id"] for img in images] == [image["id"]]


def test_extra_photos_can_be_deleted_down_to_one(client, make_user, make_listing):
    owner = make_user()
    listing = make_listing(owner)
    first, second = upload_images(client, owner, listing["id"], [_jpeg((400, 300)), _jpeg((300, 400))]).json()

    assert _delete_image(client, owner, listing["id"], first["id"]).status_code == 204
    assert _delete_image(client, owner, listing["id"], second["id"]).status_code == 400

    images = client.get(f"/listings/{listing['id']}").json()["images"]
    assert [img["id"] for img in images] == [second["id"]]


def test_missing_image_is_still_404_before_the_last_photo_rule(client, make_user, make_listing):
    owner = make_user()
    listing = make_listing(owner)
    upload_images(client, owner, listing["id"], [_jpeg((400, 300))])

    resp = _delete_image(client, owner, listing["id"], "00000000-0000-0000-0000-000000000000")

    assert resp.status_code == 404


def test_stranger_cannot_delete_a_photo(client, make_user, make_listing):
    owner, stranger = make_user(), make_user()
    listing = make_listing(owner)
    first, _ = upload_images(client, owner, listing["id"], [_jpeg((400, 300)), _jpeg((300, 400))]).json()

    resp = _delete_image(client, stranger, listing["id"], first["id"])

    assert resp.status_code == 403
