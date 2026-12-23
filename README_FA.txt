Xray Reseller Ubuntu v1.1.0 — نصب‌کننده عمومی GitHub

این مخزن عمومی است؛ هر شخصی می‌تواند فایل ZIP و سورس داخل آن را دانلود کند. هیچ توکن مدیریتی، کلید خصوصی امضا، دیتابیس مشتریان، کلید خصوصی SSH، توکن راه‌اندازی یا بکاپ سرور را در مخزن قرار ندهید. توکن شخصی GitHub را نیز در دستور نصب وارد نکنید.

سیستم‌عامل پشتیبانی‌شده:
- Ubuntu 22.04 یا جدیدتر
- دیتابیس SQLite

## نصب و مدیریت

برای نصب و مدیریت از فایل install-from-github.sh در ریشه مخزن استفاده کنید. این فایل قبل از اجرا، SHA256 بسته را بررسی می‌کند و منوی زیر را نمایش می‌دهد:

1. Install — نصب تازه با دیتابیس SQLite خالی. دیتابیس موجود بازنویسی نمی‌شود.
2. Update — به‌روزرسانی نصب موجود. اسکریپت ارتقا بکاپ محافظت‌شده می‌سازد و دیتابیس SQLite، فایل secrets و اطلاعات SSH را حفظ می‌کند.
3. Uninstall — حذف برنامه Xray Reseller، سرویس systemd، تنظیمات Nginx مخصوص پنل و فایل تنظیمات محیطی. به‌صورت پیش‌فرض قبل از حذف، بکاپ محافظت‌شده گرفته می‌شود. حذف دائمی اطلاعات نیازمند تأیید جداگانه است.
4. Exit — خروج بدون ایجاد تغییر.

گزینه Uninstall بسته‌های مشترک سیستم، خود Nginx یا گواهی‌های Certbot را حذف نمی‌کند و هیچ تغییری در License API یا License Center مرکزی ایجاد نمی‌کند.

## دستور نصب یک‌دستوری

OWNER و REPO را با نام کاربری و نام مخزن GitHub خود جایگزین کنید:

curl -fsSL https://raw.githubusercontent.com/OWNER/REPO/main/install-from-github.sh -o /tmp/xray-reseller-install.sh && sudo bash /tmp/xray-reseller-install.sh OWNER REPO main

تمام سؤال‌های تعاملی نصب به زبان انگلیسی نمایش داده می‌شوند.
برای نصب خصوصی، در سؤال دامنه پنل چیزی وارد نکنید؛ پنل فقط روی localhost در دسترس خواهد بود و باید از SSH Tunnel استفاده کنید.
برای پنل HTTPS عمومی، دامنه باید به همین VPS اشاره کند و پورت‌های موردنیاز در فایروال باز باشند.

## فایل‌های مخزن
- xray-reseller-ubuntu-v1.1.0.zip — برنامه و نصب‌کننده Ubuntu.
- SHA256SUMS.txt — هش SHA-256 بسته.
- install-from-github.sh — نصب‌کننده بررسی‌شده و منوی مدیریت.

اتصال License API از داخل پنل نمایندگی تنظیم می‌شود. این بسته Xray Reseller را نصب می‌کند و License API یا License Center را نصب نمی‌کند.

License: Proprietary software. All rights reserved. Do not redistribute without permission.
