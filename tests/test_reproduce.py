"""Reproduction tools: the release parts reassemble into the same files, a
corrupt part is refused, and an unsafe archive path is refused."""

import importlib.util
import io
import json
import os
import tarfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _tool(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "tools", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tree(base):
    files = {
        "data/pools/arvores/x/seed0/register.npz": os.urandom(3 * 1024 * 1024 + 17),
        "results/campaigns/avaliacao/campaign.json": b'{"consultas": "q.jsonl"}',
        "results/campaigns/avaliacao/plan.jsonl": b'{"job_id": "j0"}\n',
        "results/campaigns/avaliacao/runs/j0.json": b'{"job_id": "j0"}',
        "results/campaigns/avaliacao/certificates/abc.jsonl.zst": os.urandom(1000),
        "results/campaigns/avaliacao/claims/j0.L": b"{}",
        "results/campaigns/avaliacao/instances/h.bin": b"inst",
        "results/avaliacao/relatorio.md": b"report",
    }
    for rel, data in files.items():
        p = os.path.join(base, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(data)
    return files


def test_pack_and_fetch_round_trip(tmp_path, monkeypatch):
    pack, fetch = _tool("repro_pack"), _tool("repro_fetch")
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    dst.mkdir()
    files = _tree(src)
    monkeypatch.chdir(src)
    monkeypatch.setattr(pack, "containers_running", lambda: False)
    assert pack.main(["--out", str(tmp_path / "parts"), "--tag", "t", "--part-mb", "1",
                      "--campaigns", "avaliacao"]) == 0
    man = json.load(open(tmp_path / "parts" / "MANIFEST.json"))
    assert len(man["arquivos"]["pools.tar"]["parts"]) >= 3          # 3 MiB of pool in 1 MiB parts
    assert man["campanhas"]["avaliacao"] == {"jobs_planejados": 1, "registros": 1, "certificados": 1}
    monkeypatch.chdir(dst)
    assert fetch.main(["--from", str(tmp_path / "parts")]) == 0
    for rel, data in files.items():
        p = dst / rel
        if "/claims/" in rel or "/instances/" in rel:
            assert not p.exists() and p.parent.is_dir()                # directory kept, content not stored
        else:
            assert p.read_bytes() == data
    # a corrupt part is refused before anything is extracted
    part = tmp_path / "parts" / man["arquivos"]["pools.tar"]["parts"][1]["file"]
    raw = bytearray(part.read_bytes())
    raw[10] ^= 1
    part.write_bytes(bytes(raw))
    other = tmp_path / "other"
    other.mkdir()
    monkeypatch.chdir(other)
    assert fetch.main(["--from", str(tmp_path / "parts"), "--only", "pools"]) == 1
    assert not (other / "data" / "pools").exists()


def test_fetch_refuses_paths_outside_the_destination(tmp_path):
    fetch = _tool("repro_fetch")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        info = tarfile.TarInfo("../evil.txt")
        info.size = 1
        tar.addfile(info, io.BytesIO(b"x"))
    buf.seek(0)
    with tarfile.open(fileobj=buf, mode="r|") as tar:
        with pytest.raises(RuntimeError):
            list(fetch.safe_members(tar, str(tmp_path), False, []))


def test_certificates_only_release(tmp_path, monkeypatch):
    """The article branch carries pools and records in git; the release holds the
    certificates alone, and the fetch takes every archive the manifest lists."""
    pack, fetch = _tool("repro_pack"), _tool("repro_fetch")
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    dst.mkdir()
    files = _tree(src)
    monkeypatch.chdir(src)
    monkeypatch.setattr(pack, "containers_running", lambda: False)
    assert pack.main(["--out", str(tmp_path / "parts"), "--tag", "t", "--only", "certificates",
                      "--campaigns", "avaliacao"]) == 0
    man = json.load(open(tmp_path / "parts" / "MANIFEST.json"))
    assert list(man["arquivos"]) == ["certificates.tar"]
    monkeypatch.chdir(dst)
    assert fetch.main(["--from", str(tmp_path / "parts")]) == 0
    cert = "results/campaigns/avaliacao/certificates/abc.jsonl.zst"
    assert (dst / cert).read_bytes() == files[cert]
    assert not (dst / "data").exists()
    assert fetch.main(["--from", str(tmp_path / "parts"), "--only", "pools"]) == 1
