
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_URL = (
    "https://alljobs.teletalk.com.bd/api/v1/"
    "published-jobs/search"
)


def normalize_job(job):
    normalized = dict(job)

    normalized.update({
        "Jobid": job.get("job_id", ""),
        "jobTitle": job.get("job_title", ""),
        "companyName": job.get("org_name", ""),
        "location": job.get("job_location") or "Not specified",
        "JobType": "Government",
        "Vacancies": (
            "Not specified"
            if job.get("vacancy_not_specific")
            else job.get("vacancy", "")
        ),
        "Salary": job.get("salary") or "",
        "publishDate": job.get("published_date", ""),
        "deadline": job.get("deadline_date", ""),
        "source": "AllJobs",
        "job_url": job.get("application_site_url", ""),
    })

    return normalized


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
                "AllJobs API returned an unsuccessful response."
            )

        jobs = [
            normalize_job(job)
            for job in result.get("govtJobs", [])
        ]

        metadata = {
            "count": result.get("count", len(jobs)),
            "totalPrivateJob": result.get("totalPrivateJob", 0),
        }

        return jobs, metadata
