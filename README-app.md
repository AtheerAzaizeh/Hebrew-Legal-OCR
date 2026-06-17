# المساعد القانوني العبري — تطبيق الويب (المراحل 0–2)

شريحة عمودية تعمل end-to-end: تسجيل دخول (JWT) → رفع مستند يُحفظ في قاعدة البيانات
والتخزين → **OCR/استخراج نص → تقطيع → تضمين في pgvector** → محادثة **RAG مع اقتباس المصادر**،
مع طبقتي تجريد (نموذج LLM + مزوّد تضمين) جاهزتين لربط DictaLM/e5 الحقيقيين.

> الـ notebook الأصلي (`ORC-He.ipynb`) يبقى كما هو؛ بقية منطقه (فهرسة قانون إسرائيل،
> التلخيص، الصياغة، الترجمة، تحويل الصيغ) سيُهاجَر في المراحل 3–7.

## البنية
- `backend/` — FastAPI + SQLAlchemy(async) + Alembic.
- `frontend/` — Next.js (App Router, RTL) بسيط: دخول/تسجيل، رفع، محادثة.
- `docker-compose.yml` — Postgres + pgvector + الـ backend للتطوير المحلي.

## تشغيل سريع عبر Docker (الأبسط)
```bash
docker compose up --build
# الـ API على http://localhost:8000  (التوثيق على /docs)
```
الأمر يشغّل الهجرات تلقائياً ثم يرفع الخادم.

## تشغيل الـ backend يدوياً
```bash
cd backend
cp .env.example .env                  # عدّل المتغيرات حسب الحاجة
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
# قاعدة بيانات محلية:
docker compose up -d db               # أو وجّه DATABASE_URL إلى Supabase
alembic upgrade head
uvicorn app.main:app --reload
```

### الاختبارات (تعمل على SQLite، دون Postgres)
```bash
cd backend
pip install -e ".[dev]"
pytest
```

## تشغيل الواجهة
```bash
cd frontend
cp .env.local.example .env.local      # NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
npm install
npm run dev                           # http://localhost:3000
```

## RAG، التضمين، وOCR (المرحلة 2)
- **المحادثة الافتراضية تستخدم RAG**: تسترجع مقاطع من مستندات المستخدم ببحث هجين
  (متجهات pgvector + مطابقة معجمية، دمج بـ RRF) وتُرفق المصادر في حقل `sources`.
  يمكن التعطيل بإرسال `"use_rag": false`، أو حصر البحث بمستندات محددة عبر `"document_ids"`.
- **التضمين الافتراضي `stub`** (تجزئة حتمية، بلا تنزيل نماذج) — مناسب للتطوير والاختبار.
  للإنتاج، فعّل النموذج الحقيقي: ثبّت الإضافات وغيّر الإعداد:
  ```bash
  pip install -e ".[ml]"          # sentence-transformers + torch + opencv + pytesseract + pymupdf
  # في .env:
  EMBED_PROVIDER=e5               # intfloat/multilingual-e5-base (768 أبعاد)
  ```
- **OCR للصور وPDF الممسوح**: يحتاج حزم النظام `tesseract-ocr` و`tesseract-ocr-heb`
  وإضافات `[ml]`. إن لم تتوفر، يبقى المستند بحالة `needs_ocr` دون تعطّل التطبيق.

## ربط DictaLM (عند توفّر GPU)
شغّل vLLM يخدم النموذج بواجهة OpenAI-compatible، ثم في `backend/.env`:
```
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=http://<gpu-host>:8001/v1
LLM_MODEL=dicta-il/dictalm2.0-instruct
```
لا يتغيّر أي كود — نفس مسار المحادثة يبدأ باستخدام النموذج الحقيقي.

## الاستضافة على Supabase
1. أنشئ مشروع Supabase، وفعّل امتداد `vector` (الهجرة تفعّله تلقائياً).
2. ضع رابط الاتصال في `DATABASE_URL` (بصيغة `postgresql+asyncpg://...`).
3. أنشئ bucket باسم `documents`، وضع `SUPABASE_URL` و`SUPABASE_SERVICE_KEY`.
4. `alembic upgrade head` ثم انشر الـ backend.

## نقاط النهاية
- `GET /health`
- `POST /auth/register` · `POST /auth/login` · `GET /auth/me`
- `POST /documents` · `GET /documents` · `GET /documents/{id}`
- `POST /conversations` · `GET /conversations`
- `GET /conversations/{id}/messages` · `POST /conversations/{id}/messages`

## خارج نطاق هذه المرحلة (مؤجَّل)
فهرسة قاعدة معرفة قانون إسرائيل (المرحلة 3)، التلخيص والمراجعة (4)، صياغة المستندات (5)،
الترجمة (6)، تحويل الصيغ (7)، وCelery/Redis لتوسيع المهام الثقيلة عند الحاجة.
