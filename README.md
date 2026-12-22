# BD Job Aggregator

Search several Bangladeshi job sites at once, rank the results against your own profile, and browse them in a web dashboard or export them to Excel.

**Sources:** Bdjobs · AllJobs (government jobs, by Teletalk) · NextJobz

## What you get

- One search across all three sites
- A match score (0–100) and a High, Medium or Low priority for every job
- **NEW** labels for jobs you haven't seen for that search before
- Sorting, filtering, and CSV or Excel export

## Quick start

### 1. Install Python

You need **Python 3.9 or newer** from [python.org](https://www.python.org/downloads/). On Windows, tick **Add Python to PATH** during installation.

### 2. Open a terminal in the project folder

On Windows, open the folder in File Explorer, type `powershell` in the address bar and press Enter.

### 3. Install the Excel library

```powershell
py -m pip install -r requirements.txt
```

On macOS or Linux, use `python3` instead of `py` in all commands.

### 4. Start the dashboard

```powershell
py app.py
```

Open <http://localhost:8765> in your browser and click **Fetch jobs**. Keep the terminal open while you use it, and press `Ctrl+C` to stop.

## Using the dashboard

| To do this | Do this |
|---|---|
| Search for jobs | Type a keyword or location, then click **Fetch jobs** |
| Search within results | Use **Search all columns** |
| Narrow the list | Use the filter drop-downs |
| Sort | Click a column header (click again to reverse) |
| See a job post | Click **Open** in the last column |
| Save the results | Click **CSV** or **Excel** |
| Clear your filters | Click **Reset filters** |

Exports contain the rows that match your current filters, across all pages.

### Open it on your phone

Connect your phone to the same Wi-Fi as your computer, then open the **Mobile access** address shown in the terminal. If it doesn't load, allow Python through your firewall for private networks.

> **Security note:** the dashboard has no password, and other devices on your network can open it. Don't run it on public Wi-Fi, and don't forward port 8765 to the internet.

## Prefer the command line?

```powershell
py main.py
```

Enter a keyword, or press Enter to search `Noakhali`. Results are saved in `job_results/`:

| File | Contents |
|---|---|
| `job_matches.xlsx` | All results, formatted and colour-coded |
| `all_jobs.csv` | All results |
| `new_jobs.csv` | Only jobs not seen before for this keyword |
| `seen_jobs.json` | Search history, used to detect new jobs |

These files are overwritten on each run, except the history, which grows. Close `job_matches.xlsx` before searching again.

The first search for a keyword only records a starting point, so nothing is marked as new. The dashboard and command line share this history.

## Search tips

| Example | Meaning |
|---|---|
| `Noakhali` | A location |
| `Accountant` | A job title or keyword |
| `Accountant in Noakhali` | Role and location |
| `remote` | Remote jobs |

NextJobz understands these as locations, roles or remote filters. Bdjobs and AllJobs receive your text as a plain keyword, so try simpler searches if you get few results.

## Make the scores fit you

The default keywords suit a **business (BBA) graduate**. Edit the files in `keywords/` to match your own background. No coding is needed.

| File | Put here | Effect on score |
|---|---|---|
| `education.txt` | Your degree and subjects | +45 |
| `business_roles.txt` | Job titles you want | Up to +35 |
| `relevant_skills.txt` | Your skills | Up to +20 |
| `low_relevance_roles.txt` | Job titles to push down | −35 |

A job that asks for a general degree (such as "bachelor" or "any discipline") also gets +15.

**High** is 65 or more, **Medium** is 35–64, and **Low** is below 35.

Write one keyword per line. Lines starting with `#` are ignored. Matching ignores capitals but also matches inside longer words, so a short keyword like `hr` can match unrelated text. Save your changes, then fetch the jobs again.

A score is only an estimate. Always read the job post to check that you're eligible.

## Troubleshooting

| Problem | Try this |
|---|---|
| `py` is not recognized | Reinstall Python with **Add to PATH** ticked, or use `python` |
| Excel export fails | Run `py -m pip install openpyxl` |
| A source shows an error | Check your internet and try again. The site may have changed or be down; other sources still work |
| Port 8765 is already in use | Close the other dashboard window, or change `port` near the bottom of `app.py` |
| Permission error when saving | Close the Excel or CSV file and run again |

To test NextJobz by itself:

```powershell
py nextjobz.py Noakhali
```

## For developers

```text
├── app.py          # Web dashboard server
├── main.py         # Command-line version
├── bdjobs.py       # Bdjobs source
├── alljobs.py      # AllJobs source
├── nextjobz.py     # NextJobz source (MCP)
├── scoring.py      # Match scoring
├── exporters.py    # CSV and Excel output
├── utils.py        # Text cleanup
├── keywords/       # Your scoring keywords
└── static/         # Dashboard page
```

### Add another job site

1. Create a new module with a class that has a `name` and a `fetch_all(keyword)` method.
2. Return `(jobs, metadata)`, where each job is a dictionary using fields such as `Jobid`, `jobTitle`, `companyName`, `location`, `eduRec`, `jobDescription`, `deadline` and `job_url`.
3. Add the class to the `sources` list in **both** `app.py` and `main.py`.

LinkedIn isn't included, because automated scraping may break its terms. Use only an authorised API, and never put passwords or cookies in the code.