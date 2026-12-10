# قراردادهای API بین ماژول‌ها — PersianCut AI

> این سند قرارداد اجرایی تیم است. در صورت اختلاف، نسخه تأییدشده این سند و تصمیم‌های ثبت‌شده سرپرست فنی مرجع هستند.  
> وضعیت: نسخه اولیه برای MVP

## ۱. قواعد عمومی

- DTOها فقط داده قابل سریال‌سازی حمل می‌کنند؛ منطق و Widget داخل آن‌ها قرار نمی‌گیرد.
- شناسه‌ها UUID string هستند.
- زمان‌بندی تایم‌لاین integer frame/tick است؛ float فقط برای پارامترهایی مانند gain یا opacity مجاز است.
- همه خطاهای قابل انتظار با کد ثابت و پیام قابل نمایش گزارش می‌شوند.
- فیلدهای اجباری نباید با مقدار پیش‌فرض پنهان جایگزین شوند.
- هر DTO باید تست serialization و validation داشته باشد.
- نام‌های این سند، قرارداد مفهومی‌اند؛ سرپرست فنی پیش از ادغام، امضای نهایی کلاس‌ها و نوع‌ها را در کد تثبیت می‌کند.

## ۲. قرارداد Project / Timeline

### Project DTO

| فیلد | نوع | توضیح |
|---|---|---|
| id | str(UUID) | شناسه پایدار پروژه |
| schema_version | int | نسخه ساختار فایل |
| name | str | نام نمایشی |
| profile | ProjectProfile | مشخصات خروجی |
| timebase | Timebase | نرخ فریم/واحد زمان |
| media_assets | list[MediaAsset] | رسانه‌های واردشده |
| tracks | list[Track] | ترک‌ها |
| created_at | str(ISO-8601 UTC) | زمان ایجاد |
| updated_at | str(ISO-8601 UTC) | زمان آخرین تغییر |

### ProjectProfile

| فیلد | نوع | نمونه |
|---|---|---|
| width | int | 1920 |
| height | int | 1080 |
| frame_rate_num | int | 30 |
| frame_rate_den | int | 1 |
| video_codec | str | libx264 |
| video_preset | str | veryfast |
| video_crf | int | 20 |
| audio_codec | str | aac |
| audio_sample_rate | int | 48000 |
| audio_channels | int | 2 |
| pixel_format | str | yuv420p |

پروفایل اولیه پیشنهادی 1080p/30fps است؛ مقدار نهایی باید در UI قابل انتخاب باشد و از محدوده‌های معتبر عبور کند.

### MediaAsset

| فیلد | نوع | توضیح |
|---|---|---|
| id | UUID | شناسه داخلی |
| uri | str | مسیر یا URI |
| kind | enum | video/audio/image |
| duration_ticks | int یا null | مدت معتبر |
| frame_rate_num/den | int یا null | نرخ فریم منبع |
| width/height | int یا null | ابعاد |
| video_codec/audio_codec | str یا null | codec |
| availability | enum | online/missing/unsupported/unknown |

### Track و Clip

Track شامل `id`، `name`، `kind`، `order`، `muted`، `hidden`، `locked` و `clips` است.

Clip شامل `id`، `asset_id`، `start_frame`، `duration_frames`، `source_in_frame`، `enabled` و `effects` است.

قواعد اعتبارسنجی:
- همه frameها integer هستند.
- `duration_frames > 0`.
- `start_frame >= 0` و `source_in_frame >= 0`.
- `asset_id` باید به Asset موجود اشاره کند.
- `track.order` یکتا یا دارای سیاست tie-break قطعی باشد.
- clipهای غیرفعال در Render Plan وارد نمی‌شوند.
- Clipهای Track قفل‌شده قابل تغییر نیستند مگر Command صریح و مجاز باشد.

## ۳. قرارداد Application Commands

عملیات زیر باید از لایه Application قابل فراخوانی باشند:

| Command | ورودی ضروری | خروجی |
|---|---|---|
| CreateProject | نام و ProjectProfile | Project |
| ImportMedia | مسیرهای فایل | MediaAsset[] + هشدارها |
| AddClip | track_id, asset_id, start_frame, source_in_frame, duration_frames | Clip |
| MoveClip | clip_id, target_track_id, new_start_frame | Clip جدید |
| TrimClipStart | clip_id, new_source_in_frame, new_start_frame, new_duration_frames | Clip جدید |
| TrimClipEnd | clip_id, new_duration_frames | Clip جدید |
| SplitClip | clip_id, split_at_timeline_frame | دو Clip |
| RemoveClip | clip_id | نتیجه عملیات |
| SaveProject | project_id, destination | مسیر ذخیره |
| LoadProject | source | Project + هشدارهای relink |
| BuildRenderPlan | project snapshot, RenderProfile | RenderPlan |
| StartRender | RenderPlan, destination | TaskHandle |
| CancelTask | task_id | نتیجه درخواست لغو |

تمام عملیات ویرایش باید در یک مسیر واحد اعتبارسنجی شوند؛ UI نباید مستقیماً list/dict مدل را تغییر دهد.

## ۴. قرارداد MediaProbe Port

مسئولیت: دریافت مشخصات رسانه بدون وابستگی به UI.

ورودی:
- `ProbeRequest(uri, include_streams=True)`

خروجی:
- `MediaInfo(uri, format_name, duration, streams, size_bytes)`
- `StreamInfo(index, kind, codec, duration, width, height, frame_rate_num, frame_rate_den, sample_rate, channels, time_base)`

خطاها:
- MEDIA_NOT_FOUND
- MEDIA_PERMISSION_DENIED
- MEDIA_INVALID
- MEDIA_UNSUPPORTED
- PROBE_FAILED

Adapter واقعی در `app/engine/ffmpeg/` قرار می‌گیرد. تست‌های Domain باید از Fake استفاده کنند.

## ۵. قرارداد Render Port

### RenderRequest

- `plan`: RenderPlan معتبر
- `destination_temp`: مسیر فایل موقت
- `overwrite_policy`: never / confirmed
- `resource_profile`: balanced / fast / quality

### RenderPlan

- `plan_version`
- `project_id`
- `profile`
- `inputs[]`
- `video_layers[]`
- `audio_layers[]`
- `subtitle_layers[]`
- `duration_frames`
- `warnings[]`

RenderPlan باید مستقل از FFmpeg باشد. فیلترهای FFmpeg و argv جزئیات Adapter هستند و نباید در Project DTO ذخیره شوند.

### Render Events

- `TaskStarted(task_id, stage)`
- `TaskProgress(task_id, progress_or_null, stage, message)`
- `TaskWarning(task_id, code, message)`
- `TaskCompleted(task_id, output_info)`
- `TaskFailed(task_id, error_code, message, diagnostic_id)`
- `TaskCancelled(task_id)`

Progress در بازه 0..1 است؛ در صورت نامعلوم بودن null. UI درصد را صرفاً از مقدار معتبر محاسبه می‌کند.

## ۶. قرارداد Task / Cancellation

وضعیت‌های مجاز:

`queued -> running -> cancelling -> cancelled`

`queued -> running -> succeeded`

`queued -> running -> failed`

لغو پس از اتمام موفق، وضعیت موفق را به لغو تبدیل نمی‌کند. درخواست لغو تکراری باید idempotent باشد. Adapter مسئول توقف process فرزند و جلوگیری از process یتیم است.

## ۷. قرارداد AI Suggestions

AI فقط پیشنهاد می‌دهد. ساختار هر پیشنهاد:

- `id`
- `kind`: subtitle / highlight / meme / sfx / silence_cut
- `start_frame`
- `end_frame`
- `confidence`: 0..1 یا null
- `payload`: داده مخصوص نوع پیشنهاد
- `reason`
- `model_id`
- `warnings[]`

هیچ پیشنهاد AI بدون تأیید کاربر نباید Clip یا تغییر مخرب بسازد. زمان‌های پیشنهاد باید به Timebase پروژه تبدیل و اعتبارسنجی شوند.

## ۸. قرارداد Persistence

- فایل پروژه UTF-8 JSON است.
- ریشه فایل باید `schema_version` داشته باشد.
- ذخیره‌سازی اتمیک انجام شود.
- خطاهای خواندن/نوشتن با کدهای PROJECT_CORRUPT، PROJECT_VERSION_UNSUPPORTED، PROJECT_PERMISSION_DENIED و PROJECT_DISK_FULL گزارش شوند.
- Migration باید pure و قابل تست باشد؛ فایل اصلی تا پایان migration موفق دست‌نخورده بماند.

## ۹. قرارداد UI

UI فقط با Application Service ارتباط می‌گیرد و از این eventها مطلع می‌شود:
- ProjectChanged
- TimelineChanged
- MediaImported
- TaskUpdated
- ValidationReported
- RenderFinished

هیچ کلاس UI مجاز نیست:
- دستور FFmpeg را بسازد یا اجرا کند.
- فایل پروژه را مستقیماً با json بازنویسی کند.
- منطق trim/split را مستقل پیاده‌سازی کند.
- پردازش سنگین را روی thread اصلی Qt اجرا کند.

## ۱۰. Definition of Contract Complete

قرارداد زمانی آماده استفاده تیم است که:
1. نوع‌ها و enumها در کد تعریف شده باشند.
2. تست validation و serialization وجود داشته باشد.
3. Fake Adapter حداقل یک پیاده‌سازی داشته باشد.
4. توسعه‌دهندگان UI، Timeline و Engine روی نمونه داده مشترک توافق کرده باشند.
5. سرپرست فنی تغییرات را تأیید کرده باشد.

تا پیش از این مرحله، توسعه موازی فقط با DTOهای نمونه و Fake انجام شود؛ ایجاد APIهای موازی و ناسازگار ممنوع است.
