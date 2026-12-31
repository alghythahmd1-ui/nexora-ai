# NEXORA AI

تطبيق Flutter + خادم FastAPI. التطبيق شات عربي (RTL) بيبعت الرسالة للخادم، والخادم بيرد
عن طريق أداة محلية أو موديل Gemini المجاني لو فيه مفتاح.

```
nexora-ai/
├── lib/                 تطبيق Flutter
│   ├── main.dart        الواجهة (الشات + الإعدادات + اختبار الاتصال)
│   └── src/nexora_api.dart   عميل الـAPI (Dart خالص، قابل للاختبار)
├── test/                اختبارات Flutter (بدون شبكة)
├── android/             مشروع أندرويد (Gradle + Manifest + الأيقونة)
├── backend/             خادم FastAPI
│   ├── main.py          الـAPI: /health و /api/agent/run
│   ├── agent.py         منطق الرد: أدوات محلية + Gemini اختياري
│   ├── requirements.txt
│   ├── Dockerfile
│   └── tests/test_api.py
└── .github/workflows/   بناء APK + اختبارات الخادم
```

## تشغيل الخادم محليًا

```bash
cd nexora-ai
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```

اختبار سريع:

```bash
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/api/agent/run \
  -H 'Content-Type: application/json' \
  -d '{"message":"12*8+4","history":[]}'
```

الوضعين:

- `demo` — من غير أي مفتاح: حساب، وقت، وتعريف بالنفس. مجاني بالكامل.
- `ai` — بضفت `GEMINI_API_KEY` (مجاني من Google AI Studio، من غير كارت) في متغيرات البيئة.

## بناء التطبيق

```bash
flutter pub get
flutter analyze
flutter test
flutter build apk --release --dart-define=API_BASE_URL=https://your-server
```

لو مكتبتش `API_BASE_URL`، التطبيق بيبدأ بـ `http://10.0.2.2:8000` (عنوان المحاكي)،
وتقدر تغيّر العنوان من ⚙️ جوه التطبيق، والاختيار بيتحفظ على الجهاز.

## GitHub Actions

- `.github/workflows/android.yml` — يبني APK على كل push لـ`main`، ويرفعه كـartifact
  وكـRelease باسم `apk-latest`، فالرابط بيبقى ثابت:
  `https://github.com/<owner>/<repo>/releases/download/apk-latest/nexora-ai.apk`
- `.github/workflows/backend.yml` — يشغّل اختبارات الخادم، وبعدها يشغّل الخادم فعليًا
  ويضربه بطلبين HTTP حقيقيين.

## ملاحظات

- مفيش أي خدمة مدفوعة ولا مفتاح مدفوع في المشروع.
- بناء الـAPK موقّع بمفتاح الـdebug عشان يتسطّب على طول. قبل النشر على Google Play
  لازم keystore حقيقي (`key.properties` مستثنى في `.gitignore`).
- إصدار Flutter مثبّت على `3.41.0` في الـworkflow عن قصد: ملفات Gradle اللي جاية من
  المشروع الأصلي (Groovy + `kotlin-android`) متوافقة معه. الترقية لـ3.50 بتحتاج
  ترحيل لـAGP 9 (شيل `kotlin-android` وتحويل `kotlinOptions`).
