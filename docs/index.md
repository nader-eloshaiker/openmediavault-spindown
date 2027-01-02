---
title: Make idle hard disks sleep in OpenMediaVault
description: >-
  Disks set to spin down in OpenMediaVault but never sleep, such as WD Red
  drives? This free OMV plugin puts them to sleep after their spindown
  time, without ever waking a sleeping disk.
image: /images/banner.png
---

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
package.

## Still awake?

The plugin only helps when nothing is using the disk. If the Spin down
page shows a disk that never stays idle for its spindown time, something is
reading or writing it: Docker containers or apps with data on that disk,
a download folder that torrent or Usenet apps write to, media servers
scanning libraries, clients browsing shares, or ZFS with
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

## Common questions

### Why won't my hard disks spin down in OpenMediaVault?

OMV gives each disk its Spindown time, and from then on it is up to the
disk to go to sleep. Many disks, WD Red drives in particular, ignore that
timer and keep spinning. Others never get the chance because something
keeps reading or writing them. The **Status** column on the Spin down
page tells the two apart: a disk that counts down and falls asleep was
ignoring its timer; a disk that keeps showing *In use* is being used.

### Why do WD Red drives never go to sleep?

Their firmware often ignores the standby timer the system gives them,
yet they go to sleep straight away when told to. That is what this
plugin does once the disk has been idle for its spindown time. Many
owners report the same problem in
[OMV issue #1892](https://github.com/openmediavault/openmediavault/issues/1892).

### Will it wake my disks to check on them?

No. It only reads the kernel's activity counters, which never touch the
disk, and its sleep command first checks the power state and does
nothing if the disk is already asleep.

### Does it work with ZFS, RAID or mergerfs?

Yes. It works on each physical disk, whatever is on it. It is used every
day on a ZFS mirror of two WD Red disks. With ZFS, turn `atime` off on
datasets on those disks, or reading a file counts as a write.

### Is it bad for a disk to spin down?

Every start wears the motor a little, and disks are rated for a set
number of start/stop cycles. A disk that sleeps a few times a day is
fine. If a disk keeps waking up every few minutes, choose a longer time
for it, or *Never*.

### I removed a disk. Why does the log still mention it?

OMV keeps the settings of a disk after it is removed, including its
spindown time, so the plugin keeps an eye out for it and logs it once
as *not connected* when it starts. It does no harm. To clean it up,
open **Storage › Spin down**, where the old disk is listed as
*Not connected*, select it and click **Delete**, then apply the change.

### Which versions of OpenMediaVault does it work with?

OpenMediaVault 8. It is installed from omv-extras, like any other
plugin, in **System › Plugins**.

### I run OpenMediaVault on a QNAP. Is there a plugin for its fans and lights?

Yes: [openmediavault-qnap](https://nader-eloshaiker.github.io/openmediavault-qnap/)
adds quiet fan control, working status and disk LEDs, and buttons on
QNAP NAS models. It works alongside this plugin.

### Is there a plugin for an NVIDIA graphics card in OpenMediaVault?

Yes: [openmediavault-nvidiamanagement](https://nader-eloshaiker.github.io/openmediavault-nvidiamanagement/)
shows the card's load, memory and temperature and the programs and
containers using it, warns before a kernel update leaves the card
without a driver, and installs NVIDIA's driver with one click. It works
alongside this plugin.

### Where can I read more?

How the problem was tracked down, and how the plugin came about:
[Your NAS disks never spin down? A free fix for OpenMediaVault and WD Red
drives](https://medium.com/@nader.eloshaiker/your-nas-disks-never-spin-down-a-free-fix-for-openmediavault-and-wd-red-drives-986f95cf27f3) on Medium.

## License

Free and open source, GPL-3.0-or-later.
[Source on GitHub](https://github.com/nader-eloshaiker/openmediavault-spindown).
