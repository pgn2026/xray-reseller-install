# Xray Reseller — Central License Broker

## Current release

- Reseller panel: **1.2.2**
- Required License API: **1.3.1**
- Release archive: `xray-reseller-ubuntu-v1.2.2-central-broker.zip`
- Checksum: `SHA256SUMS-v1.2.2.txt`

## Installation

Run the dedicated management menu on Ubuntu. In an existing repository clone, refresh it first:

```bash
git pull --ff-only
sudo bash manage.sh
```

The menu provides **Install**, **Update**, **Check service status**, **Uninstall**, and **Exit**. The older `install-from-github.sh` entry point opens the same menu.

The installer downloads the complete v1.2.2 archive and verifies its SHA-256 checksum and package manifest.

For domain-based fresh installations, the bootstrap installer configures Certbot HTTP-01 in standalone mode. It briefly stops Nginx to free TCP port 80, then starts Nginx again. The License Center and License API reverse-proxy endpoints may be briefly unavailable during certificate issuance; X-UI on TCP 443 is not affected. The certificate renewal configuration includes Nginx stop/start hooks. Ensure the domain resolves to this server and inbound TCP 80 is reachable from the public Internet.

## Upgrade safety

The upgrade procedure preserves the existing reseller database and configuration and creates backups before updating application files.

Fresh installations use the clean database template included in the release. It contains no production customer data.

Always keep an independent backup before upgrading.

## Installation order

1. Install or upgrade License API to version **1.3.1**.
2. Verify that its health endpoint is reachable over valid HTTPS.
3. Install or upgrade Xray Reseller to version **1.2.2**.

## Repository contents

- `install-from-github.sh` — GitHub bootstrap installer.
- `xray-reseller-ubuntu-v1.2.2-central-broker.zip` — complete v1.2.2 package.
- `SHA256SUMS-v1.2.2.txt` — v1.2.2 archive checksum.
- `patches/v1.2.1/` — retained historical patches.

The current bootstrap installer uses the complete v1.2.2 archive. The old v1.2.0 ZIP has been removed. The v1.2.1 patch files remain for historical reference only.

## Security

Never upload production databases, database backups, .env files, private keys, API tokens, passwords, logs, or customer data.

Only clean database templates for fresh installations may be included.

## Release notes

See `CHANGELOG_1.2.2.md`.
