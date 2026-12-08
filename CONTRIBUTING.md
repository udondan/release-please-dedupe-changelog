# Contributing

## Setup

[mise](https://mise.jdx.dev/) installs [uv](https://docs.astral.sh/uv/),
actionlint, shellcheck and zizmor in the versions of `mise.toml` and runs the
tasks below. uv runs the dev tools (pytest, ruff, mypy, coverage) from the `dev`
group of `pyproject.toml`. `mise run lint` also needs Node for `npx prettier`,
and the tests of `scripts/action.sh` need `jq`. `mise tasks` lists all tasks.

The pre-commit hook and the `qlty` job of CI also run
[qlty](https://docs.qlty.sh/cli/quickstart), which installs the linters of
`.qlty/qlty.toml` (yamllint, markdownlint, gitleaks, trufflehog, actionlint,
zizmor, shellcheck, shfmt, ruff, bandit) by itself. Install it once, then run
`qlty check --all` and `qlty fmt --all`.

```sh
mise install
uv sync
mise run hooks     # install the git hooks (see below)
mise run lint      # prettier, ruff check, ruff format --check, mypy
mise run format    # ruff fix and format, prettier --write
mise run test      # unit tests
mise run coverage  # unit tests with line and branch coverage, fails below 100%
mise run actions   # actionlint, shellcheck and zizmor
mise run all       # lint, coverage and actions
```

`mise run hooks` links every script in `.githooks/` into the repository's shared
hooks directory, so every worktree uses them. Run `uv sync` first: the hook
needs the `.venv` and does not sync it itself. Never bypass the hooks with
`--no-verify`.

`pre-commit` runs the fast checks of CI: `ruff check`, `ruff format --check`,
`mypy`, `prettier --check`, `shellcheck`, `qlty check --all`, and `actionlint`
and `zizmor --offline` when the commit changes `.github/`, `action.yml` or
`mise.toml`. The tests are not part of the hook; run `mise run all` before you
push.

## Tests

The tests never reach GitHub: `tests/unit/test_action.py` puts a fake `gh` on
the `PATH`, which answers from a state file and records its calls. Coverage must
stay at 100% of lines and branches; `mise run coverage` checks it.

## Project rules

- Standard library only. The action runs on the runner's Python with nothing
  installed. Don't add runtime dependencies.
- Python 3.10 is the oldest supported version. Don't use newer syntax or
  modules.
- `mypy --strict` must pass.
- Inputs reach the script as `INPUT_<NAME>` environment variables, set in the
  `env` of the action step. Never put `${{ }}` expressions into `run` scripts.
- Lines that are not entries of the expected form stay byte for byte as they
  are. When in doubt, leave an entry alone.
- Docs describe the problem and the action in general terms, without references
  to specific projects.

## Commits

Commit messages and pull request titles follow
[Conventional Commits](https://www.conventionalcommits.org/):

- `feat:` for new behavior of the action.
- `fix:` for bugs in the action.
- `chore:` for tooling, CI and dev dependencies.
- `docs:` for documentation.

Pull requests are merged by squash, with the pull request title as the commit
message, so the title must be a conventional commit.
`.github/workflows/pr-conventional-title.yml` checks the title. release-please
creates the releases, and the publish workflow moves the major version tag
(`v1`) to each release.
