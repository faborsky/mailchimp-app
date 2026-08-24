"""Unit tests for api helpers — hashing, server derivation, pagination.
No network."""


from mchimp.api import derive_server, paginate, subscriber_hash


def test_subscriber_hash_is_md5_of_lowercase():
    # Documented Mailchimp behaviour: MD5 of the lowercase address.
    assert subscriber_hash("Urist.McVankab@freddiesjokes.com") == \
        subscriber_hash("urist.mcvankab@freddiesjokes.com")
    assert subscriber_hash(" a@b.cz ") == subscriber_hash("a@b.cz")
    assert len(subscriber_hash("a@b.cz")) == 32


def test_derive_server_explicit_wins():
    assert derive_server("abc123-us21", "us5") == "us5"


def test_derive_server_from_key_suffix():
    assert derive_server("abc123-us21", "") == "us21"
    assert derive_server("abc123-us21", "us00") == "us21"  # placeholder ignored


def test_derive_server_unknown():
    assert derive_server("no-suffix-here", "") == ""
    assert derive_server("", "") == ""


def test_paginate_with_injected_page_fn():
    items = [{"n": i} for i in range(2500)]

    def page_fn(offset, count):
        return {"things": items[offset : offset + count], "total_items": len(items)}

    got = paginate("/whatever", "things", page_fn=page_fn, page_size=1000)
    assert len(got) == 2500
    assert got[-1]["n"] == 2499


def test_paginate_stops_on_empty_batch():
    def page_fn(offset, count):
        if offset == 0:
            return {"things": [{"n": 0}], "total_items": 10**9}
        return {"things": [], "total_items": 10**9}

    assert len(paginate("/whatever", "things", page_fn=page_fn)) == 1
