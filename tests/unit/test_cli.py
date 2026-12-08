import io
import runpy
import subprocess  # nosec B404 the tests run the scripts of this repository
import sys
from pathlib import Path

import pytest

from release_please_dedupe_changelog import __version__
from release_please_dedupe_changelog.cli import main

ROOT = Path(__file__).parents[2]
FIXTURES = Path(__file__).parent / 'fixtures'


class Stream(io.TextIOWrapper):
    """A text stream with a byte buffer, like sys.stdin and sys.stdout."""

    def __init__(self, data: bytes = b'') -> None:
        super().__init__(io.BytesIO(data), encoding='utf-8')


def run(monkeypatch: pytest.MonkeyPatch, args: list[str], data: bytes) -> bytes:
    stdin, stdout = Stream(data), Stream()
    monkeypatch.setattr(sys, 'stdin', stdin)
    monkeypatch.setattr(sys, 'stdout', stdout)
    assert main(args) == 0
    raw = stdout.buffer
    assert isinstance(raw, io.BytesIO)
    return raw.getvalue()


def test_notes(monkeypatch: pytest.MonkeyPatch) -> None:
    body = (FIXTURES / 'release-pr-body.md').read_bytes()
    assert run(monkeypatch, ['notes'], body) == (FIXTURES / 'release-pr-body.merged.md').read_bytes()


def test_changelog(monkeypatch: pytest.MonkeyPatch) -> None:
    body = (FIXTURES / 'release-pr-body.md').read_bytes()
    # The release heading of the body is the newest release
    assert run(monkeypatch, ['changelog'], body) == (FIXTURES / 'release-pr-body.merged.md').read_bytes()


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(['--version'])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == __version__


def test_unknown_kind(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(['other'])
    assert exit_info.value.code == 2
    assert 'invalid choice' in capsys.readouterr().err


def test_run_sh() -> None:
    body = (FIXTURES / 'release-pr-body.md').read_bytes()
    result = subprocess.run(  # nosec B603 B607 runs run.sh of this repository with bash from PATH
        ['bash', str(ROOT / 'run.sh'), 'notes'],
        input=body,
        capture_output=True,
        check=True,
    )
    assert result.stdout == (FIXTURES / 'release-pr-body.merged.md').read_bytes()


def test_package_entry_point() -> None:
    result = subprocess.run(  # nosec B603 runs the package of this repository with the current Python
        [sys.executable, '-I', str(ROOT / 'release_please_dedupe_changelog'), '--version'],
        capture_output=True,
        check=True,
        text=True,
    )
    assert result.stdout.strip() == __version__


# The subprocess above isn't measured, so the tests below run __main__.py in this process.


def test_main_module(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(sys, 'argv', ['release_please_dedupe_changelog', '--version'])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module('release_please_dedupe_changelog', run_name='__main__')
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == __version__


def test_main_path(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    # Run as a path, the package adds its parent directory to sys.path.
    monkeypatch.setattr(sys, 'path', list(sys.path))
    monkeypatch.setattr(sys, 'argv', ['release_please_dedupe_changelog', '--version'])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(ROOT / 'release_please_dedupe_changelog'), run_name='__main__')
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == __version__
    assert sys.path[0] == str(ROOT)


def test_main_old_python(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, 'version_info', (3, 9, 18))
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module('release_please_dedupe_changelog', run_name='__main__')
    assert exit_info.value.code == 'release-please-dedupe-changelog needs Python 3.10 or newer'
