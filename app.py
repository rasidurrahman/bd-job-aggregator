import csv
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import socket
from urllib.parse import urlparse

from alljobs import AllJobs
from bdjobs import Bdjobs
from nextjobz import NextJobz
from skilljobs import SkillJobs
from exporters import FIELDS
from scoring import score_job
from utils import clean_text, merge_cross_source

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "job_results"
HISTORY_FILE = OUTPUT_DIR / "seen_jobs.json"


def get_local_ip():
  """Automatically detect the active local network IP."""
  s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  try:
    s.connect(("8.8.8.8", 80))
    return s.getsockname()[0]
  except OSError:
    return "127.0.0.1"
  finally:
    s.close()


def collect_jobs(keyword):
  OUTPUT_DIR.mkdir(exist_ok=True)
  jobs, errors = [], []

  sources = [
      Bdjobs(),
      AllJobs(),
      NextJobz(),
      SkillJobs(),
  ]

  for source in sources:
    try:
      fetched, metadata = source.fetch_all(keyword)

      for job in fetched:
        job["source"] = source.name

        score, priority, reason = score_job(job, BASE_DIR / "keywords")

        job["match_score"] = score
        job["priority"] = priority
        job["match_reason"] = reason

      jobs.extend(fetched)

      print(f"Collected {len(fetched)} jobs " f"from {source.name}.")

    except Exception as exc:
      errors.append(f"{source.name}: {exc}")
      print(f"ERROR from {source.name}: {exc}")

  # Runs only after all sources are done
  unique = {}
  for job in jobs:
      identity = (
          job.get("source", ""),
          clean_text(job.get("Jobid"))
          or clean_text(job.get("job_url"))
          or clean_text(job.get("jobTitle")) + clean_text(job.get("companyName")),
      )
      unique[identity] = job
  jobs = sorted(
        unique.values(),
        key=lambda j: (
            -int(j.get("match_score", 0)),
            clean_text(j.get("deadline")),
        ),
  )
  jobs = merge_cross_source(jobs)

  try:
    history = (
          json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
          if HISTORY_FILE.exists()
          else {}
    )
  except (json.JSONDecodeError, OSError):
      history = {}

  previous = set(history.get(keyword, []))
  current = {i for job in jobs for i in job["all_ids"]}
  is_first_run = keyword not in history
  new_count = 0
  for job in jobs:
      job["_is_new"] = not is_first_run and not previous.intersection(job["all_ids"])
      new_count += job["_is_new"]
  history[keyword] = sorted(previous | current)
  HISTORY_FILE.write_text(
        json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8"
  )
  return jobs, errors, new_count, is_first_run


class Handler(BaseHTTPRequestHandler):

  def send_bytes(self, data, content_type, status=200, filename=None):
    self.send_response(status)
    self.send_header("Content-Type", content_type)
    self.send_header("Cache-Control", "no-store")
    if filename:
      self.send_header(
          "Content-Disposition", f'attachment; filename="{filename}"'
      )
    self.send_header("Content-Length", str(len(data)))
    self.end_headers()
    self.wfile.write(data)

  def do_GET(self):
    path = urlparse(self.path).path
    files = {
        "/": ("index.html", "text/html"),
        "/index.html": ("index.html", "text/html"),
        "/styles.css": ("styles.css", "text/css"),
        "/app.js": ("app.js", "text/javascript"),
    }
    if path in files:
      name, mime = files[path]
      data = (BASE_DIR / "static" / name).read_bytes()
      return self.send_bytes(data, f"{mime}; charset=utf-8")
    self.send_bytes(b'{"error":"Not found"}', "application/json", 404)

  def do_POST(self):
    path = urlparse(self.path).path
    length = int(self.headers.get("Content-Length", "0"))
    try:
      payload = json.loads(self.rfile.read(length) or b"{}")
    except json.JSONDecodeError:
      return self.send_bytes(
          b'{"error":"Invalid JSON"}', "application/json", 400
      )

    if path == "/api/search":
      keyword = clean_text(payload.get("keyword")) or "Noakhali"
      jobs, errors, new_count, first_run = collect_jobs(keyword)
      result = {
          "keyword": keyword,
          "jobs": [
              {field: clean_text(job.get(field)) for field in FIELDS}
              | {"_is_new": bool(job.get("_is_new"))}
              for job in jobs
          ],
          "errors": errors,
          "new_count": new_count,
          "first_run": first_run,
          "updated_at": datetime.now().astimezone().isoformat(
              timespec="seconds"
          ),
      }
      data = json.dumps(result, ensure_ascii=False).encode("utf-8")
      return self.send_bytes(data, "application/json; charset=utf-8")

    if path == "/api/export.xlsx":
      try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.worksheet.table import Table, TableStyleInfo
      except ImportError:
        return self.send_bytes(
            json.dumps({
                "error": (
                    "Install openpyxl with: python -m pip install openpyxl"
                )
            }).encode(),
            "application/json",
            501,
        )
      rows = payload.get("jobs", [])
      wb = Workbook()
      ws = wb.active
      ws.title = "Filtered Jobs"
      ws.append(FIELDS)
      for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="17365D")
      for job in rows:
        ws.append([clean_text(job.get(field)) for field in FIELDS])
      ws.freeze_panes = "A2"
      ws.auto_filter.ref = ws.dimensions
      if rows:
        table = Table(displayName="FilteredJobs", ref=ws.dimensions)
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2", showRowStripes=True
        )
        ws.add_table(table)
      for col in ws.columns:
        letter = col[0].column_letter
        ws.column_dimensions[letter].width = min(
            42, max(12, max(len(str(c.value or "")) for c in col[:100]) + 2)
        )
      output = io.BytesIO()
      wb.save(output)
      return self.send_bytes(
          output.getvalue(),
          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
          filename="filtered_job_results.xlsx",
      )

    self.send_bytes(b'{"error":"Not found"}', "application/json", 404)

  def log_message(self, fmt, *args):
    print("%s - %s" % (self.address_string(), fmt % args))


if __name__ == "__main__":
  host, port = "0.0.0.0", 8765
  local_ip = get_local_ip()

  print("\n" + "=" * 50)
  print("       JOB SEARCH DASHBOARD")
  print("=" * 50)
  print(f"PC access:     http://localhost:{port}")
  print(f"Mobile access: http://{local_ip}:{port}")
  print("=" * 50)
  print("Keep this terminal open. Press Ctrl+C to stop.\n")

  ThreadingHTTPServer((host, port), Handler).serve_forever()