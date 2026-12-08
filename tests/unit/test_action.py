"""Tests of scripts/action.sh, with a fake gh on the PATH."""

import base64
import json
import os
import subprocess  # nosec B404 the tests run the scripts of this repository
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
FIXTURES = Path(__file__).parent / 'fixtures'
BODY = (FIXTURES / 'release-pr-body.md').read_text()
MERGED = (FIXTURES / 'release-pr-body.merged.md').read_text()

pytestmark = pytest.mark.skipif(sys.platform == 'win32', reason='the action runs bash with a fake gh script')

# Answers the calls of action.sh from state.json in its directory and logs them to calls.jsonl
FAKE_GH = """#!{python}
import json
import shutil
import sys
from pathlib import Path

state_dir = Path(__file__).parent
state = json.loads((state_dir / 'state.json').read_text())
args = sys.argv[1:]
with (state_dir / 'calls.jsonl').open('a') as log:
    log.write(json.dumps(args) + '\\n')


def value(flag):
    return args[args.index(flag) + 1]


if args[:2] == ['pr', 'list']:
    for branch in state['branches']:
        print(branch)
elif args[0] == 'api' and '-X' in args:
    shutil.copy(value('--input'), state_dir / 'put.json')
    print('https://github.com/owner/repo/commit/0000000')
elif args[0] == 'api' and any('/contents/' in arg for arg in args):
    if state.get('missing'):
        print('gh: Not Found (HTTP 404)', file=sys.stderr)
        sys.exit(1)
    if state.get('broken'):
        print('gh: Server Error (HTTP 500)', file=sys.stderr)
        sys.exit(1)
    print(state['sha'])
elif args[0] == 'api' and any('/git/blobs/' in arg for arg in args):
    sys.stdout.write(state['changelog'])
elif args[:2] == ['release', 'view']:
    sys.stdout.write(state['notes'])
elif args[:2] == ['release', 'edit']:
    shutil.copy(value('--notes-file'), state_dir / 'edited.md')
else:
    print('unexpected call: ' + ' '.join(args), file=sys.stderr)
    sys.exit(1)
"""


@dataclass
class Result:
    returncode: int
    stdout: str
    stderr: str
    output: str
    calls: list[list[str]]
    state_dir: Path


def run(tmp_path: Path, state: Mapping[str, object], **inputs: str) -> Result:
    state_dir = tmp_path / 'bin'
    state_dir.mkdir()
    gh = state_dir / 'gh'
    gh.write_text(FAKE_GH.format(python=sys.executable))
    gh.chmod(0o755)
    (state_dir / 'state.json').write_text(json.dumps(state))
    output = tmp_path / 'output'
    output.touch()
    env = {
        'PATH': f'{state_dir}{os.pathsep}{os.environ["PATH"]}',
        'GITHUB_OUTPUT': str(output),
        'INPUT_TOKEN': 'token',
        'INPUT_REPOSITORY': 'owner/repo',
        'INPUT_CHANGELOG_PATH': 'CHANGELOG.md',
        'INPUT_LABEL': 'autorelease: pending',
        'INPUT_COMMIT_MESSAGE': 'chore: merge',
        **{f'INPUT_{name.upper()}': value for name, value in inputs.items()},
    }
    result = subprocess.run(  # nosec B603 B607 runs the script of this repository with bash from PATH
        ['bash', str(ROOT / 'scripts' / 'action.sh')], env=env, capture_output=True, text=True, check=False
    )
    calls_file = state_dir / 'calls.jsonl'
    calls = [json.loads(line) for line in calls_file.read_text().splitlines()] if calls_file.exists() else []
    return Result(result.returncode, result.stdout, result.stderr, output.read_text(), calls, state_dir)


def changelog(text: str) -> str:
    return f'# Changelog\n\n{text.split("---", 1)[1].rsplit("---", 1)[0].strip()}\n\n## [0.1.0](https://example.com)\n'


def test_changelog_merged(tmp_path: Path) -> None:
    state = {'branches': ['release-please--branches--main'], 'sha': 'blobsha', 'changelog': changelog(BODY)}
    result = run(tmp_path, state, mode='changelog')
    assert result.returncode == 0, result.stderr
    assert result.output == 'changed=true\n'
    request = json.loads((result.state_dir / 'put.json').read_text())
    assert request['message'] == 'chore: merge'
    assert request['branch'] == 'release-please--branches--main'
    assert request['sha'] == 'blobsha'
    assert base64.b64decode(request['content']).decode() == changelog(MERGED)
    assert [
        'api',
        'repos/owner/repo/contents/CHANGELOG.md?ref=release-please--branches--main',
        '--jq',
        '.sha',
    ] in result.calls
    assert ['api', '-H', 'Accept: application/vnd.github.raw+json', 'repos/owner/repo/git/blobs/blobsha'] in (
        result.calls
    )


def test_changelog_path_and_branch_encoded(tmp_path: Path) -> None:
    state = {'branches': ['release/a b'], 'sha': 'blobsha', 'changelog': changelog(MERGED)}
    result = run(tmp_path, state, mode='changelog', changelog_path='docs/change log.md')
    assert result.returncode == 0, result.stderr
    assert ['api', 'repos/owner/repo/contents/docs/change%20log.md?ref=release%2Fa%20b', '--jq', '.sha'] in (
        result.calls
    )


def test_changelog_unchanged(tmp_path: Path) -> None:
    state = {'branches': ['release'], 'sha': 'blobsha', 'changelog': changelog(MERGED)}
    result = run(tmp_path, state, mode='changelog')
    assert result.returncode == 0, result.stderr
    assert result.output == 'changed=false\n'
    assert not (result.state_dir / 'put.json').exists()
    assert 'no entries to merge' in result.stdout


def test_changelog_no_pull_request(tmp_path: Path) -> None:
    result = run(tmp_path, {'branches': []}, mode='changelog')
    assert result.returncode == 0, result.stderr
    assert result.output == 'changed=false\n'
    assert 'No open pull request' in result.stdout


def test_changelog_missing(tmp_path: Path) -> None:
    result = run(tmp_path, {'branches': ['release'], 'missing': True}, mode='changelog')
    assert result.returncode == 0, result.stderr
    assert result.output == 'changed=false\n'
    assert 'release has no CHANGELOG.md' in result.stdout


def test_changelog_api_error(tmp_path: Path) -> None:
    result = run(tmp_path, {'branches': ['release'], 'broken': True}, mode='changelog')
    assert result.returncode == 1
    assert 'HTTP 500' in result.stderr
    assert result.output == ''


def test_release_merged(tmp_path: Path) -> None:
    result = run(tmp_path, {'notes': BODY}, mode='release', tag='v1.2.3')
    assert result.returncode == 0, result.stderr
    assert result.output == 'changed=true\n'
    assert (result.state_dir / 'edited.md').read_text() == MERGED
    assert ['release', 'view', 'v1.2.3', '--repo', 'owner/repo', '--json', 'body', '--template', '{{.body}}'] in (
        result.calls
    )


def test_release_unchanged(tmp_path: Path) -> None:
    result = run(tmp_path, {'notes': MERGED}, mode='release', tag='v1.2.3')
    assert result.returncode == 0, result.stderr
    assert result.output == 'changed=false\n'
    assert not (result.state_dir / 'edited.md').exists()


def test_release_without_tag(tmp_path: Path) -> None:
    result = run(tmp_path, {}, mode='release')
    assert result.returncode == 1
    assert 'the input tag is required' in result.stderr


def test_unknown_mode(tmp_path: Path) -> None:
    result = run(tmp_path, {}, mode='other')
    assert result.returncode == 1
    assert "The input mode must be changelog or release, not 'other'" in result.stderr


def test_without_token(tmp_path: Path) -> None:
    result = run(tmp_path, {}, mode='release', tag='v1.2.3', token='')  # nosec B106 empty test token
    assert result.returncode == 1
    assert 'the input token is required' in result.stderr
    assert result.calls == []
