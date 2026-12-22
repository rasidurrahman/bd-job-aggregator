JOB SEARCH LOCAL DASHBOARD

1. Put this folder alongside your existing files:
   bdjobs.py, scoring.py, utils.py, exporters.py, and copy your existing keywords/ folder into this folder.
   The five uploaded Python modules are included in this package.

2. Open a terminal in this folder and run:
   python app.py

3. Open:
   http://127.0.0.1:8765

4. Click Fetch jobs. Use the global search, column filters, sortable headers,
   page-size selector, CSV export, or Excel export.

Excel export requires openpyxl:
   python -m pip install openpyxl

The dashboard itself uses only Python's standard library and browser JavaScript.
The app binds to 127.0.0.1, so it is accessible only from this computer.
Stop the server with Ctrl+C.
