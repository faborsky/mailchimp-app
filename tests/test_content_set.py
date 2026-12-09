"""campaign-content-set read-back verification, template-based drafts,
campaign-update --template-id refusal, image rewriting (src / background /
CSS url) and clean --json stdout. Behaviour mirrors live probes of the
Mailchimp API on 2026-11-24 (see docs/api-notes.md)."""

import json

import pytest

from mchimp import api
from mchimp.cli import build_parser
from mchimp.commands import files as files_mod
from mchimp.commands.campaigns import cmd_campaign_content_set, cmd_campaign_update
from mchimp.commands.templates import cmd_template_upload

TEMPLATE_DRAFT = {
    "id": "c1", "status": "save", "web_id": 111, "content_type": "template",
    "settings": {"subject_line": "Novinky", "from_name": "MF", "reply_to": "a@b.cz",
                 "template_id": 555},
    "recipients": {"list_id": "l1", "list_name": "Newsletter", "recipient_count": 10},
}
# A fresh empty draft reports content_type "template" with template_id 0 —
# it must NOT be refused (live probe 2026-11-24).
HTML_DRAFT = {**TEMPLATE_DRAFT, "content_type": "template",
              "settings": {**TEMPLATE_DRAFT["settings"], "template_id": 0}}

OLD = {"html": "<html><body><p>Staré tělo newsletteru ze šablony</p></body></html>",
       "plain_text": "Staré tělo newsletteru ze šablony"}
NEW_HTML = "<html><body><h1>Nový newsletter</h1><p>Úplně jiný obsah kampaně</p></body></html>"
FOOTER = "<center><p>Unsubscribe *|UNSUB|*</p></center>"


def _args(argv):
    return build_parser().parse_args(argv)


def _content_route(fake, after):
    """GET /content returns OLD until the PUT happened, then `after`."""
    def get_content(endpoint, payload):
        return after if fake.calls_for("PUT", "/campaigns/c1/content") else OLD
    fake.route("GET", "/campaigns/c1/content", get_content)


@pytest.fixture
def html_file(tmp_path):
    p = tmp_path / "new.html"
    p.write_text(NEW_HTML, encoding="utf-8")
    return str(p)


# ---------------------------------------------------------------------------
# campaign-content-set
# ---------------------------------------------------------------------------

def test_content_set_refuses_template_draft_before_writing(fake_api, html_file, capsys):
    fake_api.route("GET", "/campaigns/c1", TEMPLATE_DRAFT)
    with pytest.raises(SystemExit) as e:
        cmd_campaign_content_set(_args(["campaign-content-set", "--campaign-id", "c1",
                                        "--file", html_file, "--confirm"]))
    assert e.value.code == 1
    assert fake_api.calls_for("PUT") == []
    err = capsys.readouterr().err
    assert "template 555" in err and "campaign-create" in err


def test_content_set_html_draft_regenerates_plain_and_verifies(fake_api, html_file, capsys):
    fake_api.route("GET", "/campaigns/c1", HTML_DRAFT)
    _content_route(fake_api, {"html": NEW_HTML.replace("</body>", FOOTER + "</body>"),
                              "plain_text": "Nový newsletter Úplně jiný obsah kampaně"})
    cmd_campaign_content_set(_args(["campaign-content-set", "--campaign-id", "c1",
                                    "--file", html_file, "--confirm", "--json"]))
    (_, _, body), = fake_api.calls_for("PUT", "/campaigns/c1/content")
    assert body == {"html": NEW_HTML, "plain_text": ""}  # "" = regenerate plain text
    assert json.loads(capsys.readouterr().out)["verified"] is True


def test_content_set_dies_when_html_reverted(fake_api, html_file):
    fake_api.route("GET", "/campaigns/c1", HTML_DRAFT)
    # The live failure mode: plain text is new, HTML silently reverted.
    _content_route(fake_api, {"html": OLD["html"], "plain_text": "Nový newsletter"})
    with pytest.raises(SystemExit) as e:
        cmd_campaign_content_set(_args(["campaign-content-set", "--campaign-id", "c1",
                                        "--file", html_file, "--confirm"]))
    assert e.value.code == 1


def test_content_set_detects_missing_one_word_edit(fake_api, tmp_path):
    edited = OLD["html"].replace("Staré tělo", "Staré PROBEWORD tělo")
    f = tmp_path / "e.html"
    f.write_text(edited, encoding="utf-8")
    fake_api.route("GET", "/campaigns/c1", HTML_DRAFT)
    _content_route(fake_api, {"html": OLD["html"] + FOOTER, "plain_text": "x"})
    with pytest.raises(SystemExit):
        cmd_campaign_content_set(_args(["campaign-content-set", "--campaign-id", "c1",
                                        "--file", str(f), "--confirm"]))


def test_content_set_dies_when_plain_text_stays_stale(fake_api, html_file, capsys):
    fake_api.route("GET", "/campaigns/c1", HTML_DRAFT)
    _content_route(fake_api, {"html": NEW_HTML, "plain_text": OLD["plain_text"]})
    with pytest.raises(SystemExit):
        cmd_campaign_content_set(_args(["campaign-content-set", "--campaign-id", "c1",
                                        "--file", html_file, "--confirm"]))
    assert "plain-text" in capsys.readouterr().err


def test_content_set_dry_run_json_is_parseable_and_writes_nothing(fake_api, html_file, capsys):
    fake_api.route("GET", "/campaigns/c1", HTML_DRAFT)
    cmd_campaign_content_set(_args(["campaign-content-set", "--campaign-id", "c1",
                                    "--file", html_file, "--json"]))
    assert json.loads(capsys.readouterr().out)["dry_run"] is True
    assert fake_api.calls_for("PUT") == []


# ---------------------------------------------------------------------------
# campaign-update --template-id
# ---------------------------------------------------------------------------

def test_campaign_update_template_id_refuses_before_any_api_call(fake_api, capsys):
    with pytest.raises(SystemExit):
        cmd_campaign_update(_args(["campaign-update", "--campaign-id", "c1",
                                   "--template-id", "777", "--confirm"]))
    assert fake_api.calls == []
    assert "campaign-content-set" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# process_html_images
# ---------------------------------------------------------------------------

def test_images_rewritten_in_src_background_and_css_url(tmp_path, monkeypatch, capsys):
    img = tmp_path / "images"
    img.mkdir()
    for name in ("logo.png", "bg.jpg", "cta.png", "hero.png"):
        (img / name).write_bytes(b"x")
    uploads = []

    def fake_upload(path, folder_id=None):
        uploads.append(path)
        name = path.rsplit("/", 1)[-1]
        return {"id": "1", "name": name, "full_size_url": f"https://cdn.example/{name}"}

    monkeypatch.setattr(files_mod, "upload_image", fake_upload)
    html = ('<img src="images/logo.png"><td background="images/bg.jpg">'
            '<a style="background-image:url(\'images/cta.png\')">'
            '<style>.h{background:url(images/hero.png)}</style>'
            '<img src="https://keep.example/x.png"><img src="images/logo.png">')
    out = files_mod.process_html_images(html, str(tmp_path))
    assert 'src="https://cdn.example/logo.png"' in out
    assert 'background="https://cdn.example/bg.jpg"' in out
    assert "url('https://cdn.example/cta.png')" in out
    assert "url(https://cdn.example/hero.png)" in out
    assert "https://keep.example/x.png" in out
    assert len(uploads) == 4  # duplicate logo uploaded once
    assert capsys.readouterr().out == ""  # progress goes to stderr


def test_template_upload_json_stdout_is_pure_json(tmp_path, fake_api, monkeypatch, capsys):
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "a.png").write_bytes(b"x")
    page = tmp_path / "t.html"
    page.write_text('<img src="images/a.png">', encoding="utf-8")
    monkeypatch.setattr(files_mod, "upload_image",
                        lambda p, f=None: {"id": "1", "name": "a.png",
                                           "full_size_url": "https://cdn.example/a.png"})
    fake_api.route("POST", "/templates", {"id": 42, "name": "T"})
    cmd_template_upload(_args(["template-upload", "--file", str(page), "--name", "T",
                               "--images-dir", str(tmp_path), "--json"]))
    assert json.loads(capsys.readouterr().out)["template_id"] == 42


def test_gate_json_dry_run(capsys):
    args = _args(["campaign-delete", "--campaign-id", "c1", "--json"])
    assert api.gate(args, "  DELETE /campaigns/c1") is False
    assert json.loads(capsys.readouterr().out)["dry_run"] is True
