"""Unit tests for spindownd, with a fake clock and fake disks.

Run with: python3 -m unittest discover -s tests -v
"""

import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SPINDOWND = os.path.join(HERE, os.pardir, "usr", "sbin", "spindownd")

# Do not drop a __pycache__ into usr/sbin (it would end up in the .deb).
sys.dont_write_bytecode = True
_loader = importlib.machinery.SourceFileLoader("spindownd", SPINDOWND)
_spec = importlib.util.spec_from_loader("spindownd", _loader)
spindownd = importlib.util.module_from_spec(_spec)
_loader.exec_module(spindownd)
spindownd.log = lambda message: None


class FakeDisks:
    """Disks whose counters, presence and sleep state the test controls."""

    def __init__(self, **names):
        # devicefile -> kernel name; kernel name -> counter
        self.names = {"/dev/disk/by-id/" + k: v for k, v in names.items()}
        self.io = {v: 100 for v in names.values()}
        self.asleep = set()
        self.removable = set()
        self.arrays = {}      # kernel name -> set of array keys
        self.inflight = {}    # kernel name -> requests in flight
        self.woken = []
        self.pool = {}        # array key -> (requests, in flight)
        self.sent = []
        self.result = None

    def kernel_name(self, devicefile):
        return self.names.get(devicefile)

    def io_count(self, name):
        return self.io.get(name)

    def disk_model(self, name):
        return "MODEL " + name

    def is_removable(self, name):
        return name in self.removable

    def array_keys(self, name):
        return self.arrays.get(name, set())

    def in_flight(self, name):
        return self.inflight.get(name, 0)

    def array_activity(self, key):
        return self.pool.get(key)

    def wake_disk(self, name):
        self.woken.append(name)
        self.access(name)

    def send_standby(self, devicefile):
        self.sent.append(devicefile)
        if self.result:
            return self.result
        name = self.names[devicefile]
        if name in self.asleep:
            return "asleep"
        self.asleep.add(name)
        return "spun_down"

    def access(self, name):
        self.io[name] += 1
        self.asleep.discard(name)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make(disks, fake, clock):
    return spindownd.Watcher(
        [{"devicefile": "/dev/disk/by-id/" + d, "seconds": s}
         for d, s in disks],
        monotonic=clock, wall=lambda: 1700000000 + clock.t,
        io_count=fake.io_count, disk_model=fake.disk_model,
        kernel_name=fake.kernel_name, send_standby=fake.send_standby,
        is_removable=fake.is_removable, array_keys=fake.array_keys,
        in_flight=fake.in_flight, wake_disk=fake.wake_disk,
        array_activity=fake.array_activity)


def run(watcher, clock, seconds, step=30):
    end = clock.t + seconds
    while clock.t < end:
        clock.t += step
        watcher.poll()


class StandbySeconds(unittest.TestCase):
    def test_encoding(self):
        f = spindownd.standby_seconds
        self.assertEqual(f(60), 300)      # 5 minutes
        self.assertEqual(f(120), 600)     # 10 minutes
        self.assertEqual(f(240), 1200)    # 20 minutes
        self.assertEqual(f(241), 1800)    # 30 minutes
        self.assertEqual(f(244), 7200)    # 120 minutes
        self.assertEqual(f(251), 19800)   # 330 minutes
        self.assertEqual(f(252), 1260)
        self.assertEqual(f(255), 1275)

    def test_off_or_undefined(self):
        f = spindownd.standby_seconds
        for value in (0, 253, 254, 256, -1, None, "x"):
            self.assertIsNone(f(value), value)


class WatchLoop(unittest.TestCase):
    def setUp(self):
        self.fake = FakeDisks(a="sda", b="sdb")
        self.clock = Clock()
        self.w = make([("a", 600), ("b", 1200)], self.fake, self.clock)
        self.w.poll()

    def test_spins_down_after_idle_time(self):
        run(self.w, self.clock, 570)
        self.assertEqual(self.fake.sent, [])
        run(self.w, self.clock, 30)
        self.assertEqual(self.fake.sent, ["/dev/disk/by-id/a"])
        disk = self.w.status()["disks"][0]
        self.assertEqual(disk["state"], "standby")
        self.assertEqual(disk["spindowns"], 1)
        self.assertIsNotNone(disk["last_standby"])

    def test_each_disk_its_own_time(self):
        run(self.w, self.clock, 600)
        self.assertNotIn("/dev/disk/by-id/b", self.fake.sent)
        run(self.w, self.clock, 600)
        self.assertIn("/dev/disk/by-id/b", self.fake.sent)

    def test_io_restarts_the_wait(self):
        run(self.w, self.clock, 300)
        self.fake.access("sda")
        run(self.w, self.clock, 570)
        self.assertEqual(self.fake.sent, [])
        self.assertEqual(self.w.status()["disks"][0]["state"], "active")
        run(self.w, self.clock, 60)
        self.assertEqual(self.fake.sent, ["/dev/disk/by-id/a"])

    def test_read_only_wake_spins_down_again(self):
        # The case Debian's hd-idle 1.21 missed on the reference NAS.
        run(self.w, self.clock, 600)
        self.fake.access("sda")      # a read wakes it
        run(self.w, self.clock, 630)
        self.assertEqual(self.fake.sent.count("/dev/disk/by-id/a"), 2)
        self.assertEqual(self.w.status()["disks"][0]["spindowns"], 2)

    def test_idle_disk_only_asked_once_per_spindown_time(self):
        run(self.w, self.clock, 600)
        run(self.w, self.clock, 570)
        self.assertEqual(self.fake.sent.count("/dev/disk/by-id/a"), 1)
        # Still idle a spindown time later: ask again (a S.M.A.R.T. query
        # may have woken it); already asleep, so nothing changes.
        run(self.w, self.clock, 30)
        self.assertEqual(self.fake.sent.count("/dev/disk/by-id/a"), 2)
        self.assertEqual(self.w.status()["disks"][0]["spindowns"], 1)

    def test_woken_without_io_is_spun_down_again(self):
        run(self.w, self.clock, 600)
        self.fake.asleep.discard("sda")   # woken by a command, no I/O
        run(self.w, self.clock, 600)
        self.assertEqual(self.w.status()["disks"][0]["spindowns"], 2)

    def test_failure_reported(self):
        self.fake.result = "failed"
        run(self.w, self.clock, 600)
        self.assertEqual(self.w.status()["disks"][0]["state"], "failed")

    def test_missing_disk_logged_once(self):
        del self.fake.names["/dev/disk/by-id/a"]
        lines = []
        spindownd.log = lines.append
        try:
            run(self.w, self.clock, 3600)
        finally:
            spindownd.log = lambda message: None
        missing = [line for line in lines if "/dev/disk/by-id/a" in line]
        self.assertEqual(missing, [
            "/dev/disk/by-id/a: not connected, ignored until it is back"])

    def test_missing_disk_then_back(self):
        del self.fake.names["/dev/disk/by-id/a"]
        run(self.w, self.clock, 900)
        disk = self.w.status()["disks"][0]
        self.assertEqual(disk["state"], "missing")
        self.assertIsNone(disk["idle"])
        self.assertNotIn("/dev/disk/by-id/a", self.fake.sent)
        self.fake.names["/dev/disk/by-id/a"] = "sdc"
        self.fake.io["sdc"] = 5
        run(self.w, self.clock, 30)
        disk = self.w.status()["disks"][0]
        self.assertEqual((disk["device"], disk["state"]), ("sdc", "unknown"))
        run(self.w, self.clock, 600)
        self.assertIn("/dev/disk/by-id/a", self.fake.sent)

    def test_removable_device_left_alone(self):
        # A USB stick reports itself as rotational; it must never get standby.
        fake = FakeDisks(a="sda", stick="sdi")
        fake.removable.add("sdi")
        clock = Clock()
        w = make([("a", 600), ("stick", 600)], fake, clock)
        run(w, clock, 3600)
        self.assertNotIn("/dev/disk/by-id/stick", fake.sent)
        self.assertIn("/dev/disk/by-id/a", fake.sent)
        states = {d["devicefile"]: d["state"] for d in w.status()["disks"]}
        self.assertEqual(states["/dev/disk/by-id/stick"], "removable")
        # The by-id link now names a real disk: watched again.
        fake.names["/dev/disk/by-id/stick"] = "sdj"
        fake.io["sdj"] = 7
        run(w, clock, 630)
        self.assertIn("/dev/disk/by-id/stick", fake.sent)

    def test_status_fields(self):
        run(self.w, self.clock, 120)
        disk = self.w.status()["disks"][0]
        self.assertEqual(disk["device"], "sda")
        self.assertEqual(disk["model"], "MODEL sda")
        self.assertEqual(disk["timeout"], 600)
        self.assertEqual(disk["idle"], 120)
        self.assertEqual(disk["state"], "unknown")


class Arrays(unittest.TestCase):
    """Disks of one array sleep and wake together."""

    def setUp(self):
        self.fake = FakeDisks(a="sda", b="sdb", c="sdc", lone="sdd")
        for name in ("sda", "sdb", "sdc"):
            self.fake.arrays[name] = {("zfs_member", "123")}
        self.fake.arrays["sdd"] = {("holder", "dm-0")}
        self.clock = Clock()
        self.w = make([("a", 600), ("b", 1200), ("c", 600), ("lone", 600)],
                      self.fake, self.clock)
        self.w.poll()

    def sent(self):
        # The lone disk is asked again every spindown time; count each once.
        return sorted({d.rsplit("/", 1)[1] for d in self.fake.sent})

    def test_sleep_together_after_the_longest_time(self):
        run(self.w, self.clock, 600)
        self.assertEqual(self.sent(), ["lone"])
        run(self.w, self.clock, 600)
        self.assertEqual(self.sent(), ["a", "b", "c", "lone"])

    def test_one_disk_in_use_keeps_the_array_awake(self):
        run(self.w, self.clock, 900)
        self.fake.access("sdc")
        run(self.w, self.clock, 900)
        self.assertEqual(self.sent(), ["lone"])
        # The use is seen at the next poll, 30 s later.
        run(self.w, self.clock, 330)
        self.assertEqual(self.sent(), ["a", "b", "c", "lone"])

    def test_wake_together(self):
        run(self.w, self.clock, 1200)
        self.fake.access("sdb")
        self.clock.t += 1
        self.assertTrue(self.w.wake_check())
        self.assertEqual(sorted(self.fake.woken), ["sda", "sdc"])
        states = {d["device"]: d["state"] for d in self.w.status()["disks"]}
        self.assertEqual(states, {"sda": "active", "sdb": "active",
                                  "sdc": "active", "sdd": "standby"})
        # Only once: nothing more to wake.
        self.assertFalse(self.w.wake_check())
        self.assertEqual(len(self.fake.woken), 2)

    def test_wake_on_a_request_still_waiting_for_spin_up(self):
        run(self.w, self.clock, 1200)
        self.fake.inflight["sda"] = 1
        self.assertTrue(self.w.wake_check())
        self.assertEqual(sorted(self.fake.woken), ["sdb", "sdc"])

    def test_wake_on_pool_activity_before_any_disk_answers(self):
        # ZFS counts the read when it sends it; no disk has answered yet.
        self.fake.arrays["sda"].add(("zfs_pool", "tank"))
        self.fake.pool[("zfs_pool", "tank")] = (10, 0)
        run(self.w, self.clock, 1200)
        self.assertFalse(self.w.wake_check())
        self.fake.pool[("zfs_pool", "tank")] = (11, 0)
        self.assertTrue(self.w.wake_check())
        self.assertEqual(sorted(self.fake.woken), ["sda", "sdb", "sdc"])

    def test_pool_activity_while_awake_does_not_wake_later(self):
        self.fake.arrays["sda"].add(("zfs_pool", "tank"))
        self.fake.pool[("zfs_pool", "tank")] = (10, 0)
        run(self.w, self.clock, 600)
        self.fake.pool[("zfs_pool", "tank")] = (50, 0)   # used while awake
        run(self.w, self.clock, 600)                     # then asleep
        self.assertFalse(self.w.wake_check())
        self.assertEqual(self.fake.woken, [])

    def test_wake_on_md_request_in_flight(self):
        for name in ("sda", "sdb", "sdc"):
            self.fake.arrays[name].add(("holder", "md0"))
        self.fake.pool[("holder", "md0")] = (7, 0)
        run(self.w, self.clock, 1200)
        self.fake.pool[("holder", "md0")] = (7, 1)
        self.assertTrue(self.w.wake_check())
        self.assertEqual(sorted(self.fake.woken), ["sda", "sdb", "sdc"])

    def test_lone_disk_never_woken(self):
        run(self.w, self.clock, 1200)
        self.fake.access("sdd")
        self.assertFalse(self.w.wake_check())
        self.assertEqual(self.fake.woken, [])

    def test_awake_array_not_touched(self):
        run(self.w, self.clock, 300)
        self.fake.access("sda")
        self.assertFalse(self.w.wake_check())
        self.assertEqual(self.fake.woken, [])

    def test_sleeps_again_after_waking(self):
        run(self.w, self.clock, 1200)
        self.fake.access("sdb")
        self.w.wake_check()
        run(self.w, self.clock, 1230)
        disks = {d["device"]: d for d in self.w.status()["disks"]}
        for name in ("sda", "sdb", "sdc"):
            self.assertEqual(disks[name]["spindowns"], 2, name)

    def test_status_shows_the_array(self):
        run(self.w, self.clock, 300)
        disks = {d["device"]: d for d in self.w.status()["disks"]}
        self.assertEqual(disks["sda"]["array"], ["sdb", "sdc"])
        self.assertEqual(disks["sda"]["timeout"], 1200)
        self.assertEqual(disks["sda"]["idle"], 300)
        self.assertEqual(disks["sdd"]["array"], [])
        self.assertEqual(disks["sdd"]["timeout"], 600)

    def test_missing_member_leaves_the_array(self):
        del self.fake.names["/dev/disk/by-id/c"]
        run(self.w, self.clock, 1200)
        self.assertEqual(self.sent(), ["a", "b", "lone"])
        disks = {d["devicefile"]: d for d in self.w.status()["disks"]}
        self.assertEqual(disks["/dev/disk/by-id/a"]["array"], ["sdb"])

    def test_array_through_a_shared_device(self):
        # md RAID on partitions: the members share their holder, md0.
        fake = FakeDisks(a="sda", b="sdb")
        fake.arrays = {"sda": {("holder", "md0")},
                       "sdb": {("holder", "md0")}}
        clock = Clock()
        w = make([("a", 600), ("b", 600)], fake, clock)
        w.poll()
        run(w, clock, 600)
        fake.access("sda")
        self.assertTrue(w.wake_check())
        self.assertEqual(fake.woken, ["sdb"])


class ArrayKeys(unittest.TestCase):
    """Reading arrays from a fake sysfs and udev database."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sys = os.path.join(self.tmp.name, "sys")
        self.udev = os.path.join(self.tmp.name, "udev")
        os.makedirs(self.udev)

    def tearDown(self):
        self.tmp.cleanup()

    def device(self, path, majmin, props=None, holders=(), partition=False):
        full = os.path.join(self.sys, path)
        os.makedirs(os.path.join(full, "holders"), exist_ok=True)
        with open(os.path.join(full, "dev"), "w") as f:
            f.write(majmin + "\n")
        if partition:
            open(os.path.join(full, "partition"), "w").close()
        for holder in holders:
            os.makedirs(os.path.join(full, "holders", holder), exist_ok=True)
        if props:
            with open(os.path.join(self.udev, "b" + majmin), "w") as f:
                f.write("S:disk/by-id/x\n")
                for k, v in props.items():
                    f.write("E:%s=%s\n" % (k, v))

    def keys(self, name):
        return spindownd.array_keys(name, self.sys, self.udev)

    def test_zfs_pool_member(self):
        self.device("sda", "8:0")
        self.device("sda/sda1", "8:1", {"ID_FS_TYPE": "zfs_member",
                                        "ID_FS_UUID": "1234",
                                        "ID_FS_LABEL": "tank"},
                    partition=True)
        self.device("sda/sda9", "8:9", partition=True)
        self.assertEqual(self.keys("sda"), {("zfs_member", "1234"),
                                            ("zfs_pool", "tank")})

    def test_md_member_followed_upwards(self):
        self.device("sdb", "8:16")
        self.device("sdb/sdb1", "8:17", {"ID_FS_TYPE": "linux_raid_member",
                                         "ID_FS_UUID": "aa:bb"},
                    holders=["md0"], partition=True)
        self.device("md0", "9:0", {"ID_FS_TYPE": "ext4", "ID_FS_UUID": "x"},
                    holders=["dm-1"])
        self.device("dm-1", "253:1")
        self.assertEqual(self.keys("sdb"), {
            ("linux_raid_member", "aa:bb"), ("holder", "md0"),
            ("holder", "dm-1")})

    def test_plain_disk(self):
        self.device("sdc", "8:32", {"ID_FS_TYPE": "ext4", "ID_FS_UUID": "y"})
        self.assertEqual(self.keys("sdc"), set())
        self.assertEqual(self.keys("sdz"), set())

    def test_zfs_pool_activity(self):
        kstat = os.path.join(self.tmp.name, "zfs")
        os.makedirs(os.path.join(kstat, "tank"))
        with open(os.path.join(kstat, "tank", "iostats"), "w") as f:
            f.write("169 1 0x01 26 7072 1 2\nname type data\n"
                    "trim_bytes_written 4 99\narc_read_count 4 13876\n"
                    "arc_read_bytes 4 659950080\narc_write_count 4 271\n"
                    "direct_read_count 4 1\ndirect_write_count 4 2\n")
        self.assertEqual(spindownd.array_activity(
            ("zfs_pool", "tank"), self.sys, kstat), (14150, 0))
        self.assertIsNone(spindownd.array_activity(
            ("zfs_pool", "none"), self.sys, kstat))
        self.assertIsNone(spindownd.array_activity(
            ("zfs_member", "1234"), self.sys, kstat))

    def test_holder_activity(self):
        os.makedirs(os.path.join(self.sys, "md0"))
        with open(os.path.join(self.sys, "md0", "stat"), "w") as f:
            f.write("4 0 0 0 5 0 0 0 2 0 0\n")
        self.assertEqual(spindownd.array_activity(
            ("holder", "md0"), self.sys), (9, 2))

    def test_in_flight(self):
        os.makedirs(os.path.join(self.sys, "sda"), exist_ok=True)
        with open(os.path.join(self.sys, "sda", "stat"), "w") as f:
            f.write("1 0 0 0 2 0 0 0 3 0 0\n")
        self.assertEqual(spindownd.in_flight("sda", self.sys), 3)
        self.assertEqual(spindownd.in_flight("sdz", self.sys), 0)


class Config(unittest.TestCase):
    def test_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "spindownd.json")
            with open(path, "w") as f:
                json.dump({"enable": True, "disks": [
                    {"devicefile": "/dev/disk/by-id/a", "spindowntime": 120},
                    {"devicefile": "/dev/disk/by-id/a", "spindowntime": 240},
                    {"devicefile": "/dev/disk/by-id/b", "spindowntime": 0},
                    {"devicefile": "", "spindowntime": 120},
                    {"devicefile": "/dev/disk/by-id/c", "spindowntime": 241},
                ]}, f)
            config, disks = spindownd.load_config(path)
        self.assertTrue(config["enable"])
        self.assertEqual(disks, [
            {"devicefile": "/dev/disk/by-id/a", "seconds": 600},
            {"devicefile": "/dev/disk/by-id/c", "seconds": 1800}])


class SysfsCounters(unittest.TestCase):
    def test_io_count_sums_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "sda"))
            fields = ["0"] * 17
            fields[0], fields[4], fields[11], fields[15] = "10", "20", "3", "4"
            fields[2] = "999"   # sectors read: not a request count
            with open(os.path.join(tmp, "sda", "stat"), "w") as f:
                f.write("  ".join(fields) + "\n")
            self.assertEqual(spindownd.io_count("sda", tmp), 37)
            self.assertIsNone(spindownd.io_count("sdz", tmp))

    def test_io_count_old_kernel(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "sda"))
            with open(os.path.join(tmp, "sda", "stat"), "w") as f:
                f.write("5 0 0 0 7 0 0 0 0 0 0\n")
            self.assertEqual(spindownd.io_count("sda", tmp), 12)


class StatusCommand(unittest.TestCase):
    def test_status_json_without_daemon(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            stdout = sys.stdout
            with open(out, "w") as sys.stdout:
                rc = spindownd.main(["--status-file",
                                     os.path.join(tmp, "none.json"),
                                     "status", "--json"])
            sys.stdout = stdout
            self.assertEqual(rc, 0)
            with open(out) as f:
                self.assertEqual(json.load(f), {})


if __name__ == "__main__":
    unittest.main()
