## What and why

<!-- What does this change, and what problem does it solve? -->

## Tested on

<!-- "Unit tests only", or the disk models, OMV version and what you
checked (the disk went to sleep, stayed asleep, the Spin down page...).
Leave out host names, IP addresses and serial numbers. -->

## Checklist

- [ ] The title is a conventional commit (`feat:`, `fix:`, `docs:`, ...);
      `feat` and `fix` titles are the release notes
- [ ] `make test` passes
- [ ] Nothing wakes a sleeping disk (activity only from `/sys/block/*/stat`,
      disk commands only with `smartctl -n standby`)
- [ ] New config fields: a confdb migration named after the next version
- [ ] Settings in the UI are clicks in plain words, not free-text paths
- [ ] README and the website (`docs/index.md`) updated if
      behaviour changed
