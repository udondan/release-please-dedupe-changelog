# Notes for coding agents

Instructions for coding agents. `CLAUDE.md` is a symlink to this file.

Read [CONTRIBUTING.md](CONTRIBUTING.md) before you change anything: its rules for setup, tests and commits apply to agents too. Run `mise run hooks` before the first commit, and never bypass the hooks with `--no-verify`.

## Layout

| Path                               | Content                                                                     |
| ---------------------------------- | --------------------------------------------------------------------------- |
| `action.yml`                       | the action, passes its inputs to `scripts/action.sh`                        |
| `scripts/action.sh`                | the two modes: finds the release PRs or the release, commits or edits       |
| `run.sh`                           | finds Python 3.10+ on the runner and runs the package with `-I`             |
| `release_please_dedupe_changelog/` | the tool, run as `python3 release_please_dedupe_changelog changelog\|notes` |
| `├ dedupe.py`                      | parsing and merging of the entries                                          |
| `├ cli.py`                         | command line, Markdown from stdin to stdout                                 |
| `tests/unit/`                      | pytest tests; `test_action.py` runs `scripts/action.sh` with a fake `gh`    |
| `tests/unit/fixtures/`             | the body of a release PR and its merged form                                |
