"""Template context: the whole text pack (English + Tenglish + memes) as one JSON blob."""
import json

from .i18n import MEMES, TEXT


def i18n(request):
    payload = {"text": TEXT, "memes": MEMES}
    return {"i18n_json": json.dumps(payload, ensure_ascii=False)}
