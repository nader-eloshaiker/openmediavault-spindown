# Contributing

Thanks for helping. Issues and pull requests are welcome, especially
reports from disks that still do not sleep with the plugin installed.

## Before you start

- Read [AGENTS.md](AGENTS.md) for the rules that always apply (they are
  for people too).
- For anything larger than a fix, open an issue first so we can agree on
  the approach.

## Making a change

```sh
make test         # unit tests, no hardware needed
make docker-deb   # build the .deb in Docker (any OS)
```

- CI runs the tests, PHP/JSON/YAML/shell syntax checks, the package
  build and lintian on every pull request. Workflows from first-time
  contributors start once the maintainer approves them.
- Nothing may wake a sleeping disk: activity comes only from
  `/sys/block/*/stat`, and disk commands only with `smartctl -n standby`.
- The spindown time per disk is OMV's own (Storage › Disks); the plugin
  has no settings object of its own.
- New config fields need a confdb migration, named after the next
  version; release-please makes the version bump. Versions are PEP 440: `8.0.N`.
- Title the pull request as a [conventional commit](https://www.conventionalcommits.org)
  (`feat: ...`, `fix: ...`, `docs: ...`, `chore: ...`, with an optional
  scope). It is squash-merged under that title, and release-please makes
  the version and the release notes from it, so write `feat` and `fix`
  titles for the NAS owner. CI checks the title.
- Commit messages: an imperative subject, and a body explaining why.
- `main` is protected: every change reaches it through a pull request
  from a branch, including the maintainer's, and CI must pass first.
  Rebase on `main` rather than merging it in; pull requests are squashed
  or rebased, never merged with a merge commit.
- Don't include host names, IP addresses or serial numbers in code, docs,
  logs or screenshots.

Changes to the daemon are tested on a real NAS before release. If you
tested on your own hardware, say which disks and what you checked in the
pull request.

## Releases

release-please keeps a release pull request on `main`; merging it tags
`v<version>`, and CI builds the package and publishes the GitHub release. How releases
reach the omv-extras fork is in [MAINTAINING.md](MAINTAINING.md).

## Code of conduct

Everyone taking part is expected to follow the
[code of conduct](CODE_OF_CONDUCT.md).
