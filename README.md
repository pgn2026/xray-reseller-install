# Xray Reseller — Public GitHub Installer

This repository distributes the Xray Reseller Ubuntu installer package.

## Version
- Application: Xray Reseller
- Package: **1.2.0 Central License Broker**
- Supported OS: Ubuntu 22.04 or newer
- Database: SQLite

## Important: this repository is public
Anyone can download the ZIP archive and inspect the application source. Never commit API management tokens, private signing keys, customer databases, SSH private keys, setup tokens, or server backups to this repository. Do not put a personal GitHub access token in an installation command.

## Installation and management

Use the root-level `install-from-github.sh` script. It verifies the package SHA-256 before running it and displays this menu:

1. **Install** — fresh installation. Existing databases are not overwritten.
2. **Update** — updates an existing installation. The v1.2.0 upgrade script creates a protected backup and migrates the reseller panel to the central License Broker architecture.
3. **Uninstall** — removes the Xray Reseller application, its systemd service, its Nginx site configuration, and its environment file. A protected backup is created by default. Permanent data deletion requires a separate confirmation.
4. **Exit** — quit without making changes.

The uninstall option does not uninstall shared system packages, remove the shared Nginx installation, or delete Certbot certificates. It does not modify the central License API or License Center.

### One-command launcher

Replace `OWNER` and `REPO` with the GitHub owner and repository name:

```bash
curl -fsSL https://raw.githubusercontent.com/OWNER/REPO/main/install-from-github.sh -o /tmp/xray-reseller-install.sh && sudo bash /tmp/xray-reseller-install.sh OWNER REPO main
```

All interactive installation prompts are handled by the package installer. Leave the domain prompt blank to use private/local access through an SSH tunnel. For a public HTTPS panel, point the domain to this VPS and make the required firewall ports available.

## Package contents
- `xray-reseller-ubuntu-v1.2.0-central-broker.zip` — Ubuntu application and upgrade package.
- `SHA256SUMS.txt` — SHA-256 checksum for the release archive.
- `install-from-github.sh` — verified installer and management menu.

## v1.2.0 security architecture
The reseller panel no longer keeps the main XUI API credential after successful central registration. XUI API calls are routed through the License API broker using a scoped node token. The License API centrally checks license status and reseller capacity. The License API package itself is maintained and upgraded separately; it is not included in this repository.

**Upgrade prerequisite:** update the License API to v1.3.0 Central Broker on its VPS before updating the reseller panel to v1.2.0. After the reseller upgrade, open the reseller panel's main Senayi panel connection settings and test/save the connection to complete migration. Create and save a dedicated XUI API token, then revoke the old token only after the new connection succeeds.

Do not use the reseller v1.2.0 package until the License API broker v1.3.0 is installed and reachable over valid HTTPS.

## License
Proprietary software. All rights reserved. Do not redistribute without permission.
