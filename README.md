# Xray Reseller — Public GitHub Installer

This repository distributes the Xray Reseller Ubuntu installer package.

## Version
- Application: Xray Reseller
- Package: 1.1.0 Security Hardened
- Supported OS: Ubuntu 22.04 or newer
- Database: SQLite

## Important: this repository is public
Anyone can download the ZIP archive and inspect the application source. Never commit API management tokens, private signing keys, customer databases, SSH private keys, setup tokens, or server backups to this repository. Do not put a personal GitHub access token in an installation command.

## Installation and management

Use the root-level `install-from-github.sh` script. It verifies the package SHA-256 before running it and displays this menu:

1. **Install** — fresh installation with an empty SQLite database. Existing databases are not overwritten.
2. **Update** — updates an existing installation. The upgrade script creates a protected backup and preserves the SQLite database, encrypted secrets, and SSH credentials.
3. **Uninstall** — removes the Xray Reseller application, its systemd service, its Nginx site configuration, and its environment file. A protected backup is created by default. Permanent data deletion requires a separate confirmation.
4. **Exit** — quit without making changes.

The uninstall option does not uninstall shared system packages, remove the shared Nginx installation, or delete Certbot certificates. It does not modify the central License API or License Center.

### One-command launcher

Replace `OWNER` and `REPO` with the GitHub owner and repository name:

```bash
curl -fsSL https://raw.githubusercontent.com/OWNER/REPO/main/install-from-github.sh -o /tmp/xray-reseller-install.sh && sudo bash /tmp/xray-reseller-install.sh OWNER REPO main
```

All interactive installation prompts are in English. Leave the domain prompt blank to use private/local access through an SSH tunnel. For a public HTTPS panel, point the domain to this VPS and make the required firewall ports available.

## Package contents
- `xray-reseller-ubuntu-v1.1.0.zip` — Ubuntu application and package installer.
- `SHA256SUMS.txt` — SHA-256 checksum for the release archive.
- `install-from-github.sh` — verified installer and management menu.

The reseller panel's License API connection is configured separately in the panel. This package is for Xray Reseller; it does not install a License API or License Center.

## License
Proprietary software. All rights reserved. Do not redistribute without permission.
