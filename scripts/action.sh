#!/usr/bin/env bash
# The action: merges the changelog entries of a release-please release that update the same
# dependency, in the changelog of the open release pull requests or in the notes of a release.
# Inputs come as INPUT_* variables, see action.yml. Needs gh, jq and base64.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
repo="${INPUT_REPOSITORY:-${GITHUB_REPOSITORY:-}}"

# Not ${VAR:?…}: bash 3.2 on macOS prints the error in an assignment but goes on
require() {
	if [[ -z "${!1:-}" ]]; then
		echo "::error::$2" >&2
		exit 1
	fi
}

require INPUT_TOKEN 'the input token is required'
export GH_TOKEN="$INPUT_TOKEN"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

changed=false

# Writes the output for the step, or to stdout outside of Actions
output() {
	echo "changed=$changed" >>"${GITHUB_OUTPUT:-/dev/stdout}"
}

# Percent-encodes a value for a URL; slashes stay with --path
uri() {
	if [[ "${2:-}" == --path ]]; then
		jq -rn --arg value "$1" '$value | split("/") | map(@uri) | join("/")'
	else
		jq -rn --arg value "$1" '$value | @uri'
	fi
}

# Merges the changelog of the release pull request with the given branch
changelog() {
	local branch="$1" path sha
	path="$(uri "$INPUT_CHANGELOG_PATH" --path)"

	# The content comes from the blob of this sha, and the commit names it: if the branch changed
	# in between, GitHub refuses the commit instead of replacing the changes.
	if ! sha="$(gh api "repos/$repo/contents/$path?ref=$(uri "$branch")" --jq .sha 2>"$work/error")"; then
		if grep -q 'HTTP 404' "$work/error"; then
			echo "$branch has no $INPUT_CHANGELOG_PATH"
			return 0
		fi
		cat "$work/error" >&2
		return 1
	fi
	gh api -H 'Accept: application/vnd.github.raw+json' "repos/$repo/git/blobs/$sha" >"$work/old"

	"$root/run.sh" changelog <"$work/old" >"$work/new"
	if cmp -s "$work/old" "$work/new"; then
		echo "$INPUT_CHANGELOG_PATH on $branch has no entries to merge"
		return 0
	fi

	# The content goes through a file: a large changelog doesn't fit on the command line
	base64 <"$work/new" | tr -d '\n' >"$work/content"
	jq -n \
		--arg message "$INPUT_COMMIT_MESSAGE" \
		--arg branch "$branch" \
		--arg sha "$sha" \
		--rawfile content "$work/content" \
		'{message: $message, branch: $branch, sha: $sha, content: $content}' >"$work/request"
	gh api -X PUT "repos/$repo/contents/$path" --input "$work/request" --jq '.commit.html_url'
	echo "Merged the entries in $INPUT_CHANGELOG_PATH on $branch"
	changed=true
}

case "${INPUT_MODE:-}" in
changelog)
	branches="$(gh pr list --repo "$repo" --state open --label "$INPUT_LABEL" --json headRefName --jq '.[].headRefName')"
	if [[ -z "$branches" ]]; then
		echo "No open pull request with the label $INPUT_LABEL"
	fi
	# Not `[[ … ]] && changelog`: set -e doesn't stop at errors in a function called in a list
	while IFS= read -r branch; do
		if [[ -z "$branch" ]]; then
			continue
		fi
		changelog "$branch"
	done <<<"$branches"
	;;
release)
	require INPUT_TAG 'the input tag is required in release mode'
	tag="$INPUT_TAG"
	# The template prints the body as it is, without a newline at the end
	gh release view "$tag" --repo "$repo" --json body --template '{{.body}}' >"$work/old"
	"$root/run.sh" notes <"$work/old" >"$work/new"
	if cmp -s "$work/old" "$work/new"; then
		echo "The notes of $tag have no entries to merge"
	else
		gh release edit "$tag" --repo "$repo" --notes-file "$work/new" >/dev/null
		echo "Merged the entries in the notes of $tag"
		changed=true
	fi
	;;
*)
	echo "::error::The input mode must be changelog or release, not '${INPUT_MODE:-}'" >&2
	exit 1
	;;
esac

output
