"""Merges the entries of a release-please changelog that update the same dependency.

Renovate opens a pull request for every new version of a dependency, so a release can list the same
dependency many times, once per version:

    * **deps:** update dependency tar to v8.0.3 ([#649](…)) ([39b5349](…))
    * **deps:** update dependency tar to v8.1.3 ([#673](…)) ([cef13e0](…))

They become one entry with the text and the commit of the newest update and the links of all pull
requests:

    * **deps:** update dependency tar to v8.1.3 ([#649](…), [#673](…)) ([cef13e0](…))

Entries are merged within their section (`### Dependencies`) when they have the same scope and the
same text without the version: `update <name> to <version>`, where the version starts with a digit
or a `v` and a digit or is a commit hash, optionally followed by `[security]`. Entries with exactly
the same text, like `lock file maintenance`, are merged as well. The newest
entry is the one with the highest pull request number. Entries without a pull request link and
entries with more lines (a commit body or breaking change notes) stay as they are. All other lines
are kept as they are.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# One entry as release-please writes it: the optional scope, the text, the links of the pull
# requests in parentheses and the link of the commit in parentheses.
ENTRY = re.compile(
    r'^(?P<bullet>[*-] )'
    r'(?P<scope>\*\*[^*]+:\*\* )?'
    r'(?P<text>.+?)'
    r' \((?P<prs>\[#\d+\]\([^()\s]+\)(?:, \[#\d+\]\([^()\s]+\))*)\)'
    r'(?P<commit> \(\[[0-9a-f]{7,40}\]\([^()\s]+\)\))?$'
)
PR_LINK = re.compile(r'\[#(?P<number>\d+)\]\([^()\s]+\)')
# The version at the end of a Renovate title: "update X to v1.2.3", "update X digest to abc1234",
# "update X to v8 [security]". Other texts, like "send mails to admins", keep their end.
VERSION = re.compile(r'^(?P<name>update .+) to (?:v?\d\S*|[0-9a-f]{7,40})(?: \[security\])?$')
# A heading starts a new section; entries are only merged within one.
HEADING = re.compile(r'^#{1,6} ')
# The heading of a release in CHANGELOG.md: "## [1.2.3](…) (2026-01-02)", "### [1.2.3]" or, without
# a link to compare, "## 1.0.0 (2026-01-02)"
RELEASE_HEADING = re.compile(r'^#{2,6} (?:\[|v?\d+\.\d+\.\d+)')


@dataclass
class Entry:
    """A changelog entry that can be merged with others."""

    index: int  # position in the lines of the text
    bullet: str
    scope: str
    text: str
    prs: dict[int, str]  # pull request number → its Markdown link
    commit: str

    @property
    def key(self) -> tuple[str, str]:
        version = VERSION.match(self.text)
        return self.scope, version['name'] if version else self.text

    def render(self) -> str:
        links = ', '.join(self.prs[number] for number in sorted(self.prs))
        return f'{self.bullet}{self.scope}{self.text} ({links}){self.commit}'


def parse_entry(index: int, line: str) -> Entry | None:
    """Parses a line into an entry, or returns None if it is no single-line entry with a PR link."""
    match = ENTRY.match(line)
    if not match:
        return None
    prs = {int(link['number']): link[0] for link in PR_LINK.finditer(match['prs'])}
    return Entry(
        index=index,
        bullet=match['bullet'],
        scope=match['scope'] or '',
        text=match['text'],
        prs=prs,
        commit=match['commit'] or '',
    )


def has_continuation(lines: list[str], index: int) -> bool:
    """Whether the entry at the index has more lines: the next line that is not blank is indented."""
    for line in lines[index + 1 :]:
        if line.strip():
            return line[0] in ' \t'
    return False


def merge_section(lines: list[str]) -> list[str]:
    """Merges the entries of one section, which has no headings."""
    groups: dict[tuple[str, str], list[Entry]] = {}
    for index, line in enumerate(lines):
        if has_continuation(lines, index):
            continue
        entry = parse_entry(index, line)
        if entry:
            groups.setdefault(entry.key, []).append(entry)

    result: list[str | None] = list(lines)
    for entries in groups.values():
        if len(entries) < 2:
            continue
        newest = max(entries, key=lambda entry: max(entry.prs))
        prs: dict[int, str] = {}
        for entry in entries:
            prs.update(entry.prs)
            result[entry.index] = None
        merged = Entry(newest.index, newest.bullet, newest.scope, newest.text, prs, newest.commit)
        result[entries[0].index] = merged.render()
    return [line for line in result if line is not None]


def merge_lines(lines: list[str]) -> list[str]:
    """Merges the entries of every section in the lines."""
    result: list[str] = []
    section: list[str] = []
    for line in lines:
        if HEADING.match(line):
            result.extend(merge_section(section))
            result.append(line)
            section = []
        else:
            section.append(line)
    result.extend(merge_section(section))
    return result


def merge_notes(text: str) -> str:
    """Merges the entries of release notes, for example the body of a GitHub release."""
    return '\n'.join(merge_lines(text.split('\n')))


def merge_changelog(text: str) -> str:
    """Merges the entries of the newest release in a CHANGELOG.md, the one release-please adds.

    The lines before its heading and the older releases stay as they are.
    """
    lines = text.split('\n')
    headings = [index for index, line in enumerate(lines) if RELEASE_HEADING.match(line)]
    if not headings:
        return text
    start = headings[0]
    end = headings[1] if len(headings) > 1 else len(lines)
    return '\n'.join(lines[:start] + merge_lines(lines[start:end]) + lines[end:])
