# Xray Reseller — Private Distribution Repository

This repository is private and is intended for maintaining the Xray Reseller Ubuntu installer package.

## Version
- Application: Xray Reseller
- Version: 1.1.0 Security Hardened
- Database mode: fresh install with an empty SQLite database
- Central License API: configured in the backend package

## Important: private repository distribution
The bootstrap script that uses anonymous `raw.githubusercontent.com` downloads only works with a public repository. Do not use it with this private repository and do not put a personal GitHub token in an installer command.

A secure one-command customer installer requires a server-side distribution endpoint (for example, a short-lived signed download URL issued by the License API) or another managed read-only distribution mechanism. This is intentionally not claimed as ready yet.

## Package contents
The release archive should be uploaded at the repository root as:

`xray-reseller-ubuntu-v1.1.0.zip`

The archive must be accompanied by a SHA-256 checksum file. Do not commit runtime databases, customer data, credentials, private keys, tokens, or server backups.

## Installation
Do not run an installer from this repository until the private download flow and checksum verification have been configured and tested.

## License
Proprietary software. All rights reserved.