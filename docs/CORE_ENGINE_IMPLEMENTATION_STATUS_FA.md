# وضعیت پیاده‌سازی هسته PersianCut AI

این سند تفاوت بین کد موجود و قابلیت‌های برنامه‌ریزی‌شده را روشن می‌کند.

## پیاده‌سازی‌شده در این شاخه

- مدل‌های مستقل از Qt برای Project، Profile، MediaAsset، Track و Clip.
- Timebase با نرخ فریم کسری و محاسبات دقیق Fraction.
- عملیات immutable پایه: افزودن، جابه‌جایی، برش انتهایی و Split کلیپ.
- اعتبارسنجی شناسه‌ها، زمان‌بندی، قفل ترک و محدوده منبع در مدل پروژه.
- کشف FFmpeg/FFprobe از PATH یا مسیر صریح.
- استخراج metadata رسانه با FFprobe و parsing ساختاریافته JSON.
- اجرای امن FFmpeg با argv، دریافت log، گزارش progress و درخواست لغو.
- تست‌های واحد اولیه برای مدل دامنه و parsing.

## هنوز پیاده‌سازی نشده

- ذخیره/بازیابی پروژه و migration نسخه schema.
- Undo/Redo و command history.
- مدل جامع timestamp برای رسانه‌های VFR و تبدیل frame منبع به timestamp واقعی.
- RenderPlan، ساخت filter graph و compositing چندترکه.
- Preview decoder/player و هماهنگی دقیق Preview/Export.
- مدیریت کامل process در Windows و تست integration واقعی روی سیستم هدف.
- تست واقعی با فایل‌های رسانه‌ای متنوع و ارزیابی مصرف RAM/CPU.

## قاعده ادغام

این شاخه یک پایه قابل بررسی برای توسعه است، نه نسخه کامل تدوینگر. قبل از merge باید تست CI اجرا شود، lint/type checking در صورت تصویب تنظیم شود و کد با ویندوز و FFmpeg نصب‌شده روی سیستم هدف آزمایش شود.
