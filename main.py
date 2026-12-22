import json
from pathlib import Path

from bdjobs import Bdjobs
from alljobs import AllJobs
from nextjobz import NextJobz
from skilljobs import SkillJobs
from scoring import score_job
from exporters import save_csv, save_excel, FIELDS
from utils import clean_text

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "job_results"


def collect_from_source(source, keyword):
    """Fetch jobs from one source. Each source adapter returns normalized job dictionaries."""
    return source.fetch_all(keyword)


def main():
    keyword = input("Search keyword/location (default: Noakhali): ").strip() or "Noakhali"
    OUTPUT_DIR.mkdir(exist_ok=True)

    sources = [
        Bdjobs(),
        AllJobs(),
        NextJobz(),
        SkillJobs(),
    ]

    all_jobs = []
    source_errors = []

    for source in sources:
        print(f'\nSearching {source.name} for "{keyword}"...')
        try:
            jobs, metadata = collect_from_source(source, keyword)
            for job in jobs:
                job["source"] = source.name
                score, priority, reason = score_job(job, BASE_DIR / "keywords")
                job["match_score"] = score
                job["priority"] = priority
                job["match_reason"] = reason
            all_jobs.extend(jobs)
            print(f"Collected {len(jobs)} jobs from {source.name}.")
        except Exception as error:
            source_errors.append(f"{source.name}: {error}")
            print(f"ERROR from {source.name}: {error}")

    # Deduplicate by source + job ID, preserving jobs from different websites.
    unique = {}
    for job in all_jobs:
        identity = (job.get("source", ""), clean_text(job.get("Jobid")) or
                    clean_text(job.get("job_url")) or
                    clean_text(job.get("jobTitle")) + clean_text(job.get("companyName")))
        unique[identity] = job

    jobs = sorted(
        unique.values(),
        key=lambda j: (-int(j.get("match_score", 0)), clean_text(j.get("deadline")))
    )

    history_file = OUTPUT_DIR / "seen_jobs.json"
    all_file = OUTPUT_DIR / "all_jobs.csv"
    new_file = OUTPUT_DIR / "new_jobs.csv"
    excel_file = OUTPUT_DIR / "job_matches.xlsx"

    history = {}
    if history_file.exists():
        try:
            history = json.loads(history_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            print("Warning: Could not read previous job history.")

    history_key = keyword
    previous_ids = set(history.get(history_key, []))
    current_ids = {
        f'{job.get("source", "")}:{clean_text(job.get("Jobid")) or clean_text(job.get("job_url"))}'
        for job in jobs
    }

    if history_key not in history:
        new_jobs = []
        print("First run: establishing baseline; no jobs marked as new.")
    else:
        new_ids = current_ids - previous_ids
        new_jobs = [
            job for job in jobs
            if f'{job.get("source", "")}:{clean_text(job.get("Jobid")) or clean_text(job.get("job_url"))}' in new_ids
        ]

    save_csv(all_file, jobs)
    save_csv(new_file, new_jobs)
    save_excel(excel_file, jobs, keyword)

    history[history_key] = sorted(previous_ids | current_ids)
    history_file.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n========== RESULTS ==========")
    print(f"Jobs collected: {len(jobs)}")
    print(f"New jobs: {len(new_jobs)}")
    print(f"Saved: {all_file}")
    print(f"Saved: {new_file}")
    print(f"Saved: {excel_file}")

    if source_errors:
        print("\nSome sources could not be searched:")
        for error in source_errors:
            print(f"- {error}")

    if jobs:
        print("\nTop matches:")
        for job in jobs[:10]:
            print(
                f'- [{job["priority"]} / {job["match_score"]}] '
                f'{clean_text(job.get("jobTitle"))} | '
                f'{clean_text(job.get("companyName"))} | '
                f'{job.get("source", "")}'
            )


if __name__ == "__main__":
    main()
