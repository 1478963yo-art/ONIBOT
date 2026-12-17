# omni-analyst

وكيل محادثة محلي مجاني ١٠٠٪: محلل بيانات لملفات CSV على Google Drive بأدوات ثابتة (بدون تنفيذ كود عشوائي)، مع حل برمجة صعبة، وتدريب أمن سيبراني تعليمي/CTF، وحل رياضيات المنهج المصري، وبحث ويب، وذاكرة محادثة مستمرة. يعمل على Ollama على سيرفرك — بلا حساب Mistral، بلا مفتاح API، بلا Docker إجباري، بلا أي دفع.

## المتطلبات المجانية

1. Python 3.12+ و [uv](https://docs.astral.sh/uv/getting-started/installation/):
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
2. [Ollama](https://ollama.com/download) على السيرفر + موديل:
   ```bash
   ollama pull qwen3:14b   # ~9GB، يحتاج 12GB+ RAM. لرام أقل: qwen3:8b أو qwen2.5:7b
   ollama serve            # عادة يعمل تلقائيًا كخدمة
   ```
3. Google Cloud مجاني لملفات Drive:
   - أنشئ مشروعًا في [Google Cloud Console](https://console.cloud.google.com) (مجاني).
   - فعّل **Google Drive API**.
   - أنشئ **OAuth client ID** من نوع **Desktop app** (شاشة موافقة OAuth: External + Test users = بريدك).
   - نزّل `credentials.json` وضعها في جذر المشروع.
4. لا شيء آخر.

## التشغيل خطوة بخطوة

```bash
cd omni-analyst
cp .env.example .env          # عدّل OMNI_MODEL لو استخدمت موديلًا آخر
uv sync                       # ينشئ .venv ويثبت كل المكتبات
uv run python chat.py         # أول تشغيل: نافذة متصفح لتسجيل دخول Google مرة واحدة → token.json
```

ثم تحدث معه طبيعيًا:

```
أنت> حمّل ملف sales_2024.csv من الدرايف ووصف لي الأعمدة
أنت> مجموع المبيعات لكل مدينة؟
أنت> صفي الصفوف اللي المبيعات فيها أكبر من 1000 واعتبرها هي الأساس
أنت> حل لي سؤال التفاضل ده (منهج ثانوية مصرية): ...
أنت> ابنيلي بوت تليجرام صغير واختبر الكود
```

- `/new` جلسة جديدة بذاكرة نظيفة، `/exit` خروج.
- الذاكرة محفوظة في `data/history.db` (SQLite): عند إعادة التشغيل يستأنف آخر ٣٠ رسالة تلقائيًا.
- ملفات الـ CSV تنزل إلى `data/downloads/`.

## البيئة (الـ sandbox)

`OMNI_SANDBOX` في `.env` يختار بيئة تنفيذ أوامر الوكيل:

| القيمة | ماذا تعني | Python داخلها؟ |
| --- | --- | --- |
| `bashkit` (افتراضي) | مفسر bash داخل العملية، بلا Docker، خفيف | ❌ لا |
| `docker` | حاوية Docker معزولة (يتطلب Docker و`uv add docker`) | ✅ نعم |
| `dangerous_local` | على جهازك مباشرة بلا عزل — يتطلب `ALLOW_DANGEROUS_LOCAL_HOST=1` ولا يُنصح به إلا للاختبار | ✅ نعم |

**ملاحظة صريحة**: في وضع `bashkit` (اختيارك) الـ sandbox يشغّل shell وملفات فقط بدون Python أو git. مهام بناء التطبيقات ستُكتب أجمل واختبر منطقيًا، لكن اختبار Python الفعلي داخل الجلسة يحتاج وضع `docker` أو `dangerous_local`.

## أدوات البيانات الثابتة (بدون كود عشوائي)

`list_drive_csv_files` · `load_csv_from_drive` · `loaded_file` · `describe_columns` · `filter_rows` · `group_aggregate` · `reset_view` — كلها pandas بعمليات محددة مسبقًا. الوكيل لا ينفذ أي كود مولّد على بياناتك، وكل رقم في إجابته يأتي من نتيجة أداة فعلية. الفلاتر والوحدات: `eq, ne, gt, ge, lt, le, contains, startswith, in, notna` والتجميع: `sum, mean, count, min, max, median`. الترميزات المدعومة تشمل UTF-8 وCP1256 (العربية).

## الاختبار بلا مليم

```bash
uv run python tests/test_data_tools.py
```

يبني CSV تجريبيًا بإجابات معروفة مسبقًا ويختبر كل أداة (وصف، فلترة، تجميع، ترميز عربي) محليًا بدون Ollama ولا Drive. سيناريو الاختبار اليدوي الكامل في `tests/MANUAL_TESTS.md`.

## التشغيل كخدمة على VPS

```ini
# /etc/systemd/system/omni-analyst.service
[Unit]
Description=omni-analyst agent
After=network-online.target ollama.service

[Service]
WorkingDirectory=/opt/omni-analyst
ExecStart=/opt/omni-analyst/.venv/bin/python chat.py
Restart=on-failure
User=YOUR_USER

[Install]
WantedBy=multi-user.target
```

للواجهة HTTP (لبوتات لاحقًا): لم تُضمَّن بعد — اطلبها وسأضيف FastAPI صغيرة بنفس الجلسات.

## حدود معروفة (بصراحة)

- جودة `qwen3:14b` أقل من الموديلات الضخمة في البرمجة المتقدمة جدًا والمسائل الصعبة جدًا — هذه المقايضة الثمنية للمجان.
- إن أعطى Ollama معرّفات استدعاء أدوات مكررة داخل الرد الواحد قد يظهر خطأ ID غير فريد من الـ SDK؛ حدث أوميّز لمستوى الرد يُحل غالبًا بموديل أحدث من Ollama.
- `ddgs` بحث مجاني قد يتغير شكله أحيانًا؛ لو فشل البحث حدّث الحزمة `uv sync -U ddgs`.
- حدود Drive API المجانية سخية جدًا للاستخدام الشخصي لكنها موجودة.
