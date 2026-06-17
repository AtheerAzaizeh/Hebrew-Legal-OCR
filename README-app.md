# المساعد القانوني العبري — تطبيق الويب (المراحل 0–6)

شريحة عمودية تعمل end-to-end: تسجيل دخول (JWT) → رفع مستند يُحفظ في قاعدة البيانات
والتخزين → **OCR/استخراج نص → تقطيع → تضمين في pgvector** → محادثة **RAG مع اقتباس المصادر**،
مع طبقتي تجريد (نموذج LLM + مزوّد تضمين) جاهزتين لربط DictaLM/e5 الحقيقيين.

> الـ notebook الأصلي (`ORC-He.ipynb`) يبقى كما هو؛ يتبقّى تحويل الصيغ (المرحلة 7).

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

## قاعدة معرفة قانون إسرائيل (المرحلة 3)
فهرسة مصادر القانون في `legal_corpus` + `legal_corpus_chunks` (pgvector)، ودمجها في الاسترجاع.
شغّل من مجلد `backend/`:
```bash
python -m ingestion.load_corpus --source seed                 # بذرة مدمجة (بلا شبكة)
python -m ingestion.load_corpus --source wikisource --max-docs 100   # قوانين Wikisource (عام)
python -m ingestion.load_corpus --source levmuchnik --max-docs 2000 --hf-token hf_xxx  # أحكام المحكمة العليا (ثقيل، يحتاج [ml] + توكن)
```
في المحادثة، تحكّم بالاسترجاع عبر حقول `POST /conversations/{id}/messages`:
- `scope`: `documents` (ملفاتك) / `law` (قاعدة القانون) / `both` (الافتراضي).
- `mode`: `qa` (إجابة مستندة) / `analyze` (تحليل قانوني عميق + ثغرات تفسيرية).
- `use_rag`: تعطيل الاسترجاع، و`document_ids` لحصر مستندات بعينها.

## التلخيص والمراجعة والصياغة (المرحلتان 4 و5)
- **تلخيص ومراجعة مستند** (هرمي map-reduce): `POST /documents/{id}/summarize` يُرجع
  `{summary, key_points, risks}` ويُخزّنه (idempotent)؛ `GET /documents/{id}/summary` لجلبه.
  يتطلب أن يكون المستند بحالة `ready`.
- **صياغة مستند قانوني**: `POST /drafts` بـ `{doc_type, title?, parties?, facts?, instructions?}`
  يُنشئ طيوطة عبرية مهيكلة، مستندة إلى قانون قاعدة المعرفة (RAG) مع وسم `[שדה חסר]` للحقول الناقصة.
  `GET /drafts` و`GET /drafts/{id}` للقائمة والجلب.

## الترجمة القانونية (المرحلة 6)
ترجمة بين العبرية/العربية/الإنجليزية لنص حر أو لمستند مرفوع:
`POST /translate` بـ `{text أو document_id, source_lang, target_lang}` (لغات: he/ar/en).
يُخزَّن الناتج (`GET /translate`, `GET /translate/{id}`). مزوّد افتراضي `stub`؛
للإنتاج فعّل NLLB-200:
```bash
pip install -e ".[ml]"
# في .env:
TRANSLATE_PROVIDER=nllb        # facebook/nllb-200-distilled-600M
```
يوجد قاموس مصطلحات قانونية قابل للتوسعة (`translation/glossary.py`) يُطبَّق بعد الترجمة لاتساق المصطلحات.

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
- `POST /documents/{id}/summarize` · `GET /documents/{id}/summary`
- `POST /drafts` · `GET /drafts` · `GET /drafts/{id}`
- `POST /translate` · `GET /translate` · `GET /translate/{id}`

## خارج نطاق هذه المرحلة (مؤجَّل)
تحويل الصيغ صورة↔Word↔PDF (المرحلة 7)، وCelery/Redis لتوسيع المهام الثقيلة عند الحاجة.
