
"""Teletalk All Jobs API adapter."""

import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from utils import clean_text

API_URL = (
    "https://alljobs.teletalk.com.bd/api/v1/"
    "published-jobs/search"
)


class AllJobs:
    name = "AllJobs"

    def fetch_all(self, keyword):
        params = {"searchKeyword": keyword}
        url = f"{API_URL}?{urlencode(params)}"

        request = Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0",
            },
        )

        with urlopen(request, timeout=30) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

        if result.get("status") != "success":
            raise RuntimeError(
                "All Jobs API returned an unsuccessful response."
            )

        jobs = []

        for original in result.get("govtJobs") or []:
            job = dict(original)

            job_id = clean_text(job.get("job_id"))

            normalized = {
                # Common fields used by your project
                "Jobid": job_id,
                "jobTitle": (
                    job.get("job_title")
                    or job.get("job_title_bn")
                    or ""
                ),
                "companyName": (
                    job.get("org_name")
                    or job.get("org_name_bn")
                    or ""
                ),
                "location": (
                    job.get("job_location")
                    or "Not specified"
                ),
                "WorkPlace": "",
                "JobType": "Government",
                "jobNature": "Government",
                "jobLevel": "",
                "experience": "",
                "eduRec": "",
                "Salary": (
                    job.get("salary")
                    if job.get("salary")
                    else ""
                ),
                "Vacancies": job.get("vacancy", ""),
                "publishDate": job.get("published_date", ""),
                "deadline": job.get("deadline_date", ""),
                "AdType": "Government",
                "listing_type": "Government",
                "location_category": "Government",

                # Additional source information
                "source": self.name,
                "job_url": (
                    job.get("application_site_url") or ""
                ),
                "website": job.get("website", ""),
                "short_name": job.get("short_name", ""),
                "job_title_bn": job.get("job_title_bn", ""),
                "org_name_bn": job.get("org_name_bn", ""),
                "logo": job.get("logo", ""),
                "view_count": job.get("view_count", 0),
                "job_primary_id": job.get("job_primary_id", ""),
            }

            jobs.append(normalized)

        return jobs, {
            "count": result.get("count", len(jobs)),
            "totalPrivateJob": result.get("totalPrivateJob", 0),
        }
