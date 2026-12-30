#!/usr/bin/env bash
set -Eeuo pipefail

# Public GitHub bootstrapper for Xray Reseller.
# The bundled archive is downloaded over HTTPS and verified before execution.

fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

[[ "$EUID" -eq 0 ]] || fail "Run as root: sudo bash install-from-github.sh OWNER REPO [BRANCH]"

OWNER="${1:-pgn2026}"
REPO="${2:-xray-reseller-install}"
REF="${3:-main}"
[[ "$OWNER" =~ ^[A-Za-z0-9-]{1,39}$ && "$OWNER" != -* && "$OWNER" != *- ]] || fail "Invalid GitHub owner."
[[ "$REPO" =~ ^[A-Za-z0-9._-]{1,100}$ ]] || fail "Invalid GitHub repository name."
[[ "$REF" =~ ^[A-Za-z0-9._-]{1,80}$ ]] || fail "Invalid branch/tag. Use a simple ref such as main."

APP_DIR="/opt/xray-reseller"
DATA_DIR="/var/lib/xray-reseller"
SERVICE_FILE="/etc/systemd/system/xray-reseller.service"
ENV_FILE="/etc/xray-reseller.env"
SETUP_TOKEN_FILE="/root/xray-reseller-setup-token.txt"
NGINX_SITE="/etc/nginx/sites-available/xray-reseller.conf"
NGINX_ACME_SITE="/etc/nginx/sites-available/xray-reseller-acme.conf"
NGINX_LIMITS="/etc/nginx/conf.d/xray-reseller-rate-limit.conf"
BASE_ZIP_NAME="xray-reseller-ubuntu-v1.2.2-central-broker.zip"
BASE="https://raw.githubusercontent.com/${OWNER}/${REPO}/${REF}"
PATCH_CLIENT_OPTIONS_REF="b85b41a58322124664c25df472d8b368fc9bb431"
TMP_DIR=""

cleanup() {
  [[ -z "$TMP_DIR" ]] || rm -rf "$TMP_DIR"
}
trap cleanup EXIT

show_menu() {
  printf '\n========================================\n'
  printf '       Xray Reseller Management\n'
  printf '========================================\n'
  printf '1) Install\n'
  printf '2) Update\n'
  printf '3) Check service status\n'
  printf '4) Uninstall\n'
  printf '5) Exit\n\n'
  read -r -p 'Select an option [1-5]: ' ACTION
  case "$ACTION" in
    1) ACTION="install" ;;
    2) ACTION="update" ;;
    3) ACTION="status" ;;
    4) ACTION="uninstall" ;;
    5) printf 'Cancelled.\n'; exit 0 ;;
    *) printf 'Invalid selection. Please choose 1, 2, 3, 4, or 5.\n'; show_menu ;;
  esac
}

uninstall_xray_reseller() {
  if [[ ! -e "$APP_DIR" && ! -d "$DATA_DIR" && ! -f "$SERVICE_FILE" && ! -f "$ENV_FILE" ]]; then
    printf '\nXray Reseller does not appear to be installed on this server.\n'
    return 0
  fi

  printf '\nThis will remove the Xray Reseller application, service, and its Nginx site configuration.\n'
  printf 'The central License API and License Center will not be changed.\n'
  read -r -p 'Type UNINSTALL to continue: ' CONFIRM
  [[ "$CONFIRM" == "UNINSTALL" ]] || { printf 'Uninstall cancelled.\n'; return 0; }

  KEEP_DATA="yes"
  if [[ -d "$DATA_DIR" || -f "$ENV_FILE" || -f "$SETUP_TOKEN_FILE" ]]; then
    read -r -p 'Create a protected backup of panel data and configuration before removal? [Y/n]: ' KEEP_ANSWER
    case "${KEEP_ANSWER,,}" in
      n|no)
        read -r -p 'This permanently deletes the panel data. Type DELETE to confirm: ' DELETE_CONFIRM
        [[ "$DELETE_CONFIRM" == "DELETE" ]] || { printf 'Data deletion was not confirmed; keeping a backup instead.\n'; KEEP_DATA="yes"; }
        [[ "$DELETE_CONFIRM" == "DELETE" ]] && KEEP_DATA="no"
        ;;
      *) KEEP_DATA="yes" ;;
    esac
  fi

  if [[ "$KEEP_DATA" == "yes" ]] && { [[ -d "$DATA_DIR" ]] || [[ -f "$ENV_FILE" ]] || [[ -f "$SETUP_TOKEN_FILE" ]]; }; then
    BACKUP_DIR="/var/backups/xray-reseller-uninstall-$(date -u +%Y%m%d-%H%M%S)"
    install -d -o root -g root -m 0700 "$BACKUP_DIR"
    [[ ! -d "$DATA_DIR" ]] || cp -a "$DATA_DIR" "$BACKUP_DIR/data"
    [[ ! -f "$ENV_FILE" ]] || cp -a "$ENV_FILE" "$BACKUP_DIR/xray-reseller.env"
    [[ ! -f "$SETUP_TOKEN_FILE" ]] || cp -a "$SETUP_TOKEN_FILE" "$BACKUP_DIR/setup-token.txt"
    chmod -R go-rwx "$BACKUP_DIR"
    printf 'Protected backup created: %s\n' "$BACKUP_DIR"
  fi

  systemctl disable --now xray-reseller.service >/dev/null 2>&1 || true
  rm -f "$SERVICE_FILE"
  systemctl daemon-reload

  rm -f \
    /etc/nginx/sites-enabled/xray-reseller.conf \
    /etc/nginx/sites-enabled/xray-reseller-acme.conf \
    "$NGINX_SITE" "$NGINX_ACME_SITE" "$NGINX_LIMITS"
  if command -v nginx >/dev/null 2>&1; then
    if nginx -t >/dev/null 2>&1; then
      systemctl reload nginx >/dev/null 2>&1 || true
    else
      printf 'WARNING: Nginx configuration check failed. Other Nginx settings were left untouched.\n'
    fi
  fi

  rm -rf "$APP_DIR" "$DATA_DIR"
  rm -f "$ENV_FILE" "$SETUP_TOKEN_FILE"
  if id xrayreseller >/dev/null 2>&1; then userdel xrayreseller >/dev/null 2>&1 || true; fi

  printf '\nXray Reseller has been uninstalled.\n'
  printf 'System packages, shared Nginx installation, and Certbot certificates were left untouched.\n'
}


show_xray_reseller_status() {
  printf '\n========================================\n'
  printf '       Xray Reseller Service Status\n'
  printf '========================================\n'

  if systemctl is-active --quiet xray-reseller.service; then
    printf 'xray-reseller.service: ACTIVE\n'
  else
    printf 'xray-reseller.service: NOT ACTIVE\n'
  fi
  if systemctl is-enabled --quiet xray-reseller.service 2>/dev/null; then
    printf 'Service startup: ENABLED\n'
  else
    printf 'Service startup: NOT ENABLED\n'
  fi

  if [[ -d "$APP_DIR" ]]; then printf 'Application files: FOUND\n'; else printf 'Application files: MISSING\n'; fi
  if [[ -f "$ENV_FILE" ]]; then printf 'Environment configuration: FOUND (values hidden)\n'; else printf 'Environment configuration: MISSING\n'; fi
  if [[ -f "$DATA_DIR/xray_reseller.db" ]]; then
    printf 'Database: FOUND\n'
    if command -v python3 >/dev/null 2>&1; then
      python3 - "$DATA_DIR/xray_reseller.db" <<'PY_STATUS'
import sqlite3, sys
try:
    db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True, timeout=5)
    result = db.execute("PRAGMA integrity_check").fetchone()[0]
    db.close()
    print("Database integrity:", result)
except Exception as exc:
    print("Database integrity: CHECK FAILED:", exc)
PY_STATUS
    fi
  else
    printf 'Database: MISSING\n'
  fi

  if command -v curl >/dev/null 2>&1 && systemctl is-active --quiet xray-reseller.service; then
    HEALTH="$(curl -fsS --max-time 5 http://127.0.0.1:8000/api/health 2>/dev/null || true)"
    if [[ -n "$HEALTH" ]]; then
      printf 'Application health: %s\n' "$HEALTH"
    else
      printf 'Application health: FAILED (127.0.0.1:8000/api/health)\n'
    fi
  else
    printf 'Application health: NOT CHECKED\n'
  fi

  if systemctl is-active --quiet nginx; then
    printf 'Nginx: ACTIVE\n'
  else
    printf 'Nginx: NOT ACTIVE\n'
  fi
  if command -v nginx >/dev/null 2>&1 && nginx -t 2>&1; then
    printf 'Nginx configuration: OK\n'
  else
    printf 'Nginx configuration: CHECK FAILED\n'
  fi
  if [[ -e /etc/nginx/sites-enabled/xray-reseller.conf ]]; then
    printf 'Reseller Nginx site: ENABLED\n'
  else
    printf 'Reseller Nginx site: NOT ENABLED\n'
  fi

  printf '\n'
}

prepare_download_tools() {
  if ! command -v curl >/dev/null 2>&1 || ! command -v unzip >/dev/null 2>&1; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    apt-get install -y ca-certificates curl unzip python3
  fi
  command -v python3 >/dev/null 2>&1 || {
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    apt-get install -y python3
  }
  command -v patch >/dev/null 2>&1 || {
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    apt-get install -y patch
  }
}
download_and_verify_package() {
  prepare_download_tools
  TMP_DIR="$(mktemp -d /tmp/xray-reseller-github-install.XXXXXX)"

  printf '\nPreparing Xray Reseller v1.2.2 from the verified release archive...\n'
  curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --proto '=https' --tlsv1.2 \
    "$BASE/$BASE_ZIP_NAME" -o "$TMP_DIR/$BASE_ZIP_NAME"
  curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --proto '=https' --tlsv1.2 \
    "$BASE/SHA256SUMS-v1.2.2.txt" -o "$TMP_DIR/SHA256SUMS-v1.2.2.txt"

  (
    cd "$TMP_DIR"
    grep -F "  $BASE_ZIP_NAME" SHA256SUMS-v1.2.2.txt >/dev/null || fail "Release archive checksum entry is missing."
    sha256sum --check SHA256SUMS-v1.2.2.txt || fail "Release archive SHA256 verification failed. Do not run this package."
  )

  unzip -tq "$TMP_DIR/$BASE_ZIP_NAME" || fail "Release ZIP archive is corrupted."
  unzip -q "$TMP_DIR/$BASE_ZIP_NAME" -d "$TMP_DIR/package"

  INSTALL_SCRIPT="$(find "$TMP_DIR/package" -mindepth 2 -maxdepth 3 -type f -name install.sh -print -quit)"
  [[ -n "$INSTALL_SCRIPT" ]] || fail "install.sh not found inside the release package."
  PACKAGE_DIR="$(dirname "$INSTALL_SCRIPT")"

  (
    cd "$PACKAGE_DIR"
    [[ -f SHA256SUMS.txt ]] || fail "Internal package checksum manifest is missing."
    sha256sum --check SHA256SUMS.txt || fail "Internal package integrity verification failed."
    grep -qx 'Xray Reseller 1.2.2' VERSION.txt || fail "Unexpected reseller package version."
  )

  [[ -f "$PACKAGE_DIR/payload/xray-reseller/backend/main.py" ]] || fail "Reseller backend is missing."
  [[ -f "$PACKAGE_DIR/database-templates/xray_reseller.db" ]] || fail "Empty SQLite database template is missing."
}
patch_vazirmatn_csp() {
  python3 - "$PACKAGE_DIR/install.sh" "$PACKAGE_DIR/upgrade.sh" <<'PY_FONT'
from pathlib import Path
import sys

install_path, upgrade_path = map(Path, sys.argv[1:])
old_csp = "style-src 'self' 'unsafe-inline'; img-src"
new_csp = "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src"

install_text = install_path.read_text(encoding="utf-8")
if old_csp in install_text:
    install_text = install_text.replace(old_csp, new_csp)
elif new_csp not in install_text:
    raise SystemExit("Unable to locate the installer Content-Security-Policy rule.")
install_path.write_text(install_text, encoding="utf-8")

upgrade_text = upgrade_path.read_text(encoding="utf-8")
old_mode = r'find "$APP_DIR" -type f -exec chmod 0644 {} \;'
new_mode = r'find "$APP_DIR" -path "$APP_DIR/.venv" -prune -o -type f -exec chmod 0644 {} \;'
if old_mode in upgrade_text:
    upgrade_text = upgrade_text.replace(old_mode, new_mode, 1)
elif new_mode not in upgrade_text:
    raise SystemExit("Unable to locate the upgrade file-permission rule.")

launcher_fix = '[[ ! -f "$APP_DIR/.venv/bin/uvicorn" ]] || chmod 0755 "$APP_DIR/.venv/bin/uvicorn"'
if launcher_fix not in upgrade_text:
    anchor = 'find "$APP_DIR" -type f -exec chmod 0644 {} \\;'
    if anchor not in upgrade_text:
        anchor = new_mode
    if anchor not in upgrade_text:
        raise SystemExit("Unable to locate the upgrade permission section.")
    upgrade_text = upgrade_text.replace(anchor, anchor + chr(10) + launcher_fix, 1)

upgrade_path.write_text(upgrade_text, encoding="utf-8")
PY_FONT
  # The CSP fix modifies package scripts, so refresh their inner checksums.
  python3 - "$PACKAGE_DIR/SHA256SUMS.txt" "$PACKAGE_DIR/install.sh" "$PACKAGE_DIR/upgrade.sh" <<'PY_MANIFEST'
from pathlib import Path
import hashlib
import re
import sys

manifest = Path(sys.argv[1])
content = manifest.read_text(encoding="utf-8")
for arg in sys.argv[2:]:
    path = Path(arg)
    name = "./" + path.name
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    pattern = rf"^[0-9a-f]{{64}}  {re.escape(name)}$"
    content, count = re.subn(pattern, f"{digest}  {name}", content, flags=re.MULTILINE)
    if count != 1:
        raise SystemExit(f"Expected exactly one checksum entry for {name}, found {count}.")
manifest.write_text(content, encoding="utf-8")
PY_MANIFEST
  bash -n "$PACKAGE_DIR/install.sh" || fail "Installer syntax validation failed."
  bash -n "$PACKAGE_DIR/upgrade.sh" || fail "Upgrade script syntax validation failed."
}


patch_managed_client_quota_sync() {
  local main_path="$PACKAGE_DIR/payload/xray-reseller/backend/main.py"
  [[ -f "$main_path" ]] || fail "Reseller backend main.py was not found for the quota synchronization patch."

  python3 - "$main_path" "$PACKAGE_DIR/SHA256SUMS.txt" "$PACKAGE_DIR" <<'PY_QUOTA_SYNC'
from pathlib import Path
import ast
import hashlib
import re
import sys

main_path = Path(sys.argv[1])
manifest_path = Path(sys.argv[2])
package_dir = Path(sys.argv[3])
source = main_path.read_text(encoding="utf-8")

old_sync = '''                status = "expired" if expiry and expiry <= int(datetime.now(timezone.utc).timestamp() * 1000) else "active"
                con.execute(
                    "UPDATE managed_clients SET used_bytes=?, remote_enabled=?, sub_id=?, expiry_time=?, status=?, updated_at=? WHERE id=?",
                    (used, int(enabled), sub_id, expiry, status, now_iso(), row["id"]),
                )
'''
new_sync = '''                status = "expired" if expiry and expiry <= int(datetime.now(timezone.utc).timestamp() * 1000) else "active"

                # X-UI/Senayi reports totalGB in bytes. Mirror a positive
                # remote cap into the reseller database so edits made in the
                # main panel are reflected in reseller quota and allocation.
                remote_total_bytes = int(item.get("totalGB") or 0)
                if remote_total_bytes > 0:
                    remote_quota_gb = (remote_total_bytes + GB - 1) // GB
                else:
                    # In X-UI, totalGB=0 means unlimited. The reseller's
                    # allocation model requires a finite reservation, so do
                    # not silently convert an unlimited remote client to a
                    # zero-cost client.
                    remote_quota_gb = int(row["quota_gb"])

                if remote_quota_gb != int(row["quota_gb"]):
                    _sync_logger.info(
                        "Synchronized remote quota for %s: %s GB -> %s GB",
                        row["email"], row["quota_gb"], remote_quota_gb
                    )

                con.execute(
                    "UPDATE managed_clients SET quota_gb=?, used_bytes=?, remote_enabled=?, sub_id=?, expiry_time=?, status=?, updated_at=? WHERE id=?",
                    (remote_quota_gb, used, int(enabled), sub_id, expiry, status, now_iso(), row["id"]),
                )
'''
if old_sync in source:
    source = source.replace(old_sync, new_sync, 1)
elif new_sync in source:
    pass
else:
    raise SystemExit("Expected managed-client synchronization block was not found; no backend changes were made.")

old_usage = '(row["id"], row["reseller_id"], today, used, row["quota_gb"])'
new_usage = '(row["id"], row["reseller_id"], today, used, remote_quota_gb)'
if old_usage in source:
    source = source.replace(old_usage, new_usage, 1)
elif new_usage not in source:
    raise SystemExit("Expected daily-usage quota tuple was not found; no backend changes were made.")

ast.parse(source, filename=str(main_path))
main_path.write_text(source, encoding="utf-8")

manifest = manifest_path.read_text(encoding="utf-8")
relative_name = "./" + main_path.relative_to(package_dir).as_posix()
digest = hashlib.sha256(main_path.read_bytes()).hexdigest()
pattern = rf"^[0-9a-f]{{64}}  {re.escape(relative_name)}$"
manifest, count = re.subn(pattern, f"{digest}  {relative_name}", manifest, flags=re.MULTILINE)
if count != 1:
    raise SystemExit(f"Expected exactly one checksum entry for {relative_name}, found {count}.")
manifest_path.write_text(manifest, encoding="utf-8")
PY_QUOTA_SYNC

  (
    cd "$PACKAGE_DIR"
    sha256sum --check SHA256SUMS.txt || fail "Package integrity verification failed after quota synchronization patch."
  )
  printf 'Main-panel totalGB synchronization patch applied and package integrity re-verified.\n'
}


patch_client_creation_options() {
  local patcher="$TMP_DIR/patch-client-options.py"
  local frontend_path="$PACKAGE_DIR/payload/xray-reseller/frontend/app.js"
  curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --proto '=https' --tlsv1.2 \
    "https://raw.githubusercontent.com/${OWNER}/${REPO}/${PATCH_CLIENT_OPTIONS_REF}/patch-client-options.py" -o "$patcher"
  python3 "$patcher" "$PACKAGE_DIR" || fail "Could not apply the client creation options patch."
}

patch_installed_nginx_csp() {
  [[ -f "$NGINX_SITE" ]] || {
    printf '\nNo reseller Nginx site was found; no Nginx font policy needed.\n'
    return 0
  }

  local backup_file
  backup_file="${NGINX_SITE}.bak-font-$(date -u +%Y%m%d-%H%M%S)"
  cp -a "$NGINX_SITE" "$backup_file"

  if ! python3 - "$NGINX_SITE" <<'PY_FONT_NGINX'
from pathlib import Path
import re
import sys

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
old = "style-src 'self' 'unsafe-inline'; img-src"
new = "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src"

if old in source:
    source = source.replace(old, new)
elif new not in source:
    raise SystemExit("The reseller Nginx Content-Security-Policy rule was not recognized.")

# Allow database restore uploads up to the API's 64 MiB limit. Apply the
# directive to each server block, including the TLS reverse-proxy server.
if "client_max_body_size" not in source:
    source, count = re.subn(
        r"(?m)^(\s*server\s*\{)\s*$",
        lambda match: match.group(1) + "\n    client_max_body_size 64m;",
        source,
    )
    if count < 1:
        raise SystemExit("Could not locate a reseller Nginx server block for the upload-size setting.")

path.write_text(source, encoding="utf-8")
PY_FONT_NGINX
  then
    cp -a "$backup_file" "$NGINX_SITE"
    fail "Could not safely update the reseller Nginx font policy. Original config restored."
  fi

  if nginx -t; then
    systemctl reload nginx
    printf '\nVazirmatn font policy applied to the reseller Nginx site.\n'
  else
    cp -a "$backup_file" "$NGINX_SITE"
    nginx -t >/dev/null 2>&1 || true
    fail "Nginx validation failed. Original site configuration restored."
  fi
}

make_install_prompts_english() {
  python3 - "$INSTALL_SCRIPT" <<'PY_ENGLISH'
from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
replacements = [
    ("هشدار: %s", "WARNING: %s"),
    ("خطا: %s", "ERROR: %s"),
    ("اسکریپت را با sudo اجرا کنید: sudo bash install.sh", "Run with sudo: sudo bash install.sh"),
    ("فایل‌های پنل نمایندگی در پوشه payload پیدا نشدند.", "Reseller panel files were not found in the payload directory."),
    ("قالب دیتابیس خام پیدا نشد: $DB_TEMPLATE", "Empty database template not found: $DB_TEMPLATE"),
    ("دیتابیس قبلی پیدا شد؛ این نصب‌کننده فقط برای نصب تازه است. برای حفظ اطلاعات از upgrade.sh استفاده کنید.", "An existing database was found. Install is for fresh installations only. Choose Update to preserve existing data."),
    ("سرویس Xray Reseller در حال اجراست؛ برای نصب مجدد از upgrade.sh استفاده کنید.", "The Xray Reseller service is already running. Choose Update instead of Install."),
    ("سیستم‌عامل قابل تشخیص نیست.", "Unable to detect the operating system."),
    ("این نصب‌کننده مخصوص Ubuntu است. سیستم فعلی: ${PRETTY_NAME:-unknown}", "This installer supports Ubuntu only. Current system: ${PRETTY_NAME:-unknown}"),
    ("Ubuntu 22.04 یا جدیدتر لازم است.", "Ubuntu 22.04 or newer is required."),
    ("نصب مستقل پنل نمایندگی", "Standalone reseller panel"),
    ("کامل شد.", "completed."),
    ("این بسته فقط Xray Reseller را نصب می‌کند. License API یا License Center نصب نمی‌شود.", "This package installs Xray Reseller."),
    ("دیتابیس جدید و خالی ساخته می‌شود؛ داده‌های ویندوز منتقل نمی‌شوند.", "A new, empty database will be created. Data from the Windows installation will not be imported."),
    ("دامنه پنل نمایندگی (مثلاً panel.example.com؛ برای نصب خصوصی خالی بگذارید): ", "Reseller panel domain (e.g. panel.example.com; leave blank for private installation): "),
    ("دامنه کامل معتبر وارد کنید.", "Enter a valid fully qualified domain name."),
    ("ایمیل برای گواهی HTTPS: ", "Email address for the HTTPS certificate: "),
    ("ایمیل معتبر لازم است.", "Enter a valid email address."),
    ("رکورد DNS دامنه باید به IP همین VPS اشاره کند و پورت‌های TCP 80 و 443 باز باشند.", "The domain DNS record must point to this VPS, and TCP ports 80 and 443 must be open."),
    ("آیا DNS و پورت‌های TCP 80 و HTTPS انتخابی در فایروال باز هستند؟ (yes/no): ", "Are DNS and the required TCP ports open in the firewall? (yes/no): "),
    ("ابتدا DNS و فایروال را آماده کنید و نصب را دوباره اجرا کنید.", "Configure DNS and the firewall, then run the installer again."),
    ("پورت HTTPS پیش‌فرض $HTTPS_PORT اشغال است؛ پورت آزاد دیگری وارد کنید: ", "Default HTTPS port $HTTPS_PORT is occupied. Enter another available port: "),
    ("پورت نامعتبر است.", "Invalid port number."),
    ("پورت HTTPS پنل نمایندگی:", "Reseller panel HTTPS port:"),
    ("۱) نصب پیش‌نیازهای پنل نمایندگی", "1) Installing reseller panel prerequisites"),
    ("۲) ایجاد کاربر سرویس و مسیر دیتابیس مستقل", "2) Creating the service account and dedicated database directory"),
    ("فایل دیتابیس از قبل وجود دارد؛ برای جلوگیری از بازنویسی متوقف شد.", "A database file already exists. Stopping to prevent overwriting it."),
    ("قالب دیتابیس خام معتبر نیست.", "The empty database template is invalid."),
    ("قالب دیتابیس باید بدون مدیر و بدون کاربر VPN باشد.", "The database template must not contain admin accounts or VPN users."),
    ("۳) نصب فایل‌های فقط پنل نمایندگی", "3) Installing reseller panel files"),
    ("۴) نصب وابستگی‌های Python", "4) Installing Python dependencies"),
    ("۵) ساخت توکن یک‌بارمصرف نصب و تنظیمات امن", "5) Creating the one-time setup token and secure configuration"),
    ("توکن راه‌اندازی قبلی نامعتبر است.", "The existing setup token is invalid."),
    ("۶) ساخت سرویس مستقل systemd", "6) Creating the systemd service"),
    ("۶) تنظیم Nginx و HTTPS فقط برای پنل نمایندگی", "6) Configuring Nginx and HTTPS for the reseller panel"),
    ("۷) اجرای سرویس پنل نمایندگی", "7) Starting the reseller panel service"),
    ("۸) بررسی سلامت", "8) Running health checks"),
    ("پنل نمایندگی اجرا نشد؛ گزارش: journalctl -u xray-reseller -n 100", "The reseller panel did not start. See: journalctl -u xray-reseller -n 100"),
    ("نصب مستقل پنل نمایندگی کامل شد.", "Standalone reseller panel installation completed."),
    ("دیتابیس خام:", "Database:"),
    ("سرویس:", "Service:"),
    ("گزارش:", "Logs:"),
    ("تنظیمات اتصال License API را بعداً داخل پنل از بخش لایسنس وارد کنید.", "Enter the License API connection details later in the panel under License."),
    ("آدرس پنل:", "Panel URL:"),
    ("پنل فقط روی 127.0.0.1:8000 گوش می‌دهد. از SSH Tunnel استفاده کنید:", "The panel is listening only on 127.0.0.1:8000. Use an SSH tunnel:"),
    ("سپس http://127.0.0.1:8000 را باز کنید.", "Then open http://127.0.0.1:8000."),
    ("هیچ License API یا License Center روی این سرور نصب نشد.", ""),
    ("گزارش نصب:", "Installation log:"),
    ("آدرس پایه License API [${API}]: ", "License API base URL [${API}]: "),
    ("آدرس License API باید HTTPS معتبر و بدون query/fragment باشد.", "License API address must use valid HTTPS and contain no query or fragment."),
    ("ابتدا License API را به نسخه 1.3.1 ارتقا دهید؛ این نسخه پنل به واسط مرکزی نیاز دارد.", "Upgrade the central License API to version 1.3.1 first; this reseller release requires the central broker."),
    ("کلید عمومی Ed25519 از License API قابل دریافت یا اعتبارسنجی نیست.", "The Ed25519 public key could not be retrieved or validated from the License API."),
    ("کلید عمومی License API خالی است.", "The License API public key is empty."),
    ("فهرست بررسی سلامت بسته پیدا نشد.", "Package integrity manifest was not found."),
    ("بررسی سلامت فایل‌های بسته ناموفق بود.", "Package file integrity verification failed."),
    ("نسخه بسته معتبر نیست.", "The package version is invalid."),
    ("بررسی نسخه License API مرکزی", "Checking central License API version"),
]
for old, new in replacements:
    source = source.replace(old, new)
if any("\u0600" <= char <= "\u06ff" for char in source):
    raise SystemExit("The installer still contains non-English text. Refusing to continue.")
path.write_text(source, encoding="utf-8")
PY_ENGLISH
  # The translation changes install.sh after the font patch; refresh its
  # embedded package checksum so install.sh's own integrity check still passes.
  python3 - "$PACKAGE_DIR/SHA256SUMS.txt" "$INSTALL_SCRIPT" <<'PY_TRANSLATED_MANIFEST'
from pathlib import Path
import hashlib
import re
import sys

manifest = Path(sys.argv[1])
install_script = Path(sys.argv[2])
content = manifest.read_text(encoding="utf-8")
digest = hashlib.sha256(install_script.read_bytes()).hexdigest()
pattern = r"^[0-9a-f]{64}  \./install\.sh$"
content, count = re.subn(pattern, f"{digest}  ./install.sh", content, flags=re.MULTILINE)
if count != 1:
    raise SystemExit(f"Expected exactly one ./install.sh checksum entry, found {count}.")
manifest.write_text(content, encoding="utf-8")
PY_TRANSLATED_MANIFEST
  bash -n "$INSTALL_SCRIPT" || fail "The translated installer failed Bash syntax validation. No installation was started."
}


patch_license_api_default() {
  python3 - "$INSTALL_SCRIPT" "$PACKAGE_DIR/SHA256SUMS.txt" <<'PY_LICENSE_API'
from pathlib import Path
import hashlib
import re
import sys

installer = Path(sys.argv[1])
manifest = Path(sys.argv[2])
source = installer.read_text(encoding="utf-8")
url = "https://license-api.jetgaam.ir:9443"
api_placeholder = chr(36) + "{API}"
markers = (
    "License API base URL [" + api_placeholder + "]:",
    "آدرس پایه License API [" + api_placeholder + "]:",
)

lines = source.splitlines(keepends=True)
matches = []
for index, line in enumerate(lines):
    if any(marker in line for marker in markers):
        if not re.search(r"\bread\b", line):
            raise SystemExit("Found the License API prompt, but it is not a standard read command.")
        variable_match = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*$", line.rstrip("\r\n"))
        if not variable_match:
            raise SystemExit("Could not identify the variable receiving the License API prompt.")
        matches.append((index, line[:len(line) - len(line.lstrip())], variable_match.group(1)))

if len(matches) != 1:
    raise SystemExit(
        "Expected exactly one License API base URL prompt, found " + str(len(matches)) +
        ". No installer changes were made."
    )

index, indent, input_variable = matches[0]
replacement = indent + 'API="' + url + '"\n'
if input_variable != "API":
    replacement += indent + input_variable + '="' + url + '"\n'
lines[index] = replacement
updated = "".join(lines)

if any(marker in updated for marker in markers):
    raise SystemExit("The License API prompt was not fully removed.")

installer.write_text(updated, encoding="utf-8")
content = manifest.read_text(encoding="utf-8")
digest = hashlib.sha256(installer.read_bytes()).hexdigest()
pattern = r"^[0-9a-f]{64}  \./install\.sh$"
content, count = re.subn(pattern, digest + "  ./install.sh", content, flags=re.MULTILINE)
if count != 1:
    raise SystemExit("Expected exactly one ./install.sh checksum entry, found " + str(count) + ".")
manifest.write_text(content, encoding="utf-8")
PY_LICENSE_API

  bash -n "$INSTALL_SCRIPT" || fail "License API default patch failed Bash syntax validation."
  printf '%s\n' 'License API base URL fixed; installer will not ask for it.'
}

patch_standalone_certbot() {
  python3 - "$INSTALL_SCRIPT" "$PACKAGE_DIR/SHA256SUMS.txt" <<'PY_STANDALONE'
from pathlib import Path
import hashlib
import re
import sys

installer = Path(sys.argv[1])
manifest = Path(sys.argv[2])
source = installer.read_text(encoding="utf-8")

old = '  /usr/local/bin/certbot certonly --webroot -w /var/www/certbot -d "$DOMAIN" --email "$LE_EMAIL" --agree-tos --non-interactive --keep-until-expiring'
new = r'''  # Standalone HTTP-01 is used because webroot validation failed even though
  # the challenge file was reachable through the local Nginx endpoint.
  # Nginx also proxies License Center/API, so warn and keep the outage brief.
  printf '\nWARNING: Nginx will be stopped briefly while the certificate is issued.\n'
  printf 'License Center and License API HTTPS access may pause briefly; X-UI on 443 is not affected.\n'
  systemctl stop nginx
  CERTBOT_STANDALONE_STATUS=0
  if /usr/local/bin/certbot certonly --standalone --preferred-challenges http --http-01-port 80 --pre-hook "systemctl stop nginx" --post-hook "systemctl start nginx" --cert-name "$DOMAIN" -d "$DOMAIN" --email "$LE_EMAIL" --agree-tos --non-interactive --keep-until-expiring; then
    CERTBOT_STANDALONE_STATUS=0
  else
    CERTBOT_STANDALONE_STATUS=$?
  fi

  # Always restore the shared reverse proxy before reporting a Certbot error.
  systemctl start nginx || die "Certificate request finished, but Nginx could not be restarted. Run: systemctl start nginx"
  if [[ "$CERTBOT_STANDALONE_STATUS" -ne 0 ]]; then
    die "Let's Encrypt certificate request failed. Nginx has been restarted. Check public DNS and inbound TCP port 80, then rerun the installer."
  fi
'''
if old in source:
    source = source.replace(old, new, 1)
elif "--standalone" not in source or "CERTBOT_STANDALONE_STATUS" not in source:
    raise SystemExit("Expected original webroot Certbot command was not found; refusing to patch.")

installer.write_text(source, encoding="utf-8")

content = manifest.read_text(encoding="utf-8")
digest = hashlib.sha256(installer.read_bytes()).hexdigest()
pattern = r"^[0-9a-f]{64}  \./install\.sh$"
content, count = re.subn(pattern, f"{digest}  ./install.sh", content, flags=re.MULTILINE)
if count != 1:
    raise SystemExit(f"Expected exactly one checksum entry for ./install.sh, found {count}.")
manifest.write_text(content, encoding="utf-8")
PY_STANDALONE

  bash -n "$INSTALL_SCRIPT" || fail "Standalone Certbot installer patch failed Bash syntax validation."

  (
    cd "$PACKAGE_DIR"
    sha256sum --check SHA256SUMS.txt || fail "Internal package checksum verification failed after standalone Certbot patch."
  )

  printf '\nStandalone Certbot mode enabled; Nginx restoration and renewal hooks are configured.\n'
}
show_menu
case "$ACTION" in
  install)
    download_and_verify_package
    patch_vazirmatn_csp
    patch_managed_client_quota_sync
    patch_client_creation_options
    make_install_prompts_english
    patch_license_api_default
    patch_standalone_certbot
    printf '\nVerified package SHA256:\n'
    sha256sum "$TMP_DIR/$BASE_ZIP_NAME"
    printf '\nA new empty SQLite database will be installed. Existing databases will never be overwritten.\n'
    printf 'Starting the installation wizard...\n\n'
    bash "$INSTALL_SCRIPT"
    patch_installed_nginx_csp
    ;;
  update)
    [[ -d "$APP_DIR" && -f "$DATA_DIR/xray_reseller.db" ]] || fail "No existing Xray Reseller installation was found. Choose Install for a fresh installation."
    download_and_verify_package
    patch_vazirmatn_csp
    patch_managed_client_quota_sync
    patch_client_creation_options
    [[ -f "$PACKAGE_DIR/upgrade.sh" ]] || fail "upgrade.sh not found inside the package."
    printf '\nVerified package SHA256:\n'
    sha256sum "$TMP_DIR/$BASE_ZIP_NAME"
    printf '\nStarting the safe update. Existing SQLite data and credentials will be backed up and preserved.\n\n'
    bash "$PACKAGE_DIR/upgrade.sh"
    patch_installed_nginx_csp
    ;;
  status)
    show_xray_reseller_status
    ;;
  uninstall)
    uninstall_xray_reseller
    ;;
esac
