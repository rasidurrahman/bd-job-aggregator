"""Bdjobs.com source adapter.

This module only handles communication with Bdjobs and converts its records
into the common job dictionary format used by the rest of the project.
"""
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from utils import clean_text

API_URL = "https://api.bdjobs.com/jobs/api/v1/JobSearch/GetJobSearch"

PARAMS = {
    "Icat": "", "industry": "", "category": "", "org": "",
    "jobNature": "", "Fcat": "", "location": "", "Qot": "",
    "jobType": "", "jobLevel": "", "postedWithin": "", "deadline": "",
    "keyword": "", "pg": "1", "qAge": "", "Salary": "",
    "experience": "", "gender": "", "MExp": "", "genderB": "",
    "MPostings": "", "MCat": "", "version": "", "rpp": "50",
    "Newspaper": "", "armyp": "", "QDisablePerson": "", "pwd": "",
    "workplace": "", "facilitiesForPWD": "", "SaveFilterList": "",
    "UserFilterName": "", "HUserFilterName": "", "earlyJobAccess": "",
    "ToggleJobs": "true", "isFresher": "false"
}


class Bdjobs:
    name = "Bdjobs"

    def fetch_page(self, keyword, page):
        params = PARAMS.copy()
        params["keyword"] = keyword
        params["pg"] = str(page)
        url = API_URL + "?" + urlencode(params)

        request = Request(url, headers={
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://bdjobs.com/",
            "User-Agent": "Mozilla/5.0"
        })

        with urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8-sig"))

        if str(result.get("statuscode")) != "1":
            raise RuntimeError("Bdjobs API returned an unsuccessful response.")
        return result

    def fetch_all(self, keyword):
        first = self.fetch_page(keyword, 1)
        common = first.get("common") or {}
        total_pages = int(common.get("totalpages") or 1)
        jobs = []

        for page in range(1, total_pages + 1):
            result = first if page == 1 else self.fetch_page(keyword, page)

            for listing_type, key in (("Regular", "data"), ("Premium", "premiumData")):
                for original in result.get(key) or []:
                    job = dict(original)
                    job["source"] = self.name
                    job["listing_type"] = listing_type
                    job["location_category"] = self.classify_location(job)

                    job_id = clean_text(job.get("Jobid"))
                    job["job_url"] = (
                        f"https://bdjobs.com/h/details/{job_id}?ln=1" if job_id else ""
                    )
                    jobs.append(job)

            print(f"  Fetched Bdjobs page {page}/{total_pages}")

        unique = {}
        for job in jobs:
            job_id = clean_text(job.get("Jobid"))
            if job_id:
                unique[job_id] = job

        return list(unique.values()), common

    @staticmethod
    def classify_location(job):
        location = clean_text(job.get("location")).lower()
        workplace = clean_text(job.get("WorkPlace")).lower()

        if workplace == "home" or any(
            word in location + " " + workplace
            for word in ("remote", "work from home", "work-from-home", "home based")
        ):
            return "Remote / Work from home"
        if "anywhere in bangladesh" in location:
            return "Nationwide"
        if "noakhali" in location:
            parts = [p.strip() for p in location.replace(";", ",").replace("|", ",").split(",") if p.strip()]
            return "Noakhali + other locations" if len(parts) > 1 else "Noakhali-based"
        return "Other location"
