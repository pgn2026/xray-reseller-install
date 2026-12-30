# Xray Reseller — Central License Broker

## Current release

- Reseller panel: **1.2.2**
- Required License API: **1.3.1**
- Release archive: `xray-reseller-ubuntu-v1.2.2-central-broker.zip`
- Checksum: `SHA256SUMS-v1.2.2.txt`

## Interactive management menu

The menu provides **Install**, **Update**, **Check service status**, **Uninstall**, and **Exit**. It manages Xray Reseller only; it does not manage License API, License Center, or X-UI.

On a new Ubuntu server, download the menu script to a file and then run it:

```bash
curl -fsSL https://raw.githubusercontent.com/pgn2026/xray-reseller-install/main/install-from-github.sh -o xray-reseller-menu.sh
sudo bash ./xray-reseller-menu.sh
```

**Important:** Do not run this interactive menu using `curl ... | bash`. Piping the script into Bash can consume the terminal input, causing the menu to report `Invalid selection` instead of receiving your choice.

On a server where this repository has already been cloned, use:

```bash
git pull --ff-only
sudo bash manage.sh
```

The installer downloads the complete v1.2.2 archive and verifies its SHA-256 checksum and package manifest.

## Installation and certificate setup

For domain-based fresh installations, the bootstrap installer configures Certbot HTTP-01 in standalone mode. It briefly stops Nginx to free TCP port 80, then starts Nginx again. The License Center and License API reverse-proxy endpoints may be briefly unavailable during certificate issuance; X-UI on TCP 443 is not affected. The certificate renewal configuration includes Nginx stop/start hooks. Ensure the domain resolves to this server and inbound TCP 80 is reachable from the public Internet.

## Main-panel quota synchronization

The current GitHub management installer applies a verified compatibility patch during both fresh installation and update. The reseller's periodic 30-second sync now reads positive `totalGB` values from the main Senayi panel and updates the local client quota and daily usage snapshot. This keeps reseller quota allocation and the displayed remaining volume consistent with edits made in the main panel.

In X-UI/Senayi, `totalGB=0` means unlimited. The reseller currently uses finite quota reservations, so the synchronization patch retains the existing local reservation for a remote unlimited value rather than treating it as a zero-cost allocation.

## Client creation options

The management installer applies a verified patch during both fresh installation and update. The create-client form supports:

- Selecting multiple permitted Inbounds for one client identity.
- Duration in days. Zero means no time-based expiry.
- Start After First Use. The X-UI/Senayi API stores this as a negative `expiryTime` duration; the panel starts the countdown after the first real traffic.
- Flow: `None`, `xtls-rprx-vision`, or `xtls-rprx-vision-udp443`. Flow can be used only when all selected Inbounds are VLESS.

The reseller stores the selected Inbound IDs and Flow, and its sync job refreshes the memberships from the main panel. Existing single-Inbound records are migrated to a one-item Inbound list automatically. The central License API management menu must also be updated so its broker allowlist accepts the Flow field.

## Bulk user creation

The create-client form supports single-user creation and bulk creation. Quantity `1` keeps the standard single-user behavior; quantities from 2 to 50 create a numbered batch.

- Enter an English prefix. Labels are generated automatically, for example `customer01`, `customer02`, and so on.
- All users in a batch share the selected Inbounds, quota, duration, Start After First Use setting, and Flow. The configured quota is reserved per user (user count × per-user quota).
- Each user is created through the normal server-side client-creation flow, so reseller quota and license capacity checks still apply to every user.
- If quota or license capacity runs out during a batch, creation stops. Previously created users are kept, and the result reports the number created and the reason for stopping.

## Multi-select and bulk delete

The managed-client table now has a checkbox on each row and a select-all checkbox in the header. Selecting one or more users reveals the bulk-delete button.

- Up to 50 users can be selected in one operation.
- A confirmation prompt shows the selected count before deletion.
- Each user is deleted through the existing single-user delete path. The local record is removed and reserved quota is released only after deletion from the main Senayi panel is confirmed.
- If remote deletion is not confirmed for a user, its local record and license/quota reservation are preserved; the other selected users are still processed and the result reports successes and failures.

## Database backup and restore

A dedicated **Database Backup & Restore** page is available to the global administrator only. Reseller accounts cannot see the menu item or access its APIs.

- Create a consistent SQLite snapshot while the panel is running and download it as a `.db` file.
- Keep the latest 20 backups on the server under the panel data directory's `backups` folder, with restricted filesystem permissions.
- View backup date, size and type, and download previously saved backups again.
- Restore from a backup file up to 64 MiB. Before restore, the file is checked for the SQLite signature, database integrity, required core tables and an active global administrator account.
- Immediately before replacement, the server creates an automatic emergency backup of the current database. If restore fails, it attempts to roll back from that emergency copy.
- API requests and periodic synchronization are temporarily paused during restore. All sessions are invalidated after a successful restore; sign in again using credentials present in the restored backup.

**Important:** Restore replaces all current reseller-panel database data with the contents of the selected backup, including the administrator account, resellers, quota allocations, client mappings, settings and audit records. Select the correct file before proceeding. This feature backs up the reseller SQLite database only; it does not include connection secrets, the License API, License Center, or the Senayi/X-UI database. Backups stored on the same VPS do not protect against total server loss, so keep a downloaded copy in a separate secure location.

## Upgrade safety

The upgrade procedure preserves the existing reseller database and configuration and creates backups before updating application files.

Fresh installations use the clean database template included in the release. It contains no production customer data.

Always keep an independent backup before upgrading.

## Installation order

1. Install or upgrade License API to version **1.3.1**.
2. Verify that its health endpoint is reachable over valid HTTPS.
3. Install or upgrade Xray Reseller to version **1.2.2**.

## Repository contents

- `install-from-github.sh` — GitHub bootstrap installer and interactive menu.
- `manage.sh` — local menu launcher for an existing repository clone.
- `xray-reseller-ubuntu-v1.2.2-central-broker.zip` — complete v1.2.2 package.
- `SHA256SUMS-v1.2.2.txt` — v1.2.2 archive checksum.
- `patches/v1.2.1/` — retained historical patches.

The current bootstrap installer uses the complete v1.2.2 archive. The old v1.2.0 ZIP has been removed. The v1.2.1 patch files remain for historical reference only.

## Security

Never upload production databases, database backups, .env files, private keys, API tokens, passwords, logs, or customer data.

Only clean database templates for fresh installations may be included.

## Release notes

See `CHANGELOG_1.2.2.md`.
