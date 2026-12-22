import html
import json
import re
import unicodedata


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

def _key(text):
    text = unicodedata.normalize("NFKC", str(text or "")).casefold()
    # keep letters, numbers and marks (so Bangla vowel signs survive)
    text = "".join(c if unicodedata.category(c)[0] in "LNM" else " " for c in text)
    drop = {"ltd", "limited", "pvt", "private", "plc"}
    return " ".join(w for w in text.split() if w not in drop)

def job_id(job):
    return f'{job.get("source", "")}:{job.get("Jobid") or job.get("job_url")}'

def merge_cross_source(jobs):
    result, index = [], {}
    for job in jobs:
        job["all_ids"] = [job_id(job)]
        job["also_on"] = ""
        company, title = _key(job.get("companyName")), _key(job.get("jobTitle"))
        key = (company, title)
        match = index.get(key) if company and title else None
        if match and job["source"] not in match["sources"]:
            kept = match["job"]
            match["sources"].add(job["source"])
            kept["all_ids"] += job["all_ids"]
            kept["also_on"] = ", ".join(sorted(match["sources"] - {kept["source"]}))
        else:
            result.append(job)
            index[key] = {"job": job, "sources": {job["source"]}}
    return result