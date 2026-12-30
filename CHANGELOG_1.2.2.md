# Changelog 1.2.2

# Xray Reseller 1.2.2

## Requirements
- Central License API: 1.3.1

## Changes
- Updated the reseller application version to 1.2.2.
- Updated the License API dependency to version 1.3.1.
- Improved synchronization of managed clients with the main Senayi panel.
- Added handling for managed clients no longer present on the main panel.
- Improved managed-client status handling and list filtering.
- Updated automatic frontend list refresh.
- Added a clean database template for fresh installations.
- Updated the GitHub bootstrap installer to download and verify the complete v1.2.2 archive.
- Changed fresh-install certificate issuance to Certbot standalone HTTP-01, with a guarded temporary Nginx stop/start and automatic renewal hooks.
- Retained the v1.2.0 base archive and v1.2.1 patches for historical reference.

## Database safety
- The fresh-install database template contains no production customer data.
- The upgrade procedure preserves the existing reseller database and configuration.
- No production database, credentials, environment files, or private signing keys are included.

## Post-release fix — main-panel quota synchronization

- The periodic managed-client sync now mirrors positive `totalGB` values edited in the main Senayi panel into the reseller database.
- The synchronized quota is used for reseller allocation calculations and the daily usage snapshot.
- Remote `totalGB=0` (unlimited) retains the existing finite local quota reservation; it is not converted into a zero-cost reseller allocation.
- The GitHub bootstrap installer applies this verified patch during both install and update.

## Post-release fix — client creation options

- Added multi-Inbound selection for one managed client identity.
- Added Duration (days), including no-expiry when set to zero.
- Added Start After First Use using the negative `expiryTime` duration convention used by X-UI/Senayi.
- Added Flow options `xtls-rprx-vision` and `xtls-rprx-vision-udp443`, restricted to VLESS-only Inbound selections.
- Added local persistence and periodic reconciliation for a client's Inbound membership and Flow.
- Updated delayed-start status/display handling so a negative `expiryTime` is not shown as expired.
- The GitHub bootstrap installer applies the changes during both install and update, while preserving the existing reseller database.
## Post-release fix — bulk user creation

- Added bulk creation to the existing create-client form, with a configurable count from 2 to 50 and automatic numbered labels.
- Reuses the validated single-client creation path for each user, preserving the existing quota, license, inbound, duration, first-use and Flow checks.
- Stops on the first failure and reports partial completion without deleting users that were already created.
- Applied by the GitHub management installer during both install and update; no database schema change is required.
## Post-release fix — multi-select and bulk delete

- Added per-row user checkboxes and a select-all checkbox to the managed-client table.
- Added bulk deletion for up to 50 selected users with a confirmation prompt.
- Reuses the existing single-client deletion path for each selected user, preserving remote confirmation, audit records, ownership checks, and safe quota/license-capacity release.
- Failed remote deletions retain their local records and reservations; other selected users continue to be processed and partial results are returned.
- Applied by the GitHub management installer during both install and update; no database schema change is required.
## Database backup and restore

- Added a global-admin-only database backup and restore page.
- Added consistent SQLite snapshot downloads and a server-side list of the latest 20 backups.
- Added SQLite integrity/schema validation and a 64 MiB restore upload limit.
- Restore creates an automatic emergency backup, temporarily pauses API activity and periodic sync, invalidates all sessions after success, and attempts rollback if restoration fails.
- Updated the reseller Nginx site to accept database restore uploads up to 64 MiB.

