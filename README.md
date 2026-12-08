# release-please dedupe changelog

[![Release](https://img.shields.io/github/v/release/udondan/release-please-dedupe-changelog)](https://github.com/udondan/release-please-dedupe-changelog/releases/latest)
[![Marketplace](https://img.shields.io/badge/marketplace-release--please--dedupe--changelog-blue?logo=github)](https://github.com/marketplace/actions/release-please-dedupe-changelog)
[![Test](https://github.com/udondan/release-please-dedupe-changelog/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/udondan/release-please-dedupe-changelog/actions/workflows/test.yml?query=branch%3Amain)
[![Coverage](https://codecov.io/gh/udondan/release-please-dedupe-changelog/graph/badge.svg)](https://codecov.io/gh/udondan/release-please-dedupe-changelog)
[![Maintainability](https://qlty.sh/gh/udondan/projects/release-please-dedupe-changelog/maintainability.svg)](https://qlty.sh/gh/udondan/projects/release-please-dedupe-changelog)
[![License](https://img.shields.io/github/license/udondan/release-please-dedupe-changelog)](https://github.com/udondan/release-please-dedupe-changelog/blob/main/LICENSE)

A GitHub Action that merges the changelog entries of a
[release-please](https://github.com/googleapis/release-please) release that
update the same dependency.

Renovate opens a pull request for every new version of a dependency. When a
dependency gets several updates between two releases, release-please lists each
of them:

```text
### Dependencies

* **deps:** update dependency tar to v8.0.3 ([#649](…)) ([39b5349](…))
* **deps:** update dependency tar to v8.0.4 ([#653](…)) ([c4e81f0](…))
* **deps:** update dependency tar to v8.1.3 ([#673](…)) ([cef13e0](…))
```

The action turns them into one entry, with the text and the commit of the newest
update and the links of all pull requests:

```text
### Dependencies

* **deps:** update dependency tar to v8.1.3 ([#649](…), [#653](…), [#673](…)) ([cef13e0](…))
```

## Usage

release-please writes the changelog to the branch of its release pull request,
and takes the release notes from the body of that pull request. The action has
two modes for these two places:

- `changelog` merges the entries of the newest release in the changelog file of
  every open release pull request, with a commit to its branch. Run it after
  release-please when no release was created. release-please rebuilds the branch
  when new commits change the release notes, and the next run merges again.
- `release` merges the entries in the notes of the release that release-please
  just created. Drafts work as well.

The body of the release pull request is left as it is: when it differs from the
body that release-please generates, release-please rebuilds the pull request on
every run.

```yaml
permissions:
  contents: read

concurrency: release-please

jobs:
  release-please:
    runs-on: ubuntu-latest
    outputs:
      release_created: ${{ steps.release.outputs.release_created }}
      tag_name: ${{ steps.release.outputs.tag_name }}
    steps:
      - id: release
        uses: googleapis/release-please-action@v5
        with:
          token: ${{ secrets.RELEASE_TOKEN }}

  changelog:
    needs: release-please
    if: needs.release-please.outputs.release_created != 'true'
    runs-on: ubuntu-latest
    steps:
      - uses: udondan/release-please-dedupe-changelog@v1
        with:
          mode: changelog
          token: ${{ secrets.RELEASE_TOKEN }}

  release-notes:
    needs: release-please
    if: needs.release-please.outputs.release_created == 'true'
    runs-on: ubuntu-latest
    steps:
      - uses: udondan/release-please-dedupe-changelog@v1
        with:
          mode: release
          token: ${{ secrets.RELEASE_TOKEN }}
          tag: ${{ needs.release-please.outputs.tag_name }}
```

`RELEASE_TOKEN` is a personal access token or the token of a GitHub App with
write access to the contents of the repository. The workflow token works for the
release mode, but a commit made with it doesn't start the workflows of the
release pull request, so the checks of the commit in changelog mode never run.

## Inputs

| Input            | Default                                                     | Description                                                          |
| ---------------- | ----------------------------------------------------------- | -------------------------------------------------------------------- |
| `mode`           |                                                             | `changelog` or `release`, see above                                  |
| `token`          |                                                             | Token with write access to the contents of the repository            |
| `tag`            |                                                             | Tag of the release, for the release mode                             |
| `changelog-path` | `CHANGELOG.md`                                              | Path of the changelog file in the repository, for the changelog mode |
| `label`          | `autorelease: pending`                                      | Label of the release pull requests, for the changelog mode           |
| `commit-message` | `chore: merge repeated dependency updates in the changelog` | Message of the commit to the branch of a release pull request        |
| `repository`     | the repository of the workflow                              | Repository as `owner/name`                                           |

## Outputs

| Output    | Description                                                                    |
| --------- | ------------------------------------------------------------------------------ |
| `changed` | `true` if the changelog of a release pull request or the release notes changed |

## What is merged

- Entries in the same section (`### Dependencies`) with the same scope
  (`**deps:**`) and the same text apart from the version at the end:
  `update <name> to <version>`, also with `[security]` after the version. The
  version starts with a digit, or with `v` and a digit, or is a commit hash.
  This covers the titles of Renovate, such as `update dependency x to v2`,
  `update x digest to abc1234`, `update x action to v5` and
  `update x monorepo to v3`.
- Entries with exactly the same text, such as `lock file maintenance`.

The newest entry is the one with the highest pull request number. The merged
entry takes its place at the position of the first of them.

These stay as they are:

- Entries without a pull request link.
- Entries with more lines, such as a commit body or breaking change notes, also
  after a blank line.
- Every other line, and in changelog mode every release but the newest.

The changelog is changed through the GitHub API: the commit names the version of
the file it read, so it fails instead of replacing changes when the branch
changed in the meantime.

## Requirements

The action runs bash, `gh`, `jq` and the Python of the runner (3.10 or newer,
standard library only). GitHub-hosted runners have all of them.

## License

[Apache 2.0](https://github.com/udondan/release-please-dedupe-changelog/blob/main/LICENSE)
