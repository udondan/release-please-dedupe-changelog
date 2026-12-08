"""Command line: reads Markdown from stdin and writes the merged Markdown to stdout."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from release_please_dedupe_changelog import __version__
from release_please_dedupe_changelog.dedupe import merge_changelog, merge_notes


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog='release-please-dedupe-changelog',
        description='Merges the changelog entries that update the same dependency.',
    )
    parser.add_argument('--version', action='version', version=__version__)
    parser.add_argument(
        'kind',
        choices=['changelog', 'notes'],
        help='changelog: a CHANGELOG.md, only its newest release is changed; notes: release notes',
    )
    args = parser.parse_args(argv)
    # Bytes, not text: the line endings and the encoding of the input are kept as they are
    text = sys.stdin.buffer.read().decode('utf-8')
    merge = merge_changelog if args.kind == 'changelog' else merge_notes
    sys.stdout.buffer.write(merge(text).encode('utf-8'))
    sys.stdout.buffer.flush()
    return 0
