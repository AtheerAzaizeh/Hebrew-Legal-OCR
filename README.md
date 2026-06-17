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

## Notes on the rewrite

This version replaces an earlier prototype that:
- cropped OCR detection boxes and read them per-box (produced garbage output);
- mean-pooled ColPali into a single vector (defeating its multi-vector design)
  and loaded it with `AutoModel` (the projection head never loaded);
- sampled during correction instead of decoding deterministically.

The new design is modular, deterministic where it should be, retrieves over the
corrected text, and — most importantly — can train and improve itself from
feedback.
