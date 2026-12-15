from base64 import urlsafe_b64encode
from hashlib import sha256
from types import SimpleNamespace

import pytest

from desktop.build import checked_package_file, integrity_manifest


def test_manifest_covers_runtime_and_resources(tmp_path):
    root = tmp_path.resolve()
    runtime = root / "runtime"
    runtime.mkdir()
    data = runtime / "file with spaces.txt"
    data.write_bytes(b"test")
    launcher = root / "Meme Radar.exe"
    launcher.write_bytes(b"excluded")
    original = integrity_manifest(root, launcher)
    assert original == f"{sha256(b'test').hexdigest()}  runtime/file with spaces.txt\n"
    data.write_bytes(b"edited")
    assert original != integrity_manifest(root, launcher)
    data.unlink()
    with pytest.raises(ValueError):
        integrity_manifest(root, launcher)


def test_distribution_must_match_record(tmp_path):
    source = tmp_path / "module.py"
    source.write_bytes(b"test")
    digest = urlsafe_b64encode(sha256(b"test").digest()).decode("ascii").rstrip("=")
    record = SimpleNamespace(hash=SimpleNamespace(mode="sha256", value=digest))
    assert checked_package_file(source, record) == b"test"
    source.write_bytes(b"modified")
    with pytest.raises(ValueError):
        checked_package_file(source, record)
    with pytest.raises(ValueError):
        checked_package_file(source, SimpleNamespace(hash=None))
