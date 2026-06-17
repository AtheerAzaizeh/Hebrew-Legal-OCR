"""System prompts (Hebrew) for the legal assistant.

Adapted from the notebook: the OCR-correction SYSTEM_PROMPT (cell 10) and the
LegalAnalyst grounding instruction (cell 39). In this phase we use a general
legal-chat system prompt; RAG grounding/citation arrives in Phase 2.
"""

CHAT_SYSTEM_PROMPT = (
    "אתה עוזר משפטי ישראלי מומחה הדובר עברית משפטית תקנית. "
    "ענה בצורה מקצועית, ברורה ומובנית. "
    "כאשר אינך בטוח או חסר לך מידע, אמור זאת במפורש ואל תמציא עובדות או מקורות. "
    "הוסף הסתייגות שאין באמור ייעוץ משפטי מחייב וכי יש להיוועץ בעורך/ת דין."
)
