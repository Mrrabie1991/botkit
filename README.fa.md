<div dir="rtl">

# botkit

> جعبه‌ابزار کامل برای ساخت ربات‌های پایتونی آماده‌ی محیط واقعی، با پشتیبانی کامل از متن فارسی، تقویم شمسی و سرویس‌های ایرانی.

[English](README.md) | **فارسی**

## این پروژه چیست و چرا ساخته شده؟

تقریباً هر پروژه‌ی ربات (سیگنال معاملاتی، رزرو خودکار بلیط، اسکرپر، اعلان تلگرام، انتقال داده بین سیستم‌ها) به یک سری کار تکراری نیاز دارد: خواندن تنظیمات، لاگ امن، تلاش مجدد هنگام قطعی، محدودیت تعداد درخواست، زمان‌بند، و جایی برای به خاطر سپردن این‌که چه پیامی قبلاً ارسال شده.

`botkit` همه‌ی این‌ها را یک بار، تمیز و با تست کامل پیاده کرده تا در هر پروژه‌ی جدید فقط روی منطق اصلی کار کنیم. علاوه بر این، با یک دستور یک مخزن کامل و قابل تحویل به کارفرما می‌سازد.

## ماژول‌ها

| ماژول | کاربرد |
|---|---|
| `botkit.config` | خواندن فایل `.env`، تنظیمات تایپ‌دار و فایل‌های YAML/TOML/JSON با جای‌گذاری `${VAR}` |
| `botkit.logs` | لاگ رنگی یا JSON، فایل چرخشی، **پنهان‌سازی خودکار توکن و رمز** |
| `botkit.retry` | تلاش مجدد با فاصله‌ی افزایشی و محدودکننده‌ی نرخ (همگام و ناهمگام) |
| `botkit.http` | کلاینت HTTP با تلاش مجدد خودکار، پشتیبانی از `Retry-After`، پروکسی |
| `botkit.telegram` | ارسال پیام به **تلگرام و بله**، تقسیم پیام طولانی، مدیریت محدودیت ارسال، فایل، ارسال خطاها |
| `botkit.notify` | رابط مشترک اعلان‌ها (برای تست و ارسال هم‌زمان به چند کانال) |
| `botkit.scheduler` | زمان‌بند: هر چند ثانیه، ساعت مشخص روزانه، **بازه‌ی زمانی و روزهای هفته** (مثلاً ساعت کار بورس) |
| `botkit.jalali` | تقویم شمسی بدون وابستگی: تبدیل، خواندن، قالب‌بندی، محاسبه |
| `botkit.persian` | تبدیل اعداد فارسی/انگلیسی، یکسان‌سازی متن، نیم‌فاصله، خواندن عدد از متن، **عدد به حروف** |
| `botkit.validators` | اعتبارسنجی موبایل، کد ملی، شماره کارت، شبا و کد پستی |
| `botkit.storage` | پایگاه داده SQLite: ذخیره‌ی کلید/مقدار، **جلوگیری از پیام تکراری**، مهاجرت جدول‌ها |
| `botkit.health` | فایل ضربان برای Health Check داکر |
| `botkit new` | ساخت پروژه‌ی کامل با README دوزبانه، داکر، CI و تست |

## نصب

</div>

```bash
pip install "botkit @ git+https://github.com/Mrrabie1991/botkit.git@v0.1.0"
```

<div dir="rtl">

## ساخت یک ربات جدید با یک دستور

</div>

```bash
botkit new train-ticket-watcher -d "Watches train capacity and alerts on Telegram"
cd train-ticket-watcher
cp .env.example .env
pip install -e ".[dev]" && pytest
python -m train_ticket_watcher --once
docker compose up -d
```

<div dir="rtl">

پروژه‌ی ساخته‌شده شامل این موارد است:

- کد در پوشه‌ی `src/` با سه فایل اصلی: `__main__.py` (شروع و زمان‌بند)، `config.py` (تنظیمات)، `bot.py` (منطق اصلی)
- تست‌ها در `tests/` که بدون اینترنت اجرا می‌شوند
- `Dockerfile` سبک، اجرا با کاربر غیر root، Health Check و لاگ JSON
- `docker-compose.yml` با راه‌اندازی مجدد خودکار و نگه‌داری داده
- CI گیت‌هاب برای پایتون ۳.۱۰ تا ۳.۱۳
- `README.md` انگلیسی و `README.fa.md` فارسی
- `CLAUDE.md` قواعد پروژه برای دستیارهای هوش مصنوعی

با گزینه‌ی `--vendor` خود botkit هم داخل پروژه کپی می‌شود تا کارفرما یک مخزن مستقل و بدون وابستگی خارجی تحویل بگیرد.

## نمونه‌ی استفاده

</div>

```python
from botkit.config import EnvSettings, load_dotenv
from botkit.http import HttpClient
from botkit.telegram import TelegramNotifier
from botkit.scheduler import Scheduler
from botkit.storage import SQLiteStore

http = HttpClient(base_url="https://api.example.com", rate_limit=(5, 1))
tg = TelegramNotifier(token, chat_id)                       # تلگرام
bale = TelegramNotifier(token, chat_id, api_base="https://tapi.bale.ai")   # بله
db = SQLiteStore("data/bot.db")

def check():
    for item in http.get_json("/items"):
        if db.mark_seen("items", item["id"]):   # فقط بار اول True است
            tg.send(f"مورد جدید: {item['title']}")

sched = Scheduler(tz="Asia/Tehran")
sched.every(30, check)
sched.every(60, check, window=("09:00", "12:30"), days={5, 6, 0, 1, 2})  # شنبه تا چهارشنبه، ساعت بازار
sched.daily("08:00", send_report)
sched.run()
```

<div dir="rtl">

### فارسی و تاریخ شمسی

</div>

```python
from botkit.jalali import JalaliDate
from botkit.persian import normalize, parse_number, format_price, number_to_words
from botkit.validators import normalize_mobile, is_valid_national_id

JalaliDate.parse("۱۴۰۳/۰۱/۱۵").strftime("%A %-d %B %Y", persian_digits=True)
# 'چهارشنبه ۱۵ فروردین ۱۴۰۳'
JalaliDate(1403, 1, 1).to_gregorian()      # 2024-03-20

normalize("كتاب هاي علمي")              # 'کتاب‌های علمی'
parse_number("قیمت: ۱٬۲۵۰٫۵ تومان")     # 1250.5
format_price(1_250_000)                  # '۱٬۲۵۰٬۰۰۰ تومان'
number_to_words(1_250_000)               # 'یک میلیون و دویست و پنجاه هزار'
normalize_mobile("+98 912 123 4567")     # '09121234567'
is_valid_national_id("0084575948")       # True
```

<div dir="rtl">

## خط فرمان

</div>

```bash
botkit new NAME [-d DESCRIPTION] [--vendor]      # ساخت پروژه
botkit healthcheck --file data/heartbeat          # بررسی سلامت ربات
botkit jalali                                     # تاریخ امروز
botkit jalali 2024-03-20                          # تبدیل میلادی به شمسی
botkit jalali 1403/01/01                          # تبدیل شمسی به میلادی
```

<div dir="rtl">

## راهنمای گام‌به‌گام برای پروژه‌ی جدید فریلنسری

۱. **دریافت نیازمندی:** خواسته‌ی کارفرما را در سه بخش بنویسید: منبع داده (از کجا می‌خوانیم)، منطق (چه تصمیمی می‌گیریم) و خروجی (کجا اعلام یا ثبت می‌کنیم).

۲. **ساخت پروژه:** `botkit new نام-پروژه -d "توضیح کوتاه انگلیسی"` و در صورت نیاز به تحویل مستقل، گزینه‌ی `--vendor`.

۳. **پیاده‌سازی منطق:** فقط تابع `fetch()` و در صورت نیاز `notify()` در `bot.py` را عوض کنید. تنظیمات جدید را به `config.py`، فایل `.env.example` و هر دو README اضافه کنید.

۴. **تست:** برای هر رفتار جدید یک تست بنویسید. با `MemoryNotifier` و `httpx.MockTransport` همه‌چیز بدون اینترنت تست می‌شود.

۵. **اجرا:** ابتدا `python -m نام_پکیج --once` و سپس `docker compose up -d` روی سرور.

۶. **تحویل:** چک‌لیست تحویل در [docs/PROJECT_STANDARDS.md](docs/PROJECT_STANDARDS.md) را مرور کنید.

## نکات مهم برای پروژه‌های ایرانی

- **پروکسی:** اگر سرور داخل ایران است و به تلگرام دسترسی ندارد، از `BOT_HTTP_PROXY` استفاده کنید یا پیام‌رسان بله را جایگزین کنید (`BOT_TELEGRAM_API_BASE=https://tapi.bale.ai`).
- **منطقه‌ی زمانی:** همه‌ی زمان‌ها در پایگاه داده به UTC ذخیره و برای نمایش به وقت تهران و تاریخ شمسی تبدیل می‌شوند.
- **ورودی کاربر:** همیشه قبل از ذخیره یا مقایسه، متن را با `normalize` و اعداد را با `to_english_digits` یکسان کنید.
- **ریال و تومان:** از `rial_to_toman` و `format_price` استفاده کنید تا اشتباه واحد پیش نیاید.

## توسعه

</div>

```bash
make install     # نصب با ابزارهای توسعه
make check       # ruff + mypy + pytest
make demo        # ساخت یک پروژه‌ی نمونه و اجرای تست‌هایش
```

<div dir="rtl">

## مجوز

MIT

</div>
