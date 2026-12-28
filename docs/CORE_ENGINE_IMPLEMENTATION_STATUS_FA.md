# وضعیت پیاده‌سازی هسته PersianCut AI

این سند بین قابلیت‌های موجود در کد و هدف‌های آینده تمایز می‌گذارد. وجود یک API در هسته به معنی اتصال آن به رابط گرافیکی نیست.

## پیاده‌سازی‌شده در شاخه‌های هسته

- مدل‌های مستقل از Qt برای Project، Profile، MediaAsset، Track و Clip.
- Timebase با نرخ فریم کسری و محاسبات دقیق Fraction.
- عملیات immutable پایه: افزودن، جابه‌جایی، برش انتهایی و Split کلیپ.
- اعتبارسنجی شناسه‌ها، زمان‌بندی، قفل ترک و محدوده منبع در مدل پروژه.
- کشف FFmpeg/FFprobe از PATH یا مسیر صریح.
- استخراج metadata رسانه با FFprobe و parsing ساختاریافته JSON.
- اجرای FFmpeg با argv و shell=False، دریافت log، گزارش progress و درخواست لغو.
- ذخیره و بازیابی مدل Project به JSON با نسخه فایل، محدودیت حجم، UTF-8 و جایگزینی اتمیک فایل.
- تاریخچه snapshot محدود برای Undo/Redo روی مدل immutable پروژه.
- تست‌های واحد برای مدل دامنه، parsing، persistence، history، RenderPlan و ساختار FilterGraph.
- تست integration اختیاری برای ساخت ویدیوی مصنوعی چندکلیپی با FFmpeg و اعتبارسنجی خروجی MKV با FFprobe؛ در صورت نبود ابزارها skip می‌شود.

## تکمیل‌شده در این شاخه

- تعریف DTOهای immutable و مستقل از FFmpeg برای RenderInput، RenderClip، RenderLayer و RenderPlan.
- تبدیل Project snapshot به RenderPlan قطعی و مرتب‌شده بر اساس ترتیب ترک و فریم شروع.
- حذف کلیپ‌های غیرفعال از برنامه رندر و محاسبه مدت خروجی بر اساس مرز آخرین کلیپ فعال.
- حفظ وضعیت hidden/muted ترک‌ها در RenderPlan تا Adapter بتواند آن را صریح اعمال کند.
- جلوگیری از خروجی ناقص در صورت وجود رسانه Missing یا Unsupported.
- گزارش هشدار برای رسانه‌هایی که وضعیت دسترسی آن‌ها هنوز بررسی نشده است.
- رد صریح ترک زیرنویس دارای کلیپ تا زمان پیاده‌سازی مدل واقعی Subtitle.
- پیاده‌سازی MVP از FFmpegFilterGraphBuilder برای ساخت filter_complex قطعی، ترکیب چند کلیپ ویدیویی، fan-out ورودی‌های تکراری، trim/offset/scale/pad/fps و میکس چند کلیپ صوتی با delay نمونه‌محور.
- رد fail-closed ورودی تصویر ثابت و layout صوتی غیر از mono/stereo تا زمان تکمیل orchestration و مدل رسانه.

## محدودیت‌های مهم فعلی

- FilterGraphBuilder اکنون به‌صورت Adapter مستقل وجود دارد، اما هنوز به FFmpegRunner، RenderJob یا دکمه Export متصل نشده است؛ اجرای واقعی همچنان مسئولیت Orchestrator آینده است.
- ProjectFileStore به دکمه‌های Open/Save رابط PySide6 متصل شده و وضعیت فعلی Timeline از طریق bridge مستقل از Qt به مدل دامنه تبدیل می‌شود.
- ProjectHistory آماده است، اما هنوز به فرمان‌های Undo/Redo رابط گرافیکی متصل نشده است.
- Timeline UI همچنان از مدل نمایشی ساده استفاده می‌کند؛ drag/trim/split و هماهنگی آن با مدل دامنه هنوز کامل نیست.
- دکمه Export در UI فعلی یک فایل ورودی را transcode می‌کند و timeline چندترکه را render نمی‌کند.
- Preview decoder/player و هماهنگی frame-accurate بین Preview و Export پیاده‌سازی نشده‌اند.

## هنوز پیاده‌سازی نشده

- تکمیل پشتیبانی Filter Graph برای تصویر ثابت، opacity، transition، playback-rate، gain مستقل کلیپ و استخراج صدای ویدیو.
- مدل جامع timestamp برای رسانه‌های VFR و تبدیل frame منبع به timestamp واقعی.
- RenderJob، مدیریت task lifecycle و مدیریت کامل process tree در Windows.
- تست integration واقعی روی سیستم هدف و ارزیابی مصرف RAM/CPU.
- اتصال Undo/Redo به فرمان‌های رابط و مدیریت dirty state.

## قاعده ادغام

این شاخه یک گام قابل بررسی در توسعه است، نه نسخه کامل تدوینگر. CI فقط کامپایل و تست‌های واحد خودکار را پوشش می‌دهد؛ اجرای FFmpeg واقعی، GUI، رندر، نصب‌کننده و عملکرد روی سیستم هدف نیازمند تست عملی هستند.
