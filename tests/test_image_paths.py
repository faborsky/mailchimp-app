"""Security: HTML image references may upload ONLY image files inside
--images-dir (no ../ escapes, absolute paths, symlinks out, or documents),
and template-update uploads nothing during a dry-run."""

import os

from mchimp.cli import build_parser
from mchimp.commands import files as files_mod
from mchimp.commands.templates import cmd_template_update


def _uploads(monkeypatch):
    calls = []
    monkeypatch.setattr(files_mod, "upload_image",
                        lambda path, folder_id=None: calls.append(path) or
                        {"id": "1", "name": os.path.basename(path),
                         "full_size_url": f"https://cdn.example/{os.path.basename(path)}"})
    return calls


def _tree(tmp_path):
    img = tmp_path / "site" / "images"
    img.mkdir(parents=True)
    (img / "ok.png").write_bytes(b"png")
    (img / "notes.pdf").write_bytes(b"pdf")
    (tmp_path / "secret.pdf").write_bytes(b"secret")
    (tmp_path / "secret.png").write_bytes(b"secret")
    os.symlink(tmp_path / "secret.png", img / "link.png")
    return tmp_path / "site"


def test_only_images_inside_dir_are_uploaded(tmp_path, monkeypatch, capsys):
    calls = _uploads(monkeypatch)
    site = _tree(tmp_path)
    html = ('<img src="images/ok.png">'
            '<img src="../secret.png">'
            f'<img src="{tmp_path / "secret.png"}">'
            '<td background="images/notes.pdf">'
            '<a style="background:url(images/link.png)">'
            '<img src="~/secret.png">')
    out = files_mod.process_html_images(html, str(site))
    assert [os.path.basename(c) for c in calls] == ["ok.png"]
    assert "https://cdn.example/ok.png" in out
    assert "../secret.png" in out          # refused refs stay untouched
    err = capsys.readouterr().err
    assert "outside --images-dir" in err
    assert "Absolute image path" in err
    assert "Not an image file" in err


def test_find_html_images_lists_without_uploading(tmp_path, monkeypatch):
    calls = _uploads(monkeypatch)
    site = _tree(tmp_path)
    found = files_mod.find_html_images('<img src="images/ok.png"><img src="../secret.png">',
                                       str(site))
    assert [os.path.basename(p) for p in found] == ["ok.png"]
    assert calls == []


def test_template_update_dry_run_uploads_nothing(tmp_path, monkeypatch, fake_api, capsys):
    calls = _uploads(monkeypatch)
    site = _tree(tmp_path)
    page = site / "t.html"
    page.write_text('<img src="images/ok.png">', encoding="utf-8")
    argv = ["template-update", "--template-id", "9", "--file", str(page),
            "--images-dir", str(site)]
    cmd_template_update(build_parser().parse_args(argv))
    assert calls == []
    assert fake_api.calls_for("PATCH") == []
    assert "Images to upload (1): ok.png" in capsys.readouterr().out

    fake_api.route("PATCH", "/templates/9", {"id": 9, "name": "T"})
    cmd_template_update(build_parser().parse_args(argv + ["--confirm"]))
    assert [os.path.basename(c) for c in calls] == ["ok.png"]
    body = fake_api.calls_for("PATCH", "/templates/9")[0][2]
    assert "https://cdn.example/ok.png" in body["html"]
