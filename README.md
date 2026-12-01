# debian-release-upgrade

Interaktiver Releasewechsel für Debian Stable, einschließlich APT-Quellen von Raspberry Pi OS. Der Befehl vergleicht das installierte System mit Debians veröffentlichtem Stable-Release. Bei mehreren ausstehenden Hauptversionen ermittelt er den unmittelbaren Nachfolger aus Debians distro-info-data. Vor jedem einzelnen Wechsel fragt er nach. Die Standardantwort ist Nein.

```sh
debian-release-upgrade --check
sudo debian-release-upgrade
sudo debian-release-upgrade --resume
```

Der Prüfmodus benötigt Lesezugriff auf die Quellen und Internetzugang. Beim Upgrade werden zunächst die Pakete der installierten Version aktualisiert. Anschließend lädt APT die Indizes des Ziels, der Updater prüft den Paketindex der nativen Architektur und simuliert das vollständige Upgrade. Danach stellt er die Quellen um und führt das minimale und das vollständige Upgrade durch. APT und dpkg dürfen Rückfragen stellen. Nach erfolgreichem Abschluss neu starten und das Programm für einen weiteren Versionssprung erneut aufrufen.

## Hardware und Treiber

`debian-release-upgrade --check-hardware` erfasst PCI/PCIe, USB-Geräte und ihre Schnittstellen sowie I²C-Adapter und registrierte Clients aus sysfs. Es zeigt gebundene Treiber und fragt für ungebundene Geräte lokal passende Kernelmodule ab. Pro ungebundenem Gerät bietet der Befehl höchstens ein Basispaket aus dem lokalen APT-Index an. Auf einem Pi 5 mit Hailo-8/8L ist das `hailort-pcie-driver`. Das optionale Werkzeug `isenkram-lookup` liefert weitere Zuordnungen anhand der Gerätekennung. Ein Angebot erscheint nur bei eindeutig bekanntem Treiber- oder Firmwarepaket. APT löst dessen Pflichtabhängigkeiten auf. Empfehlungen und Vorschläge sind für diesen Installationsbefehl deaktiviert.

Die Prüfung funktioniert ohne Internetzugang oder Root-Rechte. Im Terminal kann man jedes Paketangebot bestätigen. Bei umgeleiteter Eingabe gibt der Befehl die Installationsbefehle aus. Eine Treiberbindung belegt die Erkennung durch den Kernel. Für den Nachweis der Gerätefunktion ist ein Funktionstest nötig.

I²C-Geräte können angeschlossen sein, ohne beim Kernel registriert zu sein. `--check-hardware --probe-i2c BUS` startet auf einem ausdrücklich gewählten Adapter `i2cdetect` mit dessen Bestätigungsfrage. Voraussetzung sind `i2c-tools` und der Geräteknoten `/dev/i2c-BUS`. Aktive Abfragen können Geräte stören. Eine antwortende Adresse allein verrät weder das Modell noch den passenden Treiber.

## Paketquellen und Wiederaufnahme

Der Updater verarbeitet klassische `.list`-Dateien und Deb822-`.sources`. Er übernimmt unterstützte Debian- und Raspberry-Pi-Spiegel, Komponenten und Quelloptionen. Eigene Debian-Spiegel können mit `--mirror-host HOSTNAME` angegeben werden. Fremdquellen und Zusatz-Suites wie Backports werden beim Wechsel deaktiviert und im Plan aufgeführt. Die Freigabe eines Spiegelhosts setzt voraus, dass er die entsprechenden Debian-Suites tatsächlich anbietet. Ein archiviertes Release benötigt weiterhin erreichbare, von APT akzeptierte Paketquellen.

Die ursprünglichen Quellen liegen vor dem ersten Paketvorgang in `/var/lib/debian-release-upgrade/active/sources-before.tar`. Nach Abschluss zeigt das Programm den dauerhaften Sicherungspfad an. Mit `tar -tf DATEI` lässt sich der Inhalt ansehen. Das Archiv sichert die Paketquellen. Für eine Wiederherstellung des Betriebssystems samt Paketen und Daten braucht man ein Systembackup.

Nach einer Unterbrechung denselben Vorgang mit `sudo debian-release-upgrade --resume` fortsetzen. Bei einer von dpkg gemeldeten unterbrochenen Konfiguration zuerst dessen Diagnose bearbeiten. Der Updater behält seinen letzten Schritt und erkennt nachträgliche Änderungen an den Quellen. Ein Neustart trennt zwei erfolgreiche Versionssprünge.

## Einsatzbereich

Vorausgesetzt sind Python 3.7 oder neuer, APT, dpkg und die üblichen Quellpfade unter `/etc/apt`. Die Erkennung verwendet öffentliche Debian-Metadaten über HTTPS. APT prüft die Archive nach den Einstellungen des Systems. Paket-Pinning, gehaltene Pakete und produktspezifische Migrationen benötigen bei Konflikten die Entscheidung des Administrators. Vor einem realen Upgrade die Release Notes und das Systembackup prüfen. Für Raspberry Pi OS empfiehlt der Hersteller beim Hauptversionswechsel ein frisches Image.

## Bauen und installieren

```sh
make test
make package
sudo apt install ./dist/debian-release-upgrade_0.2.1_all.deb
```

[Debian Release Notes](https://www.debian.org/releases/stable/releasenotes) · [Raspberry Pi OS](https://www.raspberrypi.com/news/trixie-the-new-version-of-raspberry-pi-os/)
