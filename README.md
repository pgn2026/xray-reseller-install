# Xray Reseller — Central License Broker

## Current release

- Reseller panel: **1.2.2**
- Required License API: **1.3.1**
- Release archive: `xray-reseller-ubuntu-v1.2.2-central-broker.zip`
- Checksum: `SHA256SUMS-v1.2.2.txt`

## Installation

Run the GitHub bootstrap installer on Ubuntu:

`bash install-from-github.sh`

The bootstrap installer downloads the complete v1.2.2 archive and verifies its SHA-256 checksum and package manifest.

Choose fresh installation or upgrade from its menu.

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
- `xray-reseller-ubuntu-v1.2.0-central-broker.zip` — retained historical base archive.
- `patches/v1.2.1/` — retained historical patches.
- `SHA256SUMS.txt` — historical base archive checksum.

The current bootstrap installer uses the complete v1.2.2 archive.

## Security

Never upload production databases, database backups, .env files, private keys, API tokens, passwords, logs, or customer data.

Only clean database templates for fresh installations may be included.

## Release notes

See `CHANGELOG_1.2.2.md`.
