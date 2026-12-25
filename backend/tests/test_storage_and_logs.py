import json
from dataclasses import replace

import pytest

from app import storage
from app.logs import redact, setup_logging


def test_downloads_allowed_when_there_is_room(config):
    config.ensure_dirs()
    storage.require_space(config, 1000)


def test_low_disk_pauses_downloads(config):
    config.ensure_dirs()
    with pytest.raises(storage.StorageLimitError, match="free space"):
        storage.require_space(replace(config, min_free_bytes=10**18))


def test_app_limit_pauses_downloads(config):
    config.ensure_dirs()
    with pytest.raises(storage.StorageLimitError, match="storage limit"):
        storage.require_space(replace(config, app_limit_bytes=10**6), 2 * 10**6)


def test_data_outside_the_project_still_counts(config, tmp_path):
    elsewhere = tmp_path.parent / f"{tmp_path.name}-external"
    elsewhere.mkdir()
    (elsewhere / "big").write_bytes(b"x" * 500_000)
    result = storage.report(replace(config, data_dir=elsewhere))
    assert result.data_bytes >= 500_000 and result.app_bytes >= result.data_bytes


def test_symlink_loops_are_harmless(tmp_path):
    (tmp_path / "loop").symlink_to(tmp_path)
    assert storage.directory_size(tmp_path) < 100_000


@pytest.mark.parametrize(
    "text",
    [
        "contact me@example.com",
        "api_key=hunter2",
        'headers {"Authorization": "Bearer hunter2"}',
        "GET /x?apikey=hunter2&y=1",
        "Bearer hunter2",
        "password: hunter2",
    ],
)
def test_secrets_never_reach_the_log(text):
    assert "hunter2" not in redact(text) and "example.com" not in redact(text)


def test_log_lines_are_json_and_errors_are_redacted(config):
    logger = setup_logging(config)
    try:
        raise ValueError("token=hunter2")
    except ValueError:
        logger.exception("failed for me@example.com")
    line = (config.log_dir / "almanac.log").read_text()
    assert json.loads(line)["level"] == "ERROR"
    assert "hunter2" not in line and "example.com" not in line
