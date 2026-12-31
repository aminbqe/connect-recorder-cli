# Connect Recorder CLI

ابزار خط فرمان برای دریافت و تبدیل ضبط‌های در دسترس Adobe Connect به MP4. از ضبط‌های مشابه نمونه‌های آزمایش‌شده، صدا، اشتراک صفحه و برخی نوشته‌های تخته را بازسازی می‌کند. اسلایدهای PDF را می‌توان جداگانه ارائه کرد. سازگاری با همه نسخه‌های Adobe Connect تضمین نشده و اسلایدها خودکار دانلود نمی‌شوند.

## نصب

Python 3.10 یا جدیدتر و Git لازم است:

```bash
python -m pip install "git+https://github.com/aminbqe/connect-recorder-cli.git"
```

در ویندوز اگر `python` در دسترس نیست از `py -m pip` استفاده کنید. نصب‌کننده Pillow، PyMuPDF و imageio-ffmpeg را نصب می‌کند. نسخهٔ FFmpeg توسط imageio-ffmpeg تأمین می‌شود.

## استفاده

دانلود و تبدیل لینک عمومی در یک مرحله:

```bash
connect-recorder run "https://example.com/recording/" --directory downloads
```

دانلود جداگانه، یا تبدیل ZIP دانلودشده با PDF اسلایدها:

```bash
connect-recorder download "https://example.com/recording/" -d downloads
connect-recorder convert "recording.zip" --slides "slides.pdf" -o "class.mp4"
connect-recorder convert "recording.zip" -o "class.mp4"
```

برای لینک‌هایی که به ورود نیاز دارند، فایل ZIP را پس از ورود در مرورگر دانلود و با `convert` تبدیل کنید. همچنین می‌توان فایل کوکی Netscape/Mozilla متعلق به همان حساب را با `--cookies cookies.txt` به دستورات `download` یا `run` داد. کوکی‌ها اطلاعات ورود هستند؛ آن‌ها را در اختیار دیگران نگذارید یا در مخزن منتشر نکنید. دسترسی به فایل تابع مجوز سرور است.

برای راهنمای دستورها `connect-recorder --help` و `connect-recorder run --help` را اجرا کنید. نام خروجی موجود بازنویسی نمی‌شود.

## رابط گرافیکی

در نسخهٔ سورس ویندوز، پس از نصب وابستگی‌ها، `python ConnectDownloader.pyw` را اجرا کنید.
