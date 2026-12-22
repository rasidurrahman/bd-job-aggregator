import html
import json
import re


def clean_text(value):
    """Decode HTML entities and remove HTML tags while retaining readable text."""
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)

    value = html.unescape(str(value))
    value = re.sub(r"(?is)<\s*br\s*/?\s*>", " ", value)
    value = re.sub(r"(?is)</\s*(li|p|div|ul|ol|h[1-6])\s*>", " ", value)
    value = re.sub(r"(?is)<[^>]*>", " ", value)
    value = re.sub(r"(?is)\\u003c|&lt;", "<", value)
    value = re.sub(r"(?is)\\u003e|&gt;", ">", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()
