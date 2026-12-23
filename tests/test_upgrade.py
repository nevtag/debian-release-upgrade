import contextlib
import importlib.machinery
import importlib.util
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

loader = importlib.machinery.SourceFileLoader("upgrader", str(Path(__file__).resolve().parents[1] / "debian-release-upgrade"))
spec = importlib.util.spec_from_loader(loader.name, loader)
u = importlib.util.module_from_spec(spec)
loader.exec_module(u)


class Sources(unittest.TestCase):
    def test_declined_upgrade(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            check_time = stack.enter_context(patch.object(u, "check_time_sync"))
            stack.enter_context(patch.object(u, "STATE", Path(tmp)))
            stack.enter_context(patch.object(u, "ACTIVE", Path(tmp) / "active"))
            stack.enter_context(patch.object(u, "installed", return_value=(12, "bookworm")))
            stack.enter_context(patch.object(u, "release", return_value=(13, "trixie")))
            stack.enter_context(patch.object(u, "apt_paths"))
            stack.enter_context(patch.object(u.sys, "argv", ["debian-release-upgrade"]))
            stack.enter_context(patch.object(u.sys.stdin, "isatty", return_value=True))
            stack.enter_context(patch.object(u.os, "geteuid", return_value=0))
            stack.enter_context(patch.object(u, "sources", return_value={
                "sources.list": b"deb http://deb.debian.org/debian bookworm main\n"}))
            ask = stack.enter_context(patch("builtins.input", return_value=""))
            prepare = stack.enter_context(patch.object(u, "prepare"))
            u.main()
            check_time.assert_called_once_with()
            self.assertIn("trixie", ask.call_args.args[0])
            prepare.assert_not_called()

    def test_intermediate(self):
        data = b"version,series\n11,bullseye\n12,bookworm\n13,trixie\n"
        with patch.object(u.Path, "exists", return_value=False), patch.object(u, "urlopen", return_value=io.BytesIO(data)):
            self.assertEqual(u.next_release(10, (13, "trixie")), "bullseye")
        self.assertEqual(u.next_release(12, (13, "trixie")), "trixie")
        self.assertIsNone(u.next_release(13, (13, "trixie")))

    def test_pi_and_security(self):
        text = ("deb [arch=arm64] http://archive.raspberrypi.com/debian/ stable main\n"
                "deb http://security.debian.org/debian-security buster/updates main\n"
                "deb http://deb.debian.org/debian buster-backports main\n")
        result, count, notes = u.convert("pi.list", text, "buster", "bullseye", [])
        self.assertIn("[arch=arm64] http://archive.raspberrypi.com/debian/ bullseye main", result)
        self.assertIn("bullseye-security", result)
        self.assertEqual(count, 1)
        self.assertEqual(notes, ["Suite buster-backports"])

    def test_deb822(self):
        source = ("Types: deb\nURIs: https://deb.debian.org/debian\n https://foreign.example/debian\n"
                  "Suites: bookworm\n bookworm-updates bookworm-backports\nComponents: main\n"
                  "Signed-By:\n -----BEGIN PGP PUBLIC KEY BLOCK-----\n .\n XYZ\n"
                  "\nEnabled: no\nTypes: deb\nURIs: https://example.net\nSuites: sid\n")
        result, count, notes = u.convert("os.sources", source, "bookworm", "trixie", [])
        self.assertEqual(count, 1)
        self.assertEqual(len(notes), 2)
        self.assertIn("Suites: trixie trixie-updates\n", result)
        self.assertNotIn("foreign.example", result)
        self.assertIn("Signed-By:" + source.split("Signed-By:")[1], result)

    def test_resume_and_backup(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            apt = Path(tmp) / "apt"
            state = Path(tmp) / "state"
            (apt / "sources.list.d").mkdir(parents=True)
            state.mkdir()
            for key, val in [("APT", apt), ("STATE", state), ("ACTIVE", state / "active")]:
                stack.enter_context(patch.object(u, key, val))
            path = apt / "sources.list"
            before = b"deb http://deb.debian.org/debian bookworm main\n"
            path.write_bytes(before)
            original = u.sources()
            desired, _ = u.render(original, "bookworm", "trixie", [])
            u.prepare(original, original, desired, "bookworm", "trixie")
            def interrupt(cmd):
                if "upgrade" in cmd:
                    raise subprocess.CalledProcessError(100, cmd)
            stack.enter_context(patch.object(u, "check_index"))
            stack.enter_context(patch.object(u, "installed", return_value=(13, "trixie")))
            stack.enter_context(patch.object(u, "boot_id", return_value="boot"))
            check_time = stack.enter_context(patch.object(u, "check_time_sync"))
            with patch.object(u, "run", side_effect=interrupt), self.assertRaises(subprocess.CalledProcessError):
                u.execute()
            self.assertEqual((u.ACTIVE / "phase").read_text(), "minimal")
            self.assertEqual(path.read_bytes(), desired["sources.list"])
            path.write_bytes(b"# external edit\n")
            with self.assertRaises(ValueError):
                u.execute()
            check_time.assert_not_called()
            path.write_bytes(desired["sources.list"])
            output = io.StringIO()
            with patch.object(u, "run") as run, contextlib.redirect_stdout(output):
                u.execute()
            check_time.assert_called_once_with()
            self.assertIn("debian-release-upgrade --check", output.getvalue())
            self.assertEqual(sum("dist-upgrade" in c.args[0] for c in run.call_args_list), 1)
            with tarfile.open(next(state.glob("bookworm-trixie-*/sources-before.tar"))) as archive:
                self.assertEqual(archive.extractfile("sources.list").read(), before)


class TimeSync(unittest.TestCase):
    def test_check_current_release_without_time_service(self):
        output = io.StringIO()
        missing = "CanNTP=no\nNTP=no\nNTPSynchronized=no\n"
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(u.sys, "argv", ["debian-release-upgrade", "--check"]))
            stack.enter_context(patch.object(u, "installed", return_value=(13, "trixie")))
            stack.enter_context(patch.object(u, "release", return_value=(13, "trixie")))
            stack.enter_context(contextlib.redirect_stdout(output))
            result = subprocess.CompletedProcess([], 0, stdout=missing)
            command = stack.enter_context(patch.object(subprocess, "run", return_value=result))
            u.main()
        self.assertEqual(command.call_count, 1)
        self.assertEqual(command.call_args.args[0], [
            "timedatectl", "show", "-p", "CanNTP", "-p", "NTP", "-p", "NTPSynchronized"])
        self.assertGreater(command.call_args.kwargs["timeout"], 0)
        self.assertIn("Warnung", output.getvalue())
        self.assertIn("kein NTP-Dienst", output.getvalue())
        self.assertIn("Systemuhr nicht synchronisiert", output.getvalue())
        self.assertIn("Kein neueres stabiles Release", output.getvalue())

    def test_service_and_clock_are_independent(self):
        for available, active, synced, service, warning in [
            ("yes", "yes", "yes", "NTP-Dienst aktiv", False),
            ("yes", "yes", "no", "NTP-Dienst aktiv", True),
            ("yes", "no", "no", "NTP-Dienst inaktiv", True),
            ("no", "no", "yes", "kein NTP-Dienst", True),
        ]:
            with self.subTest(service=service, synced=synced):
                data = f"NTPSynchronized={synced}\nCanNTP={available}\nNTP={active}\n"
                output = io.StringIO()
                with patch.object(u, "tool_output", return_value=data), contextlib.redirect_stdout(output):
                    u.check_time_sync()
                self.assertIn(service, output.getvalue())
                clock = "synchronisiert" if synced == "yes" else "nicht synchronisiert"
                self.assertIn("Systemuhr " + clock, output.getvalue())
                self.assertEqual("Warnung" in output.getvalue(), warning)

    def test_unavailable_status_is_informational(self):
        for result in (FileNotFoundError(), subprocess.TimeoutExpired("timedatectl", 5),
                       subprocess.CompletedProcess([], 1, stdout=""),
                       subprocess.CompletedProcess([], 0, stdout="NTP=yes\n"),
                       subprocess.CompletedProcess([], 0, stdout="CanNTP=yes\nNTP=yes\nNTPSynchronized=?")):
            with self.subTest(result=result), contextlib.redirect_stdout(io.StringIO()) as output:
                with patch.object(subprocess, "run", side_effect=[result]):
                    u.check_time_sync()
                self.assertIn("nicht prüfbar", output.getvalue())
                self.assertNotIn("Systemuhr synchronisiert", output.getvalue())


class Hardware(unittest.TestCase):
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for bus, name, attrs in [
                ("pci", "0000:01:00.0", {"vendor": "0x1e60", "device": "0x2864"}),
                ("usb", "1-1", {"product": "Camera", "idVendor": "abcd", "idProduct": "1234"}),
                ("usb", "1-1:1.0", {"interface": "Video", "modalias": "usb:test"}),
                ("i2c", "i2c-1", {"name": "Sensorbus"}),
                ("i2c", "1-0048", {"name": "tmp102", "modalias": "i2c:tmp102"}),
            ]:
                path = root / bus / "devices" / name
                path.mkdir(parents=True)
                for key, value in attrs.items():
                    (path / key).write_text(value + "\n")
            (root / "usb/devices/1-1:1.0/driver").symlink_to("/drivers/uvcvideo")
            with patch.object(u.shutil, "which", return_value=None):
                rows = {r[1].name: r for r in u.hardware_devices(root, root / "dev")}
            self.assertEqual(rows["0000:01:00.0"][-1], "1e60:2864")
            self.assertEqual(rows["1-1"][-1], "abcd:1234")
            self.assertEqual(rows["1-1:1.0"][3], "uvcvideo")
            self.assertIn("kein Geräteknoten", rows["i2c-1"][2])
            self.assertEqual(rows["1-0048"][4], "i2c:tmp102")

    def test_offers(self):
        self.assertEqual(u.base_package("pci", "1e60:2864", "", True, None), "hailort-pcie-driver")
        self.assertIsNone(u.base_package("pci", "1e60:2864", "", False, None))
        with patch.object(u, "tool_output", return_value="firmware-realtek\nfoo-suite\n--bogus\nfirmware-realtek"):
            self.assertEqual(u.base_package("usb", "", "usb:test", False, "lookup"), "firmware-realtek")
        for results in ("foo-suite\nfoo-dev", "firmware-realtek\nfirmware-atheros"):
            with patch.object(u, "tool_output", return_value=results):
                self.assertIsNone(u.base_package("usb", "", "usb:test", False, "lookup"))

    def test_install_requires_consent(self):
        row = ("pci", Path("test"), "Chip", "", "", "1e60:2864")
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(u.Path, "is_dir", return_value=True))
            stack.enter_context(patch.object(u, "hw_text", return_value="Raspberry Pi 5"))
            stack.enter_context(patch.object(u, "hardware_devices", return_value=[row, row]))
            stack.enter_context(patch.object(u, "package_status", return_value=("1", False)))
            stack.enter_context(patch.object(u.sys.stdin, "isatty", return_value=True))
            stack.enter_context(patch.object(u.os, "geteuid", return_value=1000))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            run = stack.enter_context(patch.object(u, "run"))
            with patch("builtins.input", return_value=""):
                u.show_hardware()
            run.assert_not_called()
            with patch("builtins.input", return_value="ja"):
                u.show_hardware()
            run.assert_called_once_with(["sudo", "apt-get", "install", "--no-install-recommends", "--no-install-suggests", "hailort-pcie-driver"])
