"""NextJobz source adapter (MCP over Streamable HTTP, standard library only).

A location keyword ("Noakhali") is sent as `jobLocation`; anything else
("Accountant") is sent as `search`. "Accountant in Noakhali" sets both.

Test on its own:  python nextjobz.py Noakhali
"""
import json
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from bdjobs import Bdjobs
from utils import clean_text

MCP_URL = "https://nextjobz.com.bd/api/NextJobz/claude/mcp"
PROTOCOL_VERSION = "2025-06-18"

# All 64 districts and 8 divisions. Add upazilas/areas here if you search them.
LOCATIONS = {name.lower() for name in """
Bagerhat|Bandarban|Barguna|Barishal|Bhola|Bogura|Brahmanbaria|Chandpur|
Chapainawabganj|Chattogram|Chuadanga|Cox's Bazar|Cumilla|Dhaka|Dinajpur|
Faridpur|Feni|Gaibandha|Gazipur|Gopalganj|Habiganj|Jamalpur|Jashore|
Jhalokathi|Jhenaidah|Joypurhat|Khagrachhari|Khulna|Kishoreganj|Kurigram|
Kushtia|Lakshmipur|Lalmonirhat|Madaripur|Magura|Manikganj|Meherpur|
Moulvibazar|Munshiganj|Mymensingh|Naogaon|Narail|Narayanganj|Narsingdi|
Natore|Netrokona|Nilphamari|Noakhali|Pabna|Panchagarh|Patuakhali|Pirojpur|
Rajbari|Rajshahi|Rangamati|Rangpur|Satkhira|Shariatpur|Sherpur|Sirajganj|
Sunamganj|Sylhet|Tangail|Thakurgaon|Bangladesh|
Chittagong|Comilla|Barisal|Jessore|Bogra|Maijdee|Maijdi
""".replace("\n", "").split("|")}


def build_filters(keyword):
    """Decide which search_jobs argument the keyword belongs in."""
    text = " ".join(str(keyword or "").split())
    lower = text.lower()

    if not text:
        return {}
    if lower in LOCATIONS:
        return {"jobLocation": text}
    if lower in ("remote", "work from home"):
        return {"remote": True}

    role, separator, place = text.rpartition(" in ")
    if separator and place.lower() in LOCATIONS:
        return {"search": role, "jobLocation": place}

    return {"search": text}


def _value(value):
    """clean_text, but also treat the literal string 'None' as empty."""
    text = clean_text(value)
    return "" if text == "None" else text


class MCPClient:
    """Just enough of the MCP protocol to call one tool."""

    def __init__(self, url=MCP_URL, timeout=30):
        self.url = url
        self.timeout = timeout
        self.session_id = None
        self.protocol_version = None
        self.request_id = 0

    def _post(self, message):
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "Mozilla/5.0",
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        if self.protocol_version:
            headers["MCP-Protocol-Version"] = self.protocol_version

        request = Request(
            self.url,
            data=json.dumps(message).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                self.session_id = (
                    response.headers.get("Mcp-Session-Id") or self.session_id
                )
                if "id" not in message:  # notifications get no reply
                    return None

                content_type = response.headers.get("Content-Type", "")
                if "text/event-stream" in content_type:
                    return self._read_sse(response, message["id"])
                return json.loads(response.read().decode("utf-8-sig"))
        except HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"HTTP {error.code}: {detail}") from error

    @staticmethod
    def _read_sse(response, request_id):
        data = []
        for raw in response:
            line = raw.decode("utf-8").rstrip("\r\n")
            if line.startswith("data:"):
                data.append(line[5:].strip())
            elif not line and data:
                reply = json.loads("\n".join(data))
                data = []
                if reply.get("id") == request_id:
                    return reply
        if data:
            reply = json.loads("\n".join(data))
            if reply.get("id") == request_id:
                return reply
        raise RuntimeError("MCP stream ended without a response.")

    def request(self, method, params):
        self.request_id += 1
        reply = self._post({
            "jsonrpc": "2.0",
            "id": self.request_id,
            "method": method,
            "params": params,
        })
        if "error" in reply:
            raise RuntimeError(f"MCP error: {reply['error'].get('message')}")
        return reply["result"]

    def connect(self):
        self.session_id = None
        self.protocol_version = None
        result = self.request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "bd-job-aggregator", "version": "1.0"},
        })
        self.protocol_version = result.get("protocolVersion", PROTOCOL_VERSION)
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def call_tool(self, name, arguments):
        result = self.request(
            "tools/call", {"name": name, "arguments": arguments}
        )
        text = "".join(
            block.get("text", "")
            for block in result.get("content") or []
            if block.get("type") == "text"
        )
        if result.get("isError"):
            raise RuntimeError(f"{name} failed: {text[:300]}")

        payload = result.get("structuredContent")
        if payload is None:
            try:
                payload = json.loads(text)
            except json.JSONDecodeError as error:
                raise RuntimeError(
                    f"{name} did not return JSON: {text[:300]}"
                ) from error
        return payload


class NextJobz:
    name = "NextJobz"

    def __init__(self, page_size=20, max_pages=10):
        self.page_size = page_size
        self.max_pages = max_pages  # safety limit: 10 x 20 = 200 jobs

    def fetch_all(self, keyword, **filters):
        """Return (jobs, metadata), like Bdjobs and AllJobs.

        Extra search_jobs arguments can be passed by name, for example:
        fetch_all("Accountant", fullTime=True, fromSalary=20000)
        """
        client = MCPClient()
        client.connect()

        arguments = {**build_filters(keyword), **filters,
                     "pageSize": self.page_size}
        jobs, total, received = {}, 0, 0

        for page in range(1, self.max_pages + 1):
            result = client.call_tool(
                "search_jobs", {**arguments, "pageNo": page}
            )
            if "data" not in result:
                raise RuntimeError(
                    f"Unexpected response: {json.dumps(result)[:300]}"
                )

            items = result.get("data") or []
            total = int(result.get("totalCount") or 0)
            received += len(items)

            for original in items:
                if original.get("isClosed") or original.get("isDraft"):
                    continue
                job = self.normalize(original)
                jobs[job["Jobid"] or job["job_url"]] = job

            print(f"  Fetched NextJobz page {page}")
            if not items or received >= total:
                break

        if received < total:
            print(f"  NextJobz: stopped at {received} of {total} results.")

        return list(jobs.values()), {
            "count": len(jobs),
            "total_available": total,
        }

    def normalize(self, original):
        """Convert one NextJobz record to the project's common fields."""
        education = original.get("educationalDegreeName")
        try:
            # The API sends this list as a JSON string.
            education = json.loads(education)
        except (TypeError, json.JSONDecodeError):
            pass
        if isinstance(education, list):
            education = ", ".join(map(str, education))

        employment = _value(original.get("employmentType"))
        government = employment.lower() == "govt"

        job = {
            "source": self.name,
            "Jobid": _value(original.get("jobMasterId")
                            or original.get("jobCode")),
            "jobTitle": _value(original.get("jobTitle")),
            "companyName": _value(original.get("companyName")),
            "location": (_value(original.get("jobLocation"))
                         or _value(original.get("location"))
                         or "Not specified"),
            "WorkPlace": _value(original.get("workType")),
            "JobType": employment,
            "jobNature": employment,
            "jobLevel": "",
            "experience": _value(original.get("yearsOfExperience")),
            "eduRec": _value(education),
            "Salary": (_value(original.get("salaryRange"))
                       or _value(original.get("salary"))),
            "Vacancies": "",
            "publishDate": _value(original.get("fromDate")),
            "deadline": _value(original.get("toDate")),
            "AdType": "",
            "listing_type": "Government" if government else "Regular",
            "job_url": _value(original.get("shortUrl")),
            # Used by scoring.py for skill matching
            "jobDescription": original.get("jobDescription") or "",
            "jobContext": original.get("jobSkills") or "",
        }
        job["location_category"] = Bdjobs.classify_location(job)
        return job


if __name__ == "__main__":
    query = " ".join(sys.argv[1:]) or "Noakhali"
    print("Arguments:", build_filters(query))
    found, info = NextJobz(max_pages=2).fetch_all(query)
    print(f"{len(found)} jobs shown, {info['count']} total")
    for item in found[:10]:
        print(f"- {item['jobTitle']} | {item['companyName']} | {item['location']}")