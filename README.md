# Modular Job Finder

A Python job-search project refactored from the original Bdjobs collector.

## Project structure

```text
job_finder/
├── main.py
├── bdjobs.py
├── scoring.py
├── exporters.py
├── utils.py
├── requirements.txt
├── keywords/
│   ├── education.txt
│   ├── business_roles.txt
│   ├── relevant_skills.txt
│   └── low_relevance_roles.txt
└── job_results/       # created automatically
```

## 1. Customize your keywords

Open the files inside `keywords/` using Notepad or another text editor.

- `education.txt`: your degree, subject, and field-of-study terms.
- `business_roles.txt`: job titles and roles you want to find.
- `relevant_skills.txt`: skills or functions that should improve a match.
- `low_relevance_roles.txt`: job titles that should receive a score reduction.

Put one keyword or phrase on each line. Lines beginning with `#` are comments.
Matching is case-insensitive. You do not need to edit Python code to change these lists.

## 2. Install and run

From PowerShell, change directory to this project folder:

```powershell
py -m pip install -r requirements.txt
py main.py
```

Enter a search keyword or location when prompted. Press Enter to use `Noakhali`.

Excel export requires `openpyxl`; CSV export uses Python's standard library.

## 3. Adding another job website

Each website should have its own adapter module, like `bdjobs.py`.
An adapter should:

1. Have a `name` attribute.
2. Implement `fetch_all(keyword)`.
3. Return `(jobs, metadata)`.
4. Return job dictionaries using the common fields where possible:
   `jobTitle`, `companyName`, `location`, `eduRec`, `jobDescription`,
   `jobContext`, `deadline`, and `job_url`.
5. Provide a stable `Jobid` when the site has one.

Then import the new adapter in `main.py` and add an instance to `sources`:

```python
from another_site import AnotherSite

sources = [
    Bdjobs(),
    AnotherSite(),
]
```

The shared scoring and CSV/Excel exporters can then process results from both sources.

## Important note about LinkedIn

This project does not include a LinkedIn adapter yet. LinkedIn does not provide unrestricted public job-search API access, and automated scraping may violate its terms or trigger account restrictions. Before adding it, use an authorized API or another permitted source/method. Do not put account passwords or session cookies in source code.

## Notes

- The relevance score is a keyword-based estimate, not a guarantee of eligibility.
- The `seen_jobs.json` history tracks IDs per search keyword. The first run creates a baseline.
- `job_results/` is created automatically and contains CSV, Excel, and history files.
