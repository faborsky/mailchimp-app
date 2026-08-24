"""Unit tests for the read-only `members` command logic (pagination, shaping,
tag filter). No network — the page fetcher is injected."""


from mchimp.commands.members import _fetch_all_members, _filter_by_tag, _shape_member


def test_shape_member_extracts_fields():
    raw = {
        "email_address": "a@b.cz",
        "status": "subscribed",
        "timestamp_opt": "2026-07-12T10:00:00+00:00",
        "tags": [{"id": 1, "name": "newsletter-web"}, {"id": 2, "name": "src-clanek"}],
        "merge_fields": {"PREFTOKEN": "should-be-dropped"},
    }
    assert _shape_member(raw) == {
        "email": "a@b.cz",
        "status": "subscribed",
        "opt_in": "2026-07-12T10:00:00+00:00",
        "tags": ["newsletter-web", "src-clanek"],
    }


def test_shape_member_drops_preftoken():
    # Security: the signed PREFTOKEN must never leak into the export.
    shaped = _shape_member({"merge_fields": {"PREFTOKEN": "secret"}})
    assert "secret" not in str(shaped)
    assert "PREFTOKEN" not in shaped


def test_shape_member_handles_missing():
    assert _shape_member({}) == {"email": "", "status": "", "opt_in": None, "tags": []}
    assert _shape_member({"timestamp_opt": ""})["opt_in"] is None


def test_fetch_all_members_paginates_past_1000_cap():
    all_members = [{"email_address": f"u{i}@x.cz"} for i in range(2300)]

    def page_fn(offset, count):
        return {
            "members": all_members[offset : offset + count],
            "total_items": len(all_members),
        }

    got = _fetch_all_members("list", page_fn=page_fn, page_size=1000)
    assert len(got) == 2300
    assert got[0]["email_address"] == "u0@x.cz"
    assert got[-1]["email_address"] == "u2299@x.cz"


def test_fetch_all_members_stops_on_empty_page():
    calls = {"n": 0}

    def page_fn(offset, count):
        calls["n"] += 1
        if offset == 0:
            return {"members": [{"email_address": "a@x.cz"}], "total_items": 999999}
        return {"members": [], "total_items": 999999}

    got = _fetch_all_members("list", page_fn=page_fn, page_size=1000)
    assert len(got) == 1
    assert calls["n"] == 2


def test_filter_by_tag():
    members = [
        {"email": "a", "tags": ["newsletter-web"]},
        {"email": "b", "tags": ["Customer"]},
        {"email": "c", "tags": ["newsletter-web", "Customer"]},
    ]
    assert [m["email"] for m in _filter_by_tag(members, "newsletter-web")] == ["a", "c"]
    assert _filter_by_tag(members, None) == members
