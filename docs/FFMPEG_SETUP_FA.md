# نصب و راه‌اندازی FFmpeg در ویندوز

PersianCut AI از دو ابزار خط فرمان **FFmpeg** و **FFprobe** استفاده می‌کند. این ابزارها کتابخانه Python نیستند و باید جداگانه روی ویندوز نصب شوند. در این مرحله نیازی به نصب `ffmpeg-python` ندارید؛ ارتباط برنامه با اجرای امن subprocess و آرایه آرگومان‌ها انجام می‌شود.

## روش پیشنهادی برای Windows 10/11

1. از وب‌سایت رسمی FFmpeg وارد بخش دانلود شوید: https://ffmpeg.org/download.html
2. برای Windows یک build معتبر را از لینک‌های معرفی‌شده انتخاب کنید. یکی از گزینه‌های شناخته‌شده buildهای Windows در https://www.gyan.dev/ffmpeg/builds/ است.
3. نسخه **release essentials** را دریافت و از حالت فشرده خارج کنید.
4. پوشه‌ای مانند `D:\\Tools\\ffmpeg` بسازید و محتویات استخراج‌شده را آنجا قرار دهید؛ مسیر نهایی باید پوشه `bin` داشته باشد.
5. مسیر کامل پوشه `bin` را به متغیر محیطی کاربر `Path` اضافه کنید؛ برای نمونه `D:\\Tools\\ffmpeg\\bin`. لازم نیست فایل‌ها را در پوشه Windows کپی کنید.
6. تمام ترمینال‌ها و VS Code را ببندید و دوباره باز کنید.
7. در PowerShell اجرا کنید:

```powershell
ffmpeg -version
ffprobe -version
where.exe ffmpeg
where.exe ffprobe
```

هر دو فرمان version باید اطلاعات نسخه نشان دهند و هر دو مسیر باید به فایل‌های داخل پوشه bin اشاره کنند.

## نصب وابستگی‌های Python پروژه

در ریشه مخزن و PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

اگر PowerShell اجرای activation را مسدود کرد، فقط برای پنجره فعلی ترمینال از دستور زیر استفاده کنید و سپس activation را تکرار کنید:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## بررسی از داخل PersianCut AI

پس از دریافت شاخه توسعه، از ریشه پروژه اجرا کنید:

```powershell
python -c "from app.engine.ffmpeg import discover_ffmpeg, FFprobeAdapter; b=discover_ffmpeg(); print(b.ffmpeg_version); print(FFprobeAdapter(b).probe('PATH_TO_A_VIDEO.mp4'))"
```

به جای `PATH_TO_A_VIDEO.mp4` مسیر واقعی یک ویدیو را قرار دهید.

## نکات امنیتی و عیب‌یابی

- مسیر `bin` را به Path اضافه کنید؛ خود فایل exe را به Path اضافه نکنید.
- بعد از تغییر Path، ترمینال قدیمی متغیر جدید را نمی‌بیند.
- اگر `ffmpeg` پیدا شد ولی `ffprobe` نه، مطمئن شوید هر دو exe از یک build در یک پوشه bin هستند.
- از دانلود فایل exe از سایت‌های ناشناس خودداری کنید.
- برنامه برای اجرای FFmpeg از `shell=True` استفاده نمی‌کند؛ ورودی‌ها به‌صورت آرایه آرگومان ارسال می‌شوند.
- نصب FFmpeg به‌تنهایی به معنی آماده بودن رندر چندترکه نیست؛ Render Plan و Compositor در مراحل بعدی پیاده‌سازی می‌شوند.
