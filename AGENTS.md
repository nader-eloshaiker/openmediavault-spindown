# AGENTS.md

openmediavault-spindown: an OpenMediaVault 8 plugin that spins down idle
hard disks which ignore the standby timer OMV gives them. A small Python
daemon (`usr/sbin/spindownd`) watches `/sys/block/*/stat` and sends
`smartctl -n standby -s standby,now`; OMV (PHP RPC, salt, YAML workbench)
configures it. The spindown time per disk is OMV's own
(`conf.system.hdparm`, Storage › Disks); the plugin's page edits it through
`DiskMgmt.setHdParm`. There is no settings object of its own: the daemon
runs while any disk has a spindown time.

## Rules that always apply

1. **AI attribution is welcome** (owner, 2026-12-17), in the form upstream
   openmediavault's AI policy asks for: an `Assisted-by: Claude Code (<model id>)`
   trailer before any `Signed-off-by:` in each commit Claude helped with, and the
   AI box ticked in pull request templates that have one. No session links or
   "Generated with" lines.
2. **No personal data in the repo**: no IP addresses, host names or serial
   numbers. Use `NAS_HOST`.
3. **Never wake a sleeping disk**: activity only from kernel counters
   (`/sys/block/*/stat`, an array's md/dm device, a ZFS pool's kstats);
   disk commands only with `smartctl -n standby`. Never poll a disk's
   state just to display it. The one exception, agreed by the owner: when
   an array (md RAID, ZFS pool) is already in use, its other sleeping
   disks are woken at once, so they spin up together (8.0.8).
4. **Versions are PEP 440** (`8.0.N`; major = OMV major; no `~`). New
   config fields need a confdb migration named after the next version
   (the version in `.release-please-manifest.json` plus one in the last
   place); release-please makes the version bump. Defaults live only in
   the datamodel.
5. **No Linux knowledge needed in the UI**: settings are clicks (selects,
   checkboxes), in plain words; never free-text device paths or values.
6. Spinning disks down and up is a hardware action: tests on a real NAS
   need the owner's consent. Agents never type passwords.
7. Run `make test` before every build.
8. **Development happens in `nader-eloshaiker/openmediavault-spindown`.**
   Work on a branch there, open a pull request and let CI pass; never
   push to its `main`. The omv-extras fork gets one pull request per
   release, and only with the owner's OK. The process is in
   [MAINTAINING.md](https://github.com/nader-eloshaiker/openmediavault-spindown/blob/main/MAINTAINING.md).
9. **Releases come from release-please**
   ([MAINTAINING.md](MAINTAINING.md)). Title every pull request as a
   conventional commit (`feat:`, `fix(scope):`, `docs:`, `test:`, `ci:`,
   `chore:` ...): it is squash-merged under that title, and the CI job
   `pr-title` refuses any other. Only `feat:` and `fix:` (and `perf:`,
   `revert:`) make a release, and their titles become the release notes,
   so write them for the NAS owner; give a change that leaves the
   installed package as it was another type. Never bump the version,
   write `CHANGELOG.md` or a `debian/changelog` entry, edit
   `.release-please-manifest.json` or `version.txt`, or push a tag by
   hand: release-please's pull request `chore: release <version>`
   carries all of them, and merging it releases, with the owner's OK. CI
   releases only a tag on a commit of `main`. After the release, the
   omv-extras fork gets its pull request from `tools/upstream-release.sh
   v<version>`, also only with the owner's OK.

## Layout

| Path | What |
|-|-|
| `usr/sbin/spindownd` | the daemon (`run`, `status`) |
| `tests/test_spindownd.py` | unit tests with a fake clock and fake disks |
| `srv/salt/omv/deploy/spindown/` | writes `/etc/spindownd/spindownd.json`, starts/stops the service |
| `usr/share/openmediavault/` | RPC (`Spindown`), engine module, workbench pages (Storage › Spin down list + edit form) |
| `debian/` | packaging; the unit is `openmediavault-spindown.spindownd.service` |
| `docs/` | the website (GitHub Pages, https://nader-eloshaiker.github.io/openmediavault-spindown/); never sent to the fork |

## Commands

```sh
make test                      # unit tests, no hardware needed
make docker-deb                # build the .deb in Docker (any OS)
make deploy NAS=root@NAS_HOST  # install on a test NAS over SSH
```
