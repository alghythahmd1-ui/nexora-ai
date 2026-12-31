# NEXORA AI

وكيل ذكاء اصطناعي عربي: تطبيق Flutter + خادم FastAPI + لوحة إدارة للمالك.
الموديل مجاني (Gemini free tier) والبحث على الإنترنت بدون أي مفتاح.

```
nexora-ai/
├── lib/                     تطبيق Flutter (شات + إعدادات + اختبار اتصال)
├── android/                 مشروع أندرويد
├── backend/
│   ├── main.py              الـAPI: الوكيل + لوحة الإدارة
│   ├── agent.py             المخطط + حلقة الأدوات + الموديل
│   ├── tools.py             13 أداة + نظام الحساسية
│   ├── permissions.py       موافقة المالك على الإجراءات الحساسة
│   ├── search.py            بحث بدون مفتاح + قراءة صفحة
│   ├── memory.py            ذاكرة JSON (محادثات، مهام، ملاحظات، أخطاء)
│   ├── admin.py             لوحة الإدارة (صفحة واحدة)
│   ├── config.py            الإعدادات من متغيرات البيئة
│   └── tests/               اختبارات
├── api/index.py             نقطة دخول Vercel
├── tools/check_apk.py       فحص الـAPK قبل النشر
├── .github/workflows/       بناء APK + اختبارات الخادم
└── PHASES_AR.md             خطة المراحل
```

## تشغيل الخادم

```bash
pip install -r backend/requirements.txt
export NEXORA_ADMIN_KEY="اختر-مفتاح-طويل"
uvicorn backend.main:app --reload --port 8000
```

- لوحة الإدارة: `/admin` — محتاجة `NEXORA_ADMIN_KEY`.
- فحص الصحة: `/health`.
- الأدوات: `/api/agent/tools`.

## الإعدادات (متغيرات بيئة)

| الاسم | إلزامي | الوظيفة |
|---|---|---|
| `NEXORA_ADMIN_KEY` | نعم للوحة الإدارة | مفتاح المالك |
| `GEMINI_API_KEY` | لا | مفتاح Gemini المجاني؛ من غيره الخادم يشتغل بالوضع التجريبي |
| `GEMINI_MODEL` | لا | اسم الموديل؛ لو فاضي بيتختار تلقائيًا من المتاح |
| `NEXORA_OWNER_TELEGRAM_ID` | لا | آي دي المالك |
| `RATE_LIMIT_PER_MINUTE` | لا | حد الطلبات (افتراضي 60) |

## الأدوات

غير حساسة: `calculator`, `current_time`, `web_search`, `fetch_page`, `list_workspace`,
`read_workspace_file`, `save_note`, `list_tasks`.

حساسة (لازم موافقة المالك): `write_workspace_file`, `delete_workspace_file`,
`create_project`, `telegram_bot_project`, `propose_deploy`.

## البحث بدون مفتاح

مزوّدي البحث الكبار (DuckDuckGo HTML و Bing) بيردّوا صفحات حماية على سيرفرات الاستضافة،
فالمزوّدين المستخدمين هنا: DuckDuckGo Instant Answer وWikipedia (ar/en) وStackExchange API.
كلهم مجانيين بدون مفتاح وبيرجّعوا روابط حقيقية، والنتائج بتترتب حسب صلة الكلمات بالطلب.

## التطبيق

```bash
flutter pub get
flutter analyze
flutter test
flutter build apk --release --dart-define=API_BASE_URL=https://your-server
```

من جوه التطبيق: ⚙️ لتحديد عنوان الخادم واختبار الاتصال.

## البناء والنشر

- `.github/workflows/android.yml`: يبني APK (universal + لكل معمارية)، يوقّعه بمفتاح release
  من GitHub Secrets، يتحقق بـ`apksigner`، يفحص المحاذاة 16 كيلوبايت، وينشر الروابط.
- `.github/workflows/backend.yml`: يشغّل اختبارات الخادم ثم يشغّله فعليًا ويضربه بطلبات HTTP.

روابط الـAPK الثابتة:
`https://github.com/<owner>/nexora-ai/releases/download/apk-latest/nexora-ai-arm64.apk`

## ملاحظات

- مفيش أي خدمة مدفوعة ولا مفتاح مدفوع.
- الـAPK موقّع بمفتاح release؛ الباسورد في GitHub Secrets وفي خزنة Instinct.
- الخطة الكاملة في `PHASES_AR.md`.
