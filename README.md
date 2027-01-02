# openmediavault-spindown: make idle hard disks sleep in OpenMediaVault

**[🌐 Project website](https://nader-eloshaiker.github.io/openmediavault-spindown/)** ·
[⬇️ Download](https://github.com/nader-eloshaiker/openmediavault-spindown/releases/latest) ·
[🐞 Report a problem](https://github.com/nader-eloshaiker/openmediavault-spindown/issues) ·
[📝 The story on Medium](https://medium.com/@nader.eloshaiker/your-nas-disks-never-spin-down-a-free-fix-for-openmediavault-and-wd-red-drives-986f95cf27f3)

**Your disks are set to spin down in OpenMediaVault, but they never do?
This free plugin puts them to sleep.**

[OpenMediaVault](https://www.openmediavault.org/) (OMV) lets you set a
*Spindown time* for each disk in **Storage › Disks**. It hands that time
to the disk, and the disk is meant to go to sleep by itself once it has
been idle that long. Some disks, notably **WD Red** drives, stop doing
that: they stay spinning day and night, even though nothing is using
them. Yet they still go to sleep straight away when told to.
([OMV issue #1892](https://github.com/openmediavault/openmediavault/issues/1892)
has many reports.)

This plugin does the waiting for them:

- ✅ **Point and click**: pick a disk, click **Edit**, choose how long it may
  sit idle. No commands, no settings files. A Spindown time you already
  set in Storage › Disks is picked up as it is.
- ✅ **Never wakes a sleeping disk.** It watches the kernel's activity
  counters, which does not touch the disk, and the sleep command does
  nothing to a disk that is already asleep.
- ✅ **Puts it back to sleep after every wake-up**, whether a file was
  read or written.
- ✅ **Shows what is going on**: for each disk, whether it is asleep or
  in use, how soon it will sleep, and when it last went to sleep.

![Storage › Spin down lists each hard disk, how long it may sit idle and whether it is asleep](images/spin-down-disks.png)

![Editing a disk: choose Put to sleep after from a list](images/spin-down-edit.png)

Disks that do sleep by themselves are not affected: they are already
asleep when the plugin checks, so it does nothing.

## Install

The plugin is in [omv-extras](https://wiki.omv-extras.org/).

1. If omv-extras isn't installed yet, install it first, as its wiki
   describes.
2. In the OMV web interface, open **System › Plugins**, search for
   *spindown*, select **openmediavault-spindown** and click **Install**.
3. Reload the OMV web interface in your browser, then open
   **Storage › Spin down**. It lists your hard disks.
4. Select a disk, click **Edit**, choose **Put to sleep after** (for
   example *10 minutes*) and click **Save**. Do the same for each disk.
5. Click **Apply** in the yellow bar at the top.

The **Status** column then counts down to sleep and shows *Asleep* once
the disk is sleeping. Choose *Never* for a disk that should stay awake.

Updates come through **System › Update Management** like any other
package. Without omv-extras, you can install the `.deb` from the
[latest release](https://github.com/nader-eloshaiker/openmediavault-spindown/releases/latest)
instead: download it to the NAS and, as root, run
`apt install ./openmediavault-spindown_<version>_all.deb`.

## Still awake?

The plugin only helps when nothing is using the disk. If the Spin down
page shows a disk that never stays idle for its spindown time, something is
reading or writing it: Docker containers or apps with data on that disk,
media servers scanning libraries, clients browsing shares, or ZFS with
`atime=on`. Move busy app data to an SSD, and keep the hard disks for
bulk storage.

Clicking **Apply** in OMV, or installing a plugin, wakes every hard disk
for a moment: OMV's configuration tool (Salt) scans the disks for LVM
volumes each time it runs. The disks go back to sleep after their time.

If a disk spins up every half hour but its activity light stays off,
check **Storage › S.M.A.R.T. › Settings**. With **Power mode** set to
*Never* or *Sleep*, the health check (smartd) wakes sleeping disks each
time it runs, every 30 minutes by default. Set it to **Standby** and it
skips disks that are asleep.

If the disks go to sleep and then wake up as soon as you open the
Dashboard, it's the **Disk Temperatures** and **S.M.A.R.T. Status**
widgets: they read every disk once a minute while the page is open.
openmediavault 8.9.4 fixes this: the widgets leave sleeping disks
alone and show them as in standby. On older versions, remove those two
widgets in the Dashboard's settings. The Dashboard
layout is saved per user and per browser, so do it in each browser you
use. Opening **Storage › S.M.A.R.T. › Devices** or a disk's details still
wakes the disks, as it reads them on purpose.

If you use Btrfs with shared folder snapshots, the snapshot cleanup
can wake the disks. On openmediavault 8.8.1 to 8.9.5 it reads the
disks to list the snapshots each time it runs; 8.9.6 fixes most of
this. Deleting a snapshot that has expired still wakes the disks, as
it writes to them. The snapshot schedule and the retention settings
of the shared folder decide when that happens: fewer snapshots mean
fewer deletions, and fewer wake-ups.

## How it works

The time you choose is stored as the disk's *Spindown time*, the same
setting as in Storage › Disks, so both pages always agree. Every 30
seconds `spindownd` reads `/sys/block/<disk>/stat`, the
kernel's count of completed reads and writes. When a disk's count has
not changed for its spindown time, it runs
`smartctl -n standby -s standby,now` on it once. `-n standby` means
smartctl checks the power state first and stops if the disk is asleep,
so a sleeping disk is never woken. Health checks (smartd, temperature
monitors) do not change the counters, so they neither count as use nor
stop the disk from sleeping here.

If a disk is still idle after another spindown time, the plugin asks
again, in case something like a S.M.A.R.T. check woke it without any
reads or writes.

Disks that form one array, such as a RAID 5 or a ZFS pool, sleep and
wake together. They go to sleep together once none of them has been
used for the longest spindown time among them. When something reads
from the array while it sleeps, the plugin wakes all its disks at once,
so you wait for one spin-up instead of one per disk. That is the one
case where the plugin wakes a disk: only because its array is already in
use. The Status column shows which disks belong together.

## Build from source

The code, tests and build tools are in the
[development repository](https://github.com/nader-eloshaiker/openmediavault-spindown).
From a clone of it:

```sh
make test          # unit tests
make docker-deb    # build the .deb in Docker (any OS); lands in dist/
make deploy NAS=root@NAS_HOST
```

## Contributing

See [CONTRIBUTING.md](https://github.com/nader-eloshaiker/openmediavault-spindown/blob/main/CONTRIBUTING.md) and the
[code of conduct](https://github.com/nader-eloshaiker/openmediavault-spindown/blob/main/CODE_OF_CONDUCT.md). Report security problems
privately: see [SECURITY.md](https://github.com/nader-eloshaiker/openmediavault-spindown/blob/main/SECURITY.md).

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
