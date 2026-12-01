.PHONY: package test
package:
	@set -eu; stage=$$(mktemp -d); trap 'rm -rf "$$stage"' EXIT; \
	install -D -m 0644 packaging/control "$$stage/DEBIAN/control"; \
	install -D -m 0755 debian-release-upgrade "$$stage/usr/bin/debian-release-upgrade"; \
	install -D -m 0644 README.md "$$stage/usr/share/doc/debian-release-upgrade/README.md"; \
	chmod 0755 "$$stage"; mkdir -p dist; dpkg-deb --root-owner-group --build "$$stage" dist/
test:
	python3 -B -m unittest discover -s tests -v
