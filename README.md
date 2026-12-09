# ORC-He — Self-Improving Hebrew Legal OCR & Retrieval

A modular pipeline that reads Hebrew legal documents, corrects the OCR output
with an instruction-tuned LLM, indexes them for semantic search, **and learns
from human feedback by fine-tuning the corrector on its own verified mistakes**.

## Pipeline

```
image → OCREngine (Tesseract heb + preprocessing)
      → LLMCorrector (DictaLM 2.0, deterministic, LoRA-fine-tunable)
      → TextEmbedder (multilingual-e5) → VectorStore (in-memory or Pinecone)
                                       ↘ FeedbackStore → CorrectorTrainer (LoRA SFT)
                                                       ↘ adapter hot-swap → re-evaluate (CER/WER)
```

## Status

| Part | State |
| --- | --- |
| OCR (preprocessing and Tesseract `heb`) | Tested on generated Hebrew legal text: CER 0% on a clean page, 4.9% on a degraded copy (lower resolution, 1.2° rotation, blur, noise, JPEG) |
| CER / WER evaluation | Tested with jiwer 3.1 and 4.0 |
| LLM corrector, LoRA training, retrieval, legal modules | Checked for syntax and undefined names; running them needs a GPU (for example Colab) and the model downloads |

The notebook is stored without outputs.

## How the self-improvement loop works

1. **Ingest** a document: OCR → correct → embed → index.
2. A human verifies/edits the correction; the `(raw_ocr → gold_text)` pair is
   stored in `feedback.jsonl`.
3. Once `retrain_threshold` new pairs accumulate, `CorrectorTrainer` fine-tunes
   **LoRA adapters** (the base 7B model stays frozen) on the prompt-masked pairs.
4. The new adapter is **hot-loaded** into the live corrector, and CER/WER are
   re-measured to confirm the model actually improved.

## Quick start

```bash
pip install -r requirements.txt
apt-get install -y tesseract-ocr tesseract-ocr-heb   # Hebrew OCR model
```

Open `ORC-He.ipynb` and run the cells top-to-bottom. Configuration lives in the
`Config` dataclass (cell 2):

- `use_pinecone=False` (default) uses a dependency-free in-memory vector store.
  Set `True` and export `PINECONE_API_KEY` to use Pinecone.
- `load_in_4bit=True` enables QLoRA-style 4-bit loading to fit on one GPU.
- `retrain_threshold`, LoRA hyperparameters, and training args are all tunable.

## Key API

```python
doc = pipeline.ingest("page.png", "case_001")     # OCR + correct + index
pipeline.search("שאלה משפטית", top_k=3)            # semantic retrieval
pipeline.record_feedback(doc.raw_text, gold_text)  # teach the model
pipeline.improve()                                 # fine-tune + hot-swap + eval
```

## Part II — Israeli legal knowledge & drafting

Cells 12–20 let the model learn Israeli law and draft documents:

- **Data collection** (`LegalCorpusCollector`) from open sources only —
  Hebrew Wikisource statutes (CC-BY-SA), `data.gov.il` open data, and
  HuggingFace datasets — via a `PoliteClient` that respects `robots.txt`,
  rate-limits, retries, and caches. Paywalled DBs (Nevo/Takdin) are **not**
  scraped; a `LicensedDBConnector` stub is provided for your own licensed feed.
- **Instruction dataset** (`InstructionDatasetBuilder`): turns the corpus into
  `(instruction → output)` pairs, including optional self-instruct legal Q&A and
  **legal-strategy / precedent analysis** examples.
- **Domain fine-tuning** (`LegalDomainTuner`): LoRA SFT on the legal
  instructions, reusing the Part I training engine; hot-swappable adapter.
- **Grounded generation**: `LegalAnalyst.answer` / `.analyze_strategy` and
  `LegalDrafter.draft` use RAG over the vector store so outputs cite real
  retrieved statutes/rulings instead of hallucinating.

> **Scope & ethics.** The "loophole" capability is implemented as statutory and
> precedent **analysis** (applicable arguments, ambiguities, how courts ruled),
> to assist licensed lawyers — not advice to act unlawfully. Verify all
> generated legal text with a qualified professional before any real use.

## Part III — Court rulings & evaluation

Cells 21–23 add real case law and a quality harness:

- **`IsraeliSupremeCourtVerdicts`** — pulls published verdicts from the Judicial
  Authority portal (`supremedecisions.court.gov.il`), extracts `.docx`/`.pdf`
  text, and feeds them into the corpus. Uses the polite client's cached POST +
  binary download. The portal's request schema is undocumented and may change —
  if you get no results, inspect the `Search` XHR in browser DevTools and adjust
  `_build_payload` / field names.
- **`LegalEvalHarness`** — evaluates Q&A and drafting:
  - Retrieval: Recall@k, MRR@k (vs. gold source ids).
  - Answer similarity: char-F1 (chrF-style, robust for Hebrew) + token-F1;
    optional ROUGE/BERTScore.
  - LLM-as-judge: 1–5 rubric for groundedness / relevance / completeness /
    legal accuracy.
  - Drafting: structural checks (required sections, numbered clauses, citations,
    length).
  - Supports **before/after** comparison to prove fine-tuning helped.

### Supporting corpus — Knesset proceedings

`KnessetCorpusConnector` (cell 24) pulls `HaifaCLGroup/KnessetCorpus` (~30M+
sentences of Israeli parliamentary proceedings, 1992–2024). This is **not** a
primary legal source (not statutes or rulings) — it complements them with
formal/legislative Hebrew for domain adaptation and **legislative-intent**
context that aids statutory interpretation. Configs: `protocols`,
`all_features_sentences`, `no_morph_all_features_sentences`.

## Part IV — More sources, legal embeddings & one-shot collection

Cells 25–28:

- **`LevMuchnikSupremeCourt`** — `LevMuchnik/SupremeCourtOfIsrael`, a ~751K-document
  2022 snapshot of Supreme Court verdicts/decisions (OpenRAIL). **This is the
  recommended bulk court source** — far more reliable than scraping the live
  site, which only adds post-2022 documents.
- **`LegalHeBERTEmbedder`** — optional domain embedder using `avichr/Legal-heBERT`
  (110M Hebrew legal BERT). Drop-in `TextEmbedder` replacement; also the right
  base to fine-tune a legal retriever/classifier. Default retriever stays
  multilingual-e5 (trained for search); see the trade-off note in the cell.
- **`CourtPDFCollector`** — downloads + extracts PDFs you collect from
  `supreme.court.gov.il` (post-2022 gap-filling), respecting robots.txt.
- **`build_full_corpus()` / `prepare_everything()`** — one call to run every
  connector, index the corpus for RAG, and build the instruction set. Gated by
  `RUN_PIPELINE` (set `True` in Colab to execute).

### On scraping `fullsearch.aspx`
It's a stateful ASP.NET WebForms search with no public API — brittle and
ToS-sensitive to scrape. **Use the LevMuchnik dataset for the bulk** (it already
holds ~751K court documents); use `CourtPDFCollector` only for newer documents.

### Other useful Hebrew corpora (NNLP-IL list)
`HeNLP/HeDC4` (Hebrew Common Crawl, Apache-2.0) is wired in as an optional
`build_full_corpus(limits={"hedc4": N})` source for general-domain Hebrew.

## Part V — Fine-tune Legal-heBERT into a legal retriever

Cells 29–32 turn `avichr/Legal-heBERT` (an MLM encoder) into a strong legal
bi-encoder with contrastive learning:

- **`build_retrieval_pairs`** — assembles `(query, passage)` positives from the
  instruction QA set, `(title → passage)` weak pairs, and optional
  LLM-generated queries (GenQ).
- **`LegalRetrieverTrainer`** — wraps the model as a `SentenceTransformer`
  (Transformer + mean Pooling) and trains with `MultipleNegativesRankingLoss`
  (in-batch negatives).
- **`make_ir_evaluator` / `compare_retrievers`** — `InformationRetrievalEvaluator`
  (Recall@k, MRR, nDCG) for before/after comparison.
- **`SentenceTransformerEmbedder`** — drop-in RAG embedder for the trained model.
- **`RUN_RETRIEVER_FT`** flag — set `True` in Colab to run the whole recipe:
  build pairs → baseline → train → re-evaluate → swap into RAG → re-index.

### Run order (Colab)

1. Part I cells (setup → pipeline).
2. `collector.run()` to build the corpus, then ingest/index documents.
3. `InstructionDatasetBuilder(...).build(use_self_instruct=True)`.
4. `legal_tuner.train(legal_instructions)` then `corrector.load_adapter(LEGAL_ADAPTER_DIR)`.
5. Use `analyst` / `drafter`.

## Notes on the rewrite

This version replaces an earlier prototype that:
- cropped OCR detection boxes and read them per-box (produced garbage output);
- mean-pooled ColPali into a single vector (defeating its multi-vector design)
  and loaded it with `AutoModel` (the projection head never loaded);
- sampled during correction instead of decoding deterministically.

The new design is modular, deterministic where it should be, retrieves over the
corrected text, and — most importantly — can train and improve itself from
feedback.
