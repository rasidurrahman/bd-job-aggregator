"""Keyword-based job relevance scoring.

Edit the text files in the keywords/ folder to customize matching.
Each non-empty line is treated as one keyword or phrase.
"""
from pathlib import Path
from utils import clean_text


def load_keywords(folder, filename):
    path = folder / filename
    if not path.exists():
        return []
    return [
        line.strip().lower()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def score_job(job, keyword_folder):
    education_keywords = load_keywords(keyword_folder, "education.txt")
    role_keywords = load_keywords(keyword_folder, "business_roles.txt")
    skill_keywords = load_keywords(keyword_folder, "relevant_skills.txt")
    low_keywords = load_keywords(keyword_folder, "low_relevance_roles.txt")

    title = clean_text(job.get("jobTitle")).lower()
    education = clean_text(job.get("eduRec")).lower()
    description = " ".join(
        clean_text(job.get(key)) for key in ("jobDescription", "jobContext")
    ).lower()

    score = 0
    reasons = []

    education_hits = [word for word in education_keywords if word in education]
    if education_hits:
        score += 45
        reasons.append("Matching education requirement")

    role_hits = [word for word in role_keywords if word in title]
    if role_hits:
        score += min(35, 12 + 5 * len(set(role_hits)))
        reasons.append("Matching job role")

    skill_hits = [word for word in skill_keywords if word in description]
    if skill_hits:
        score += min(20, 4 * len(set(skill_hits)))
        reasons.append("Relevant skills/functions mentioned")

    if any(term in education for term in (
        "any discipline", "any subject", "any business discipline",
        "bachelor", "honours", "honors", "graduate"
    )):
        score += 15
        reasons.append("General bachelor's degree requirement")

    low_hits = [word for word in low_keywords if word in title]
    if low_hits:
        score -= 35
        reasons.append("Role may be outside your preferred pathway")

    score = max(0, min(100, score))
    if score >= 65:
        priority = "High"
    elif score >= 35:
        priority = "Medium"
    else:
        priority = "Low"

    return score, priority, "; ".join(dict.fromkeys(reasons)) or "No strong keyword match detected"
