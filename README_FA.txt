Xray Reseller Ubuntu v1.1.0 — GitHub one-command installer

این بسته برای نصب تازه است و یک دیتابیس SQLite خام و بدون حساب مدیر، نماینده یا کاربر VPN ایجاد می‌کند.

فایل‌های موجود در مخزن GitHub:
- install-from-github.sh: نصب‌کننده یک‌دستوری که بسته نسخه‌دار را از همین مخزن دانلود و SHA256 آن را بررسی می‌کند.
- xray-reseller-ubuntu-v1.1.0.zip: سورس و نصب‌کننده کامل Ubuntu.
- SHA256SUMS.txt: checksum بسته نصب.

نصب از مخزن عمومی GitHub:

curl -fsSL https://raw.githubusercontent.com/OWNER/REPO/main/install-from-github.sh -o /tmp/xray-reseller-install.sh && sudo bash /tmp/xray-reseller-install.sh OWNER REPO main

OWNER و REPO را با نام کاربری و نام مخزن خود در GitHub جایگزین کنید.

مهم درباره عمومی/خصوصی بودن مخزن:
این روش یک‌دستوری بدون ورود به GitHub فقط با مخزن Public کار می‌کند. در این حالت سورس کامل برنامه داخل فایل ZIP برای همه قابل دانلود خواهد بود. اگر نمی‌خواهید سورس عمومی باشد، مخزن را Public نکنید و برای توزیع مشتریان باید یک روش دانلود خصوصی با توکن کوتاه‌عمر/مجوز لایسنس طراحی شود. هرگز Personal Access Token خودتان را داخل دستور نصب یا فایل‌های مخزن قرار ندهید.

نصب‌کننده:
1. فقط Ubuntu 22.04 یا جدیدتر را می‌پذیرد.
2. دامنه پنل را می‌پرسد. برای HTTPS، DNS دامنه باید به همین VPS اشاره کند.
3. ایمیل Let's Encrypt را می‌پرسد.
4. اگر پورت 443 اشغال باشد، پورت 9444 را انتخاب می‌کند؛ در صورت اشغال آن، پورت آزاد دیگری می‌پرسد.
5. قبل از نصب، وجود دیتابیس قبلی را بررسی می‌کند و آن را بازنویسی نمی‌کند.
6. دیتابیس خام از payload/database/xray_reseller.empty.db کپی می‌شود.
7. توکن یک‌بارمصرف ساخت اولین مدیر در /root/xray-reseller-setup-token.txt ایجاد می‌شود.
8. License API ثابت برنامه: https://license-api.jetgaam.ir:9443

دیتابیس خام:
- users: صفر رکورد
- sessions: صفر رکورد
- managed_clients: صفر رکورد
- audit_log: صفر رکورد
- auth_throttle: صفر رکورد
- usage_daily: صفر رکورد
- qos_inbound_limits: صفر رکورد
- فقط تنظیم اولیه quota_pool_gb=10000 موجود است.

دستور نصب را فقط روی VPS تازه اجرا کنید. این اسکریپت برای ارتقای نصب موجود نیست.
برای ارتقای نصب موجود، بسته کامل را دانلود کرده و upgrade.sh را اجرا کنید؛ پیش از آن حتماً بکاپ بگیرید.

دستور بررسی سرویس:
sudo systemctl status xray-reseller --no-pager

دستور مشاهده توکن راه‌اندازی اولیه:
sudo cat /root/xray-reseller-setup-token.txt
توکن را عمومی نکنید و در GitHub قرار ندهید.

License: Proprietary software. All rights reserved. Do not redistribute without permission.
