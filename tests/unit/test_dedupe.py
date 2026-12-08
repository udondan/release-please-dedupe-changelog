from pathlib import Path

import pytest

from release_please_dedupe_changelog.dedupe import merge_changelog, merge_notes, parse_entry

FIXTURES = Path(__file__).parent / 'fixtures'
URL = 'https://github.com/owner/repo'


def entry(text: str, *prs: int, commit: str | None = 'abc1234', scope: str = '**deps:** ') -> str:
    links = ', '.join(f'[#{pr}]({URL}/issues/{pr})' for pr in prs)
    line = f'* {scope}{text} ({links})'
    if commit:
        line += f' ([{commit}]({URL}/commit/{commit}))'
    return line


def test_release_pr_body() -> None:
    body = (FIXTURES / 'release-pr-body.md').read_text()
    expected = (FIXTURES / 'release-pr-body.merged.md').read_text()
    assert merge_notes(body) == expected


def test_idempotent() -> None:
    merged = (FIXTURES / 'release-pr-body.merged.md').read_text()
    assert merge_notes(merged) == merged


def test_newest_by_pull_request_number() -> None:
    # release-please sorts the entries by text, so v8.0.10 comes before v8.0.9
    notes = '\n'.join(
        [
            '### Dependencies',
            '',
            entry('update dependency tar to v8.0.10', 12, commit='bbbbbbb'),
            entry('update dependency tar to v8.0.9', 11, commit='aaaaaaa'),
            '',
        ]
    )
    assert merge_notes(notes) == '\n'.join(
        [
            '### Dependencies',
            '',
            entry('update dependency tar to v8.0.10', 11, 12, commit='bbbbbbb'),
            '',
        ]
    )


@pytest.mark.parametrize(
    ('first', 'second'),
    [
        ('update actions/checkout digest to 1111111', 'update actions/checkout digest to 2222222'),
        ('update actions/checkout action to v5', 'update actions/checkout action to v6'),
        ('update dependency tar to v7 [security]', 'update dependency tar to v8'),
        ('lock file maintenance', 'lock file maintenance'),
    ],
)
def test_renovate_titles(first: str, second: str) -> None:
    notes = f'{entry(first, 1)}\n{entry(second, 2)}'
    assert merge_notes(notes) == entry(second, 1, 2)


def test_entry_at_the_place_of_the_first() -> None:
    notes = '\n'.join(
        [
            entry('update dependency a to v2', 5),
            entry('update dependency b to v1', 3),
            entry('update dependency a to v3', 7),
        ]
    )
    assert merge_notes(notes) == '\n'.join(
        [
            entry('update dependency a to v3', 5, 7),
            entry('update dependency b to v1', 3),
        ]
    )


def test_merged_entries_merge_again() -> None:
    notes = f'{entry("update dependency a to v3", 5, 7)}\n{entry("update dependency a to v4", 7, 9)}'
    assert merge_notes(notes) == entry('update dependency a to v4', 5, 7, 9)


def test_different_dependencies_stay() -> None:
    notes = f'{entry("update dependency a to v2", 1)}\n{entry("update dependency b to v2", 2)}'
    assert merge_notes(notes) == notes


def test_different_scopes_stay() -> None:
    notes = f'{entry("update dependency a to v2", 1)}\n{entry("update dependency a to v3", 2, scope="")}'
    assert merge_notes(notes) == notes


def test_without_scope() -> None:
    notes = f'{entry("update dependency a to v2", 1, scope="")}\n{entry("update dependency a to v3", 2, scope="")}'
    assert merge_notes(notes) == entry('update dependency a to v3', 1, 2, scope='')


def test_without_commit() -> None:
    notes = f'{entry("update a to v2", 1, commit=None)}\n{entry("update a to v3", 2, commit=None)}'
    assert merge_notes(notes) == entry('update a to v3', 1, 2, commit=None)


def test_sections_stay_apart() -> None:
    notes = '\n'.join(
        [
            '### Bug Fixes',
            entry('update dependency a to v2', 1),
            '### Dependencies',
            entry('update dependency a to v3', 2),
        ]
    )
    assert merge_notes(notes) == notes


def test_entries_without_pull_request_stay() -> None:
    lines = [
        f'* **deps:** update dependency a to v2 ([aaaaaaa]({URL}/commit/aaaaaaa))',
        f'* **deps:** update dependency a to v3 ([bbbbbbb]({URL}/commit/bbbbbbb))',
    ]
    notes = '\n'.join(lines)
    assert merge_notes(notes) == notes


def test_entries_with_more_lines_stay() -> None:
    notes = '\n'.join(
        [
            entry('update dependency a to v2', 1),
            '  * breaking: the API changed',
            entry('update dependency a to v3', 2),
            entry('update dependency a to v4', 3),
        ]
    )
    assert merge_notes(notes) == '\n'.join(
        [
            entry('update dependency a to v2', 1),
            '  * breaking: the API changed',
            entry('update dependency a to v4', 2, 3),
        ]
    )


@pytest.mark.parametrize(
    ('first', 'second'),
    [
        ('send notifications to admins', 'send notifications to owners'),
        ('update docs to latest', 'update docs to stable'),
        ('add update of a to v2', 'add update of a to v3'),
    ],
)
def test_other_texts_ending_in_to_stay(first: str, second: str) -> None:
    notes = f'{entry(first, 1)}\n{entry(second, 2)}'
    assert merge_notes(notes) == notes


def test_entries_with_more_lines_after_blank_line_stay() -> None:
    notes = '\n'.join(
        [
            entry('update dependency a to v1', 1),
            '',
            '  migrate the config first',
            '',
            entry('update dependency a to v2', 2),
            '',
            entry('update dependency a to v3', 3),
            '',
        ]
    )
    assert merge_notes(notes) == '\n'.join(
        [
            entry('update dependency a to v1', 1),
            '',
            '  migrate the config first',
            '',
            entry('update dependency a to v3', 2, 3),
            '',
            '',
        ]
    )


def test_dash_bullets() -> None:
    first = entry('update a to v2', 1).replace('* ', '- ', 1)
    second = entry('update a to v3', 2).replace('* ', '- ', 1)
    assert merge_notes(f'{first}\n{second}') == entry('update a to v3', 1, 2).replace('* ', '- ', 1)


def test_parse_entry_rejects_other_lines() -> None:
    assert parse_entry(0, 'some text') is None
    assert parse_entry(0, '* update a to v2') is None


def test_changelog_only_newest_release() -> None:
    old = [entry('update a to v1', 1), entry('update a to v2', 2)]
    new = [entry('update a to v3', 3), entry('update a to v4', 4)]
    changelog = '\n'.join(
        [
            '# Changelog',
            '',
            '## [1.1.0](https://example.com) (2026-01-02)',
            '',
            '### Dependencies',
            '',
            *new,
            '',
            '### [1.0.0](https://example.com) (2026-01-01)',
            '',
            *old,
            '',
        ]
    )
    assert merge_changelog(changelog) == '\n'.join(
        [
            '# Changelog',
            '',
            '## [1.1.0](https://example.com) (2026-01-02)',
            '',
            '### Dependencies',
            '',
            entry('update a to v4', 3, 4),
            '',
            '### [1.0.0](https://example.com) (2026-01-01)',
            '',
            *old,
            '',
        ]
    )


def test_changelog_with_one_release() -> None:
    heading = '# Changelog\n\n## [1.0.0](https://example.com)\n\n'
    changelog = f'{heading}{entry("update a to v1", 1)}\n{entry("update a to v2", 2)}\n'
    assert merge_changelog(changelog) == f'{heading}{entry("update a to v2", 1, 2)}\n'


def test_changelog_heading_without_link() -> None:
    old = f'## 1.0.0 (2026-01-01)\n\n{entry("update a to v1", 1)}\n{entry("update a to v2", 2)}\n'
    changelog = (
        f'# Changelog\n\n## 1.1.0 (2026-01-02)\n\n{entry("update a to v3", 3)}\n{entry("update a to v4", 4)}\n\n{old}'
    )
    merged = f'# Changelog\n\n## 1.1.0 (2026-01-02)\n\n{entry("update a to v4", 3, 4)}\n\n{old}'
    assert merge_changelog(changelog) == merged


def test_changelog_without_release() -> None:
    changelog = f'# Changelog\n\n{entry("update a to v1", 1)}\n{entry("update a to v2", 2)}\n'
    assert merge_changelog(changelog) == changelog


def test_crlf_lines_stay() -> None:
    # release-please writes LF line endings; other lines are left alone
    notes = f'{entry("update a to v1", 1)}\r\n{entry("update a to v2", 2)}\r\n'
    assert merge_notes(notes) == notes
