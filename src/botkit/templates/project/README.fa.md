<div dir="rtl">

# __project_name__

> __description__

[English](README.md) | **فارسی**

## امکانات

- اجرای ۲۴ ساعته با زمان‌بند داخلی و خاموش شدن امن
- ارسال اعلان به تلگرام یا بله، با مدیریت محدودیت ارسال
- بدون پیام تکراری: هر مورد در SQLite ثبت می‌شود
- تلاش مجدد خودکار هنگام قطعی شبکه و پشتیبانی از پروکسی
- تاریخ شمسی و اعداد فارسی در پیام‌ها
- ایمیج داکر با Health Check و لاگ ساختاریافته
- تست خودکار و CI در هر push

## راه‌اندازی سریع

</div>

```bash
git clone https://github.com/__github_user__/__project_name__.git
cd __project_name__
cp .env.example .env
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m __package_name__ --once
python -m __package_name__
```

<div dir="rtl">

### اجرا با داکر

</div>

```bash
cp .env.example .env
docker compose up -d
docker compose logs -f
```

<div dir="rtl">

## تنظیمات

همه تنظیمات از متغیرهای محیطی خوانده می‌شوند (فایل `.env.example` را ببینید).

| متغیر | پیش‌فرض | توضیح |
|---|---|---|
| `BOT_TELEGRAM_TOKEN` | خالی | توکن ربات از BotFather (خالی یعنی فقط لاگ) |
| `BOT_TELEGRAM_CHAT_ID` | خالی | شناسه چت یا کانال مقصد |
| `BOT_TELEGRAM_API_BASE` | `https://api.telegram.org` | برای بله: `https://tapi.bale.ai` |
| `BOT_INTERVAL_SECONDS` | `60` | فاصله بین هر بار اجرا (ثانیه) |
| `BOT_TIMEZONE` | `Asia/Tehran` | منطقه زمانی |
| `BOT_DB_PATH` | `data/bot.db` | مسیر پایگاه داده |
| `BOT_HTTP_PROXY` | ندارد | مثلاً `socks5://127.0.0.1:1080` |
| `LOG_LEVEL` | `INFO` | سطح لاگ |

## ساختار پروژه

- `src/__package_name__/__main__.py`: نقطه شروع و زمان‌بند
- `src/__package_name__/config.py`: تنظیمات
- `src/__package_name__/bot.py`: منطق اصلی (دریافت، حذف تکراری، اعلان)
- `tests/`: تست‌ها

## توسعه

- `make test` اجرای تست‌ها
- `make lint` بررسی کیفیت کد
- `make format` مرتب‌سازی خودکار کد

## مجوز

MIT

</div>
