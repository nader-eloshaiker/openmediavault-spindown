#!/bin/sh
#
# This file is part of openmediavault-spindown.
#
# openmediavault-spindown is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# any later version.
#
# upstream-release.sh <tag>: run on the development machine. Builds a local
# branch omv-extras/<tag> for the release pull request to the omv-extras
# fork (remote "upstream"): the fork's main, with the paths in TO_FORK
# changed to match <tag>. Nothing else from this repository goes to the
# fork. Never pushes. The process is in MAINTAINING.md.
set -eu

# What the fork receives: the package and its README. Everything else
# (website, tests, tools, agent docs, CI, this script) stays here. A new
# top-level file or folder stays here too until it is added to this list.
TO_FORK='
debian
srv
usr
images
README.md
LICENSE
.gitignore
.gitattributes
'
FORK_REPO=OpenMediaVault-Plugin-Developers/openmediavault-spindown
OWN_REPO=nader-eloshaiker/openmediavault-spindown
# Commits by these authors are ours: our release commits on the fork, and
# the commits that once sent it the whole repository.
OUR_EMAILS="1904325+nader-eloshaiker@users.noreply.github.com"

TAB=$(printf '\t')

die() { echo "upstream-release: $*" >&2; exit 1; }

# listed <path>: true if the path is in TO_FORK or inside a listed folder.
listed() {
    for p in $TO_FORK; do
        case $1 in "$p" | "$p"/*) return 0 ;; esac
    done
    return 1
}

# ours <email>: true if the email is one of OUR_EMAILS.
ours() {
    for e in $OUR_EMAILS; do
        [ "$1" = "$e" ] && return 0
    done
    return 1
}

# Everything runs inside main(), so the shell has read the whole script
# before the branch switch removes this file from the working tree.
main() {
    tag=${1:?usage: tools/upstream-release.sh v8.0.N}
    version=${tag#v}
    branch="omv-extras/$tag"
    OUR_EMAILS="$OUR_EMAILS $(git config user.email)"

    [ -z "$(git status --porcelain --untracked-files=no)" ] ||
        die "commit or stash your changes first"
    git remote get-url upstream >/dev/null 2>&1 ||
        die "no remote 'upstream'; add it: git remote add upstream https://github.com/$FORK_REPO.git"
    git fetch -q upstream
    git fetch -q --tags origin
    git rev-parse -q --verify "refs/tags/$tag" >/dev/null || die "no tag $tag"
    ! git rev-parse -q --verify "refs/heads/$branch" >/dev/null ||
        die "branch $branch already exists"
    # A listed path missing from the tag is a typo or a forgotten list
    # entry; stop rather than delete it from the fork.
    for p in $TO_FORK; do
        git cat-file -e "$tag:$p" 2>/dev/null ||
            die "$tag has no $p; fix TO_FORK in this script"
    done

    # Commits made on the fork that this repository does not have yet.
    # Release commits from this script are ours and are skipped.
    missing=$(git cherry "$tag" upstream/main | sed -n 's/^+ //p' |
        while read -r c; do
            ours "$(git log -1 --format=%ae "$c")" || echo "$c"
        done)
    if [ -n "$missing" ]; then
        echo "The fork has commits this repository does not have yet:" >&2
        for c in $missing; do git log -1 --format='  %h %an: %s' "$c" >&2; done
        die "bring them in first (MAINTAINING.md, 'Changes made on the fork'), then tag again"
    fi

    start=$(git rev-parse --abbrev-ref HEAD)
    # If anything below fails, drop the half-built branch and go back.
    trap 'git reset -q --hard; git switch -q "$start"; git branch -q -D "$branch";
          echo "upstream-release: failed; nothing was kept" >&2' EXIT
    git switch -q -c "$branch" upstream/main
    # Each listed path matches the tag exactly, deletions included.
    for p in $TO_FORK; do
        git rm -rqf --ignore-unmatch -- "$p"
        git checkout "$tag" -- "$p"
    done
    # Any other file our own commits put on the fork comes off it (the
    # first releases sent the whole repository). Files the fork's
    # maintainer added stay.
    files=$(git ls-files)
    printf '%s\n' "$files" | while IFS= read -r f; do
        listed "$f" && continue
        added_by=$(git log -1 --diff-filter=A --format=%ae upstream/main -- "$f")
        if ours "$added_by"; then
            git rm -qf -- "$f"
        fi
    done
    # Check the result: the only changes outside the list are removals.
    stray=$(git diff --cached --name-status --no-renames upstream/main |
        while IFS="$TAB" read -r status f; do
            listed "$f" || [ "$status" = D ] || echo "$f"
        done)
    [ -z "$stray" ] || die "would send files that are not in TO_FORK: $stray"

    if git diff --cached --quiet; then
        trap - EXIT
        git switch -q "$start"
        git branch -q -D "$branch"
        echo "Nothing to send: the fork already matches $tag."
        exit 0
    fi

    # The commit message is the newest debian/changelog entry, as in CI.
    notes=$(awk 'NR > 2 && /^ -- / { exit } NR > 2 { sub(/^  /, ""); print }' debian/changelog)
    git commit -q -m "openmediavault-spindown $version" -m "$notes" \
        -m "From $OWN_REPO $tag."
    trap - EXIT
    git switch -q "$start"

    echo "Built $branch: the fork's main plus $tag."
    git diff --stat "upstream/main" "$branch"
    cat <<EOF

Review what the fork will receive:
  git diff upstream/main $branch
Then, with the owner's OK:
  git push -u origin $branch
  gh pr create --repo $FORK_REPO --base main --head nader-eloshaiker:$branch \\
    --title "openmediavault-spindown $version"
EOF
}

main "$@"
