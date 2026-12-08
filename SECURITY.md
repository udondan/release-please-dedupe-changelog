# Security

## Reporting a vulnerability

Please report vulnerabilities privately through
[GitHub security advisories](https://github.com/udondan/release-please-dedupe-changelog/security/advisories/new),
not in a public issue.

## Scope

- The token is used only by `gh`, for the GitHub API of the repository: to list
  the open release pull requests, read and write the changelog file on their
  branches, and read and edit the notes of a release.
- The tool runs the runner's Python with `-I` (isolated mode), so files in the
  checked out repository can't replace its modules and `PYTHON*` variables don't
  affect it. It uses only the standard library and downloads nothing.
- Inputs reach the script as environment variables and are never placed into
  scripts.
- The changelog commit names the blob it was computed from, so GitHub refuses it
  instead of replacing changes that were pushed in the meantime.
