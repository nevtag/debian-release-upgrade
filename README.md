# debian-release-upgrade

An interactive command-line tool for upgrading Debian Stable one major release at a time. It checks which stable release Debian has published, identifies the next upgrade for the installed system and asks for confirmation before changing any packages. If several releases are pending, run the tool again after each upgrade and reboot.

## Install

Download the Debian package from [GitHub Releases](https://github.com/nevtag/debian-release-upgrade/releases/latest), then install it from the download directory.

```sh
sudo apt install ./debian-release-upgrade_0.2.3_all.deb
```

## Check and upgrade

```sh
debian-release-upgrade --check
sudo debian-release-upgrade
```

The check reads the local APT sources and queries Debian release metadata over HTTPS. Review the [release notes](https://www.debian.org/releases/stable/releasenotes) and your system backup before confirming an upgrade. Pressing Enter at the confirmation prompt declines the upgrade.

The tool updates packages for the current release, fetches the target release indexes, checks the package index for the native architecture and simulates the full upgrade. It then switches the APT sources and performs a minimal upgrade followed by the full upgrade. APT and dpkg may ask additional questions during these steps.

### Time synchronization

The tool checks the local clock before looking up releases and after each completed upgrade, including a resumed upgrade. **After rebooting, run `debian-release-upgrade --check` again.** The check also runs when the system is already on the latest release.

The report uses `timedatectl show` to distinguish a missing or inactive NTP service from an active service still waiting for synchronization. If no service is detected, check whether your chosen time service (for example, `systemd-timesyncd` or `chrony`) is installed and enabled. A clock can still appear synchronized immediately after the service disappears.

The check reports when `timedatectl` cannot provide the status. It does not measure clock drift, change services, install packages or block the upgrade.

## Package sources and recovery

The updater reads both traditional `.list` files and Deb822 `.sources` files under `/etc/apt`. It preserves components and options for recognized Debian and Raspberry Pi repositories. The plan identifies third-party repositories and additional suites such as backports that will be disabled. Use `--mirror-host HOSTNAME` for a custom Debian mirror that serves the required suites. Archived releases require reachable package indexes that APT accepts.

Before the first package operation, the updater saves the original source files to `/var/lib/debian-release-upgrade/active/sources-before.tar`. It prints the final archive path when the upgrade finishes. Use `tar -tf PATH` to inspect the archive. Restoring installed packages and user data requires a separate system backup.

To continue an interrupted upgrade, run:

```sh
sudo debian-release-upgrade --resume
```

If dpkg reports an interrupted package configuration, follow its diagnostic first. The updater records the current step and detects external changes to source files during recovery.

## Hardware and drivers

```sh
debian-release-upgrade --check-hardware
```

The hardware check reads PCI/PCIe devices, USB devices and interfaces, and I²C adapters and registered clients from sysfs. It reports bound drivers and looks up matching local kernel modules for unbound devices. When it can identify a single base driver or firmware package in the local APT index, it offers to install that package with required dependencies. The optional `isenkram-lookup` tool provides additional device mappings.

The inventory works offline without root access. In an interactive terminal, each installation requires confirmation. With redirected input, the tool prints the installation command. A bound driver shows that the kernel recognizes a device. Testing the device itself requires a functional check.

For an active I²C address scan, use `--check-hardware --probe-i2c BUS`. This requires `i2c-tools` and the corresponding `/dev/i2c-BUS` device node. Active probes can disturb devices on the bus, so `i2cdetect` asks for confirmation. A responding address alone cannot identify the device model or its driver.

## Requirements and build

The updater requires Python 3.7 or later, APT, dpkg and the standard APT source paths. Package holds, pinning and application-specific migrations may require manual intervention. For Raspberry Pi OS, [the vendor recommends a fresh image for major upgrades](https://www.raspberrypi.com/news/trixie-the-new-version-of-raspberry-pi-os/).

To run the tests and build a package on Debian:

```sh
make test
make package
```

The resulting `.deb` is written to `dist/`.
