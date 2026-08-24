"""Unit tests for segmentation logic — the condition schemas must match the
official docs exactly (StaticSegment static_is/static_not, Interests
interestcontains/interestnotcontains, match any/all, saved_segment_id).
Pure logic, no network."""


import pytest

from mchimp.segmentation import (
    SegmentationError,
    build_segment_opts,
    describe_segment_opts,
    resolve_group,
    resolve_tag_id,
)

STATIC_SEGMENTS = [
    {"id": 111, "name": "Customer"},
    {"id": 222, "name": "newsletter-web"},
]

CATALOG = [
    {"category_id": "cat1", "category_title": "Témata", "interest_id": "i1", "interest_name": "Novinky"},
    {"category_id": "cat1", "category_title": "Témata", "interest_id": "i2", "interest_name": "Kurzy"},
    {"category_id": "cat2", "category_title": "Role", "interest_id": "i3", "interest_name": "Marketér"},
    {"category_id": "cat2", "category_title": "Role", "interest_id": "i4", "interest_name": "Novinky"},
]


# ---------------------------------------------------------------------------
# resolve_tag_id
# ---------------------------------------------------------------------------

def test_resolve_tag_case_insensitive():
    assert resolve_tag_id("customer", STATIC_SEGMENTS) == 111
    assert resolve_tag_id("Newsletter-Web", STATIC_SEGMENTS) == 222


def test_resolve_tag_unknown_raises_with_available():
    with pytest.raises(SegmentationError) as exc:
        resolve_tag_id("neexistuje", STATIC_SEGMENTS)
    assert "Customer" in str(exc.value)


# ---------------------------------------------------------------------------
# resolve_group
# ---------------------------------------------------------------------------

def test_resolve_group_unique_name():
    assert resolve_group("Kurzy", CATALOG) == ("cat1", "i2")


def test_resolve_group_with_category_prefix():
    assert resolve_group("Témata/Novinky", CATALOG) == ("cat1", "i1")
    assert resolve_group("Role/Novinky", CATALOG) == ("cat2", "i4")


def test_resolve_group_ambiguous_raises():
    with pytest.raises(SegmentationError) as exc:
        resolve_group("Novinky", CATALOG)
    assert "ambiguous" in str(exc.value)


def test_resolve_group_unknown_raises():
    with pytest.raises(SegmentationError):
        resolve_group("Neexistuje", CATALOG)


def test_resolve_group_case_insensitive():
    assert resolve_group("témata/novinky", CATALOG) == ("cat1", "i1")


# ---------------------------------------------------------------------------
# build_segment_opts — schemas verified against official docs
# ---------------------------------------------------------------------------

def test_no_targeting_returns_none():
    assert build_segment_opts() is None


def test_single_tag_condition():
    opts = build_segment_opts(tag_ids=[111])
    assert opts == {
        "match": "all",
        "conditions": [{
            "condition_type": "StaticSegment",
            "field": "static_segment",
            "op": "static_is",
            "value": 111,
        }],
    }


def test_tag_negation_uses_static_not():
    opts = build_segment_opts(not_tag_ids=[222])
    assert opts["conditions"][0]["op"] == "static_not"
    assert opts["conditions"][0]["value"] == 222


def test_group_condition_schema():
    opts = build_segment_opts(groups=[("cat1", "i1")])
    assert opts["conditions"] == [{
        "condition_type": "Interests",
        "field": "interests-cat1",
        "op": "interestcontains",
        "value": ["i1"],
    }]


def test_group_negation_uses_interestnotcontains():
    opts = build_segment_opts(not_groups=[("cat2", "i3")])
    assert opts["conditions"][0]["op"] == "interestnotcontains"
    assert opts["conditions"][0]["field"] == "interests-cat2"


def test_combined_conditions_and_match_any():
    opts = build_segment_opts(
        tag_ids=[111], not_tag_ids=[222],
        groups=[("cat1", "i1")], not_groups=[("cat2", "i3")],
        match="any",
    )
    assert opts["match"] == "any"
    assert len(opts["conditions"]) == 4
    ops = [c["op"] for c in opts["conditions"]]
    assert ops == ["static_is", "static_not", "interestcontains", "interestnotcontains"]


def test_invalid_match_raises():
    with pytest.raises(SegmentationError):
        build_segment_opts(tag_ids=[111], match="some")


def test_saved_segment():
    assert build_segment_opts(saved_segment_id=987) == {"saved_segment_id": 987}


def test_saved_segment_excludes_conditions():
    with pytest.raises(SegmentationError):
        build_segment_opts(tag_ids=[111], saved_segment_id=987)


# ---------------------------------------------------------------------------
# describe_segment_opts
# ---------------------------------------------------------------------------

def test_describe_none():
    assert "whole audience" in describe_segment_opts(None)


def test_describe_conditions_joined_by_match():
    opts = build_segment_opts(tag_ids=[111], not_tag_ids=[222], match="all")
    desc = describe_segment_opts(opts)
    assert " AND " in desc
    assert "NOT " in desc

    opts_any = build_segment_opts(tag_ids=[111, 222], match="any")
    assert " OR " in describe_segment_opts(opts_any)


def test_describe_saved_segment():
    assert "987" in describe_segment_opts({"saved_segment_id": 987})
