"""Parser smoke tests: every command parses, write commands carry --confirm,
campaign-send keeps its hard gate, scheduling stays unimplemented."""


import pytest

from mchimp.cli import build_parser

WRITE_COMMANDS = [
    "campaign-create", "campaign-update", "campaign-content-set",
    "campaign-replicate", "campaign-resend", "campaign-delete",
    "campaign-unschedule", "campaign-cancel-send",
    "template-update", "template-delete",
    "member-tag", "member-add", "member-archive",
    "segment-create", "segment-update", "segment-delete",
    "segment-members-add", "segment-members-remove",
]


def _sub_actions(parser):
    for action in parser._actions:
        if hasattr(action, "choices") and isinstance(action.choices, dict):
            return action.choices
    raise AssertionError("no subparsers found")


def test_all_write_commands_have_confirm_flag():
    subs = _sub_actions(build_parser())
    for name in WRITE_COMMANDS:
        flags = [f for a in subs[name]._actions for f in a.option_strings]
        assert "--confirm" in flags, f"{name} is missing --confirm"


def test_campaign_send_requires_confirm_subject():
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["campaign-send", "--campaign-id", "abc"])
    args = parser.parse_args(
        ["campaign-send", "--campaign-id", "abc", "--confirm-subject", "Subject"])
    assert args.confirm_subject == "Subject"


def test_campaign_schedule_is_hard_gated():
    # Scheduling exists since 3.0.0, but ONLY behind the same hard gate as
    # campaign-send: exact --confirm-subject required, no generic --confirm.
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["campaign-schedule", "--campaign-id", "x",
                           "--schedule-time", "2030-01-01T10:00:00Z"])
    args = parser.parse_args(["campaign-schedule", "--campaign-id", "x",
                              "--schedule-time", "2030-01-01T10:00:00Z",
                              "--confirm-subject", "Subject"])
    assert not hasattr(args, "confirm")


def test_stop_verbs_are_gated_writes():
    # unschedule + cancel-send only ever PREVENT delivery; they use the
    # standard --confirm write gate.
    parser = build_parser()
    for cmd in ("campaign-unschedule", "campaign-cancel-send"):
        args = parser.parse_args([cmd, "--campaign-id", "x", "--confirm"])
        assert args.confirm is True


def test_campaign_create_segment_flags_parse():
    parser = build_parser()
    args = parser.parse_args([
        "campaign-create", "--audience", "newsletter", "--subject", "S",
        "--tag", "Customer", "--not-tag", "kurz-hotovo",
        "--group", "Témata/Novinky", "--not-group", "Role/Marketér",
        "--match", "any", "--json",
    ])
    assert args.tag == ["Customer"]
    assert args.not_tag == ["kurz-hotovo"]
    assert args.group == ["Témata/Novinky"]
    assert args.not_group == ["Role/Marketér"]
    assert args.match == "any"
    assert args.confirm is False


def test_repeatable_tags():
    parser = build_parser()
    args = parser.parse_args([
        "campaign-create", "--audience", "newsletter", "--subject", "S",
        "--tag", "A", "--tag", "B",
    ])
    assert args.tag == ["A", "B"]


def test_member_add_requires_explicit_status():
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["member-add", "--audience", "newsletter", "--email", "a@b.cz"])


def test_every_command_parses_help():
    subs = _sub_actions(build_parser())
    assert len(subs) >= 53
    for name, sp in subs.items():
        assert sp.format_help()
