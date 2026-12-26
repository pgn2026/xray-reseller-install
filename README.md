# Xray Reseller — Public GitHub Installer

This repository publishes the Xray Reseller panel only. The central License API source and installation archive are maintained separately and are not published here.

## Current release

- Reseller panel: **1.2.1 Central License Broker**
- Base archive: v1.2.0 (retained as the verified patch base)
- Release patch set: `patches/v1.2.1/`
- Supported OS: Ubuntu 22.04 or newer
- Database: SQLite

The v1.2.1 release is reconstructed by the GitHub installer from the existing v1.2.0 archive and four small, SHA-256-verified patches. After applying the patches, the installer verifies every file against the v1.2.1 package manifest and checks the version string before running any installer or upgrade script.

## Important: this repository is public

Anyone can download and inspect the panel source. Never commit API management tokens, private signing keys, customer databases, SSH private keys, setup tokens, or server backups to this repository. Do not put a personal GitHub access token in an installation command.

## Install or update

Use the root-level `install-from-github.sh` script. It downloads the verified base archive and patch set over HTTPS, checks their SHA-256 hashes, reconstructs the v1.2.1 package, validates its internal manifest, and displays this menu:

1. **Install** — fresh installation. Existing databases are not overwritten.
2. **Update** — updates an existing panel. The upgrade script creates a protected backup and preserves reseller SQLite data, configuration, and SSH credentials.
3. **Uninstall** — removes the reseller application, service, Nginx site configuration, and environment file. A protected backup is created by default. Permanent data deletion requires a separate confirmation.
4. **Exit** — quit without making changes.

The uninstall option does not uninstall shared system packages, remove the shared Nginx installation, delete Certbot certificates, or modify the central License API.

### One-command launcher

Replace `OWNER` and `REPO` with the GitHub owner and repository name:

```bash
curl -fsSL https://raw.githubusercontent.com/OWNER/REPO/main/install-from-github.sh -o /tmp/xray-reseller-install.sh && sudo bash /tmp/xray-reseller-install.sh OWNER REPO main
```

All interactive prompts are handled by the package installer. For a public HTTPS panel, point the domain to this VPS and make the required firewall ports available. For private access, leave the domain prompt blank and use an SSH tunnel.

## Release files

- `xray-reseller-ubuntu-v1.2.0-central-broker.zip` — verified base archive used to build v1.2.1.
- `SHA256SUMS.txt` — SHA-256 for the base archive.
- `patches/v1.2.1/` — four release patches and their SHA-256 manifest.
- `install-from-github.sh` — verified installer and management menu.

## v1.2.1 Central License Broker

The reseller panel stores only a scoped node bearer token after central registration. The main Senayi/XUI API credential is sent to the License API over HTTPS and encrypted at rest there; reseller XUI requests are proxied through the License API broker. The broker centrally checks license status and live reseller capacity, and restricts operations and editable fields.

The v1.2.1 installer and upgrade script read the configured License API base URL and fetch its Ed25519 public key through HTTPS. The public key is validated and pinned in the reseller environment. The private signing key remains only on the License API server. This supports a fresh License API installation with a newly generated signing key.

**Upgrade order:** first install License API v1.3.0 Central Broker on its own VPS. Then run the reseller GitHub installer and choose **Update** for an existing reseller panel, or **Install** for a fresh reseller panel. After updating, open the reseller panel's main Senayi connection settings, enter a dedicated XUI API token, and test/save the connection. Revoke the previous XUI token only after the new connection succeeds.

Do not use the reseller v1.2.1 package until License API v1.3.0 is installed and reachable over valid HTTPS.

## License

Proprietary software. All rights reserved. Do not redistribute without permission.
