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

برای ضبط‌هایی که به ورود نیاز دارند، دستور به‌صورت تعاملی نام کاربری و رمز عبور را می‌پرسد؛ رمز در صفحه نمایش داده یا در فایل ذخیره نمی‌شود. این روش فرم ورود مستقیم Adobe Connect روی همان سرور HTTPS را پشتیبانی می‌کند؛ ورود سازمانی جداگانه یا چندمرحله‌ای ممکن است نیازمند مرورگر باشد. در این حالت ZIP را از مرورگر دانلود و با `convert` تبدیل کنید، یا فایل کوکی Netscape/Mozilla را با `--cookies cookies.txt` بدهید. کوکی‌ها اطلاعات ورود هستند؛ آن‌ها را به اشتراک نگذارید.

برای راهنمای دستورها `connect-recorder --help` و `connect-recorder run --help` را اجرا کنید. نام خروجی موجود بازنویسی نمی‌شود.

## رابط گرافیکی

در نسخهٔ سورس ویندوز، پس از نصب وابستگی‌ها، `python ConnectDownloader.pyw` را اجرا کنید.
