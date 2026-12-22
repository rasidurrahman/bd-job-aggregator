"""Skill.jobs source adapter (standard library only).

Any name in nextjobz.LOCATIONS (districts, divisions and alternative
spellings) is sent as `location`; anything else ("Marketing") is sent as
`search`. "Marketing in Sylhet" sets both.

Test on its own:  python skilljobs.py Dhaka
"""
import json
import os
import re
import sys
from datetime import datetime
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from bdjobs import Bdjobs
from nextjobz import build_filters
from utils import clean_text

API_URL = "https://prod.skill.jobs/api/job_search/"
JOB_URL = "https://skill.jobs/jobs/"

# Matches "Job title - Some Company Limited"
TITLE_COMPANY = re.compile(
    r"^(?P<title>.+?)\s+[-–]\s+"
    r"(?P<company>[^-–]*\b(?:ltd|limited|plc|infosys|it cent(?:re|er))\b.*)$",
    re.IGNORECASE,
)


def build_params(keyword):
    """Return (API parameters, remote_only)."""
    filters = build_filters(keyword)
    params = {}

    if filters.get("search"):
        params["search"] = filters["search"]

    if filters.get("jobLocation"):
        place = filters["jobLocation"]
        # "Bangladesh" means everywhere, so no location filter is needed.
        if place.lower() != "bangladesh":
            params["location"] = " ".join(w.capitalize() for w in place.split())

    return params, bool(filters.get("remote"))


def split_title_company(job):
    """Return (title, company).

    Skill.jobs posts many jobs on behalf of other employers. For those, the
    real company is only written at the end of the title.
    """
    title = clean_text(job.get("title"))
    company = clean_text(job.get("company_name"))

    if not company:
        name = clean_text((job.get("company_info") or {}).get("name"))
        if name.lower() != "skill jobs":
            company = name

    if not company:
        match = TITLE_COMPANY.match(title)
        if match:
            title = match["title"]
            company = match["company"]

    return title, company


def format_salary(job):
    low = job.get("min_salary") or 0
    high = job.get("max_salary") or 0

    if job.get("showSalary") and (low or high):
        amounts = " - ".join(f"Tk. {x:,.0f}" for x in (low, high) if x)
        if job.get("isNegotiable"):
            amounts += " (Negotiable)"
        return amounts

    return "Negotiable" if job.get("isNegotiable") else ""


def format_date(value):
    """Turn "Jan 21, 2027" into "2027-01-21" so dates sort correctly."""
    text = clean_text(value)
    try:
        return datetime.strptime(text, "%b %d, %Y").date().isoformat()
    except ValueError:
        return text


class SkillJobs:
    name = "SkillJobs"

    def __init__(self, max_pages=10):
        self.max_pages = max_pages  # safety limit

    def fetch_page(self, url):
        headers = {
            "Accept": "application/json",
            "Origin": "https://skill.jobs",
            "Referer": "https://skill.jobs/",
            "User-Agent": "Mozilla/5.0",
        }

        # Optional API token from an environment variable
        token = os.getenv("SKILLJOBS_TOKEN", "").strip()
        if token:
            if not token.startswith("Token "):
                token = f"Token {token}"
            headers["Authorization"] = token

        try:
            with urlopen(Request(url, headers=headers), timeout=30) as response:
                result = json.loads(response.read().decode("utf-8-sig"))
        except HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"HTTP {error.code}: {detail}") from error

        if not isinstance(result, dict) or "results" not in result:
            raise RuntimeError("Skill.jobs API returned an unexpected response.")
        return result

    def fetch_all(self, keyword):
        """Return (jobs, metadata), like the other sources."""
        params, remote_only = build_params(keyword)
        url = API_URL + ("?" + urlencode(params) if params else "")
        jobs, total = {}, 0

        for page in range(1, self.max_pages + 1):
            result = self.fetch_page(url)
            total = result.get("count") or total

            for original in result.get("results") or []:
                if original.get("isExpired"):
                    continue
                job = self.normalize(original)
                if remote_only and job["location_category"] != "Remote / Work from home":
                    continue
                jobs[job["Jobid"] or job["job_url"]] = job

            print(f"  Fetched Skill.jobs page {page}")
            url = result.get("next")
            if not url:
                break

        if url:
            print(f"  Skill.jobs: stopped after {self.max_pages} pages.")

        return list(jobs.values()), {
            "count": len(jobs),
            "total_available": total,
        }

    def normalize(self, original):
        """Convert one Skill.jobs record to the project's common fields."""
        title, company = split_title_company(original)
        slug = clean_text(original.get("slug"))
        job_type = clean_text(original.get("type"))

        job = {
            "source": self.name,
            "Jobid": clean_text(original.get("id")),
            "jobTitle": title,
            "companyName": company,
            "location": clean_text(original.get("location")) or "Not specified",
            "WorkPlace": clean_text(original.get("workplace")),
            "JobType": job_type,
            "jobNature": job_type,
            "jobLevel": clean_text(original.get("level")),
            "experience": "",
            "eduRec": "",  # not included in the search results
            "Salary": format_salary(original),
            "Vacancies": clean_text(original.get("no_of_vacancy")),
            "publishDate": format_date(original.get("created_at")),
            "deadline": format_date(original.get("end_date")),
            "AdType": "",
            "listing_type": "Regular",
            "job_url": JOB_URL + slug if slug else "",
        }
        job["location_category"] = Bdjobs.classify_location(job)
        return job


if __name__ == "__main__":
    query = " ".join(sys.argv[1:]) or "Dhaka"
    print("Parameters:", build_params(query)[0])
    found, info = SkillJobs().fetch_all(query)
    print(f"{info['count']} jobs found\n")
    for item in found:
        print(f"- {item['jobTitle']} | {item['companyName'] or 'Not specified'} | "
              f"{item['location']} | {item['deadline']} | {item['job_url']}")