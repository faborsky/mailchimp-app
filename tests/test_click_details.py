"""Unit tests for the read-only `click-details` logic (pagination, shaping,
sorting). No network — the page fetcher is injected."""


from mchimp.commands.reports import _fetch_click_details, _shape_click


def test_shape_click_extracts_fields():
    raw = {
        "url": "https://example.com/x?utm_content=hlavni-zprava",
        "total_clicks": 42,
        "unique_clicks": 30,
        "click_percentage": 0.15,
        "id": "abc",  # link id — needed by link-clickers
    }
    assert _shape_click(raw) == {
        "link_id": "abc",
        "url": "https://example.com/x?utm_content=hlavni-zprava",
        "total_clicks": 42,
        "unique_clicks": 30,
        "click_pct": 0.15,
    }


def test_shape_click_defaults():
    assert _shape_click({}) == {
        "link_id": "",
        "url": "",
        "total_clicks": 0,
        "unique_clicks": 0,
        "click_pct": 0.0,
    }


def test_fetch_click_details_paginates():
    urls = [{"url": f"https://x/{i}", "total_clicks": i} for i in range(1500)]

    def page_fn(offset, count):
        return {
            "urls_clicked": urls[offset : offset + count],
            "total_items": len(urls),
        }

    got = _fetch_click_details("cid", page_fn=page_fn, page_size=1000)
    assert len(got) == 1500
    assert got[0]["url"] == "https://x/0"
    assert got[-1]["url"] == "https://x/1499"


def test_fetch_click_details_stops_on_empty():
    def page_fn(offset, count):
        if offset == 0:
            return {"urls_clicked": [{"url": "https://x/0"}], "total_items": 999999}
        return {"urls_clicked": [], "total_items": 999999}

    got = _fetch_click_details("cid", page_fn=page_fn, page_size=1000)
    assert len(got) == 1


def test_sort_by_total_clicks_desc():
    shaped = [_shape_click({"url": "a", "total_clicks": 3}),
              _shape_click({"url": "b", "total_clicks": 10}),
              _shape_click({"url": "c", "total_clicks": 7})]
    ordered = sorted(shaped, key=lambda x: x["total_clicks"], reverse=True)
    assert [u["url"] for u in ordered] == ["b", "c", "a"]
