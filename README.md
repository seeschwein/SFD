# Job board
1. Settings > Pages > deploy from branch main, folder /docs.
2. Settings > Actions > General > Workflow permissions > Read and write.
3. Actions runs daily (06:00 UTC) via .github/workflows/daily.yml and commits docs/jobs.json. Run manually from the Actions tab to test.
Local: python fetch_jobs.py; cd docs; python -m http.server
Hiring-manager links are LinkedIn people searches (no scraping of LinkedIn). Statuses are saved in your browser.
