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
