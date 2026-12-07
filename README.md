# OpenSearch – multi-source mini search engine

A small educational search engine that indexes pages from explicitly selected websites and searches the saved index using TF-IDF or BM25.

## 1. Install locally (Windows)

```powershell
py -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Build the index

The default `seeds.txt` covers several broad subjects in both English and Arabic: football/world cups, World War II, AI, ancient history, Egypt, astronomy, climate, science, and computing. The crawler stays within the supplied hostnames, checks `robots.txt`, and observes a delay between requests to the same host.

```powershell
python main.py crawl --pages 350 --delay 1.5

# Optional: add specific sites/topics instead of the default seed list
python main.py crawl --pages 200 --delay 1.5 --seed https://en.wikipedia.org/wiki/FIFA_World_Cup --seed https://en.wikipedia.org/wiki/World_War_II
```

This creates `documents.json`. A 350-page crawl can take several minutes. Keep this file: it is the search engine's index and is needed when you deploy the site. Do not commit virtual environments or `__pycache__` folders.

## 3. Run the web interface locally

```powershell
python main.py serve
```

Open `http://127.0.0.1:8000`. You can also use the CLI:

```powershell
python main.py search "python web security"
```

## 4. Deploy on PythonAnywhere

1. Push the project (including `documents.json`) to a GitHub repository.
2. Create a PythonAnywhere web app using **Manual configuration** and a Python version matching your virtual environment.
3. In a Bash console, clone the repository, create a virtualenv, and install dependencies:

```bash
git clone YOUR_REPOSITORY_URL
cd YOUR_REPOSITORY_FOLDER
mkvirtualenv opensearch-env --python=/usr/bin/python3.13
pip install -r requirements.txt
```

Use the Python version selected for your web app instead of `3.13` if it differs.

4. In the Web tab, set the virtualenv to the path shown by `workon opensearch-env` / `which python` (normally `/home/YOUR_USERNAME/.virtualenvs/opensearch-env`).
5. Edit the WSGI configuration file and set the project directory and Flask app import:

```python
import sys
project_home = '/home/YOUR_USERNAME/YOUR_REPOSITORY_FOLDER'
if project_home not in sys.path:
    sys.path.insert(0, project_home)
from app import app as application
```

6. Click **Reload** in the Web tab, then visit `https://YOUR_USERNAME.pythonanywhere.com/`.

The web app reads `documents.json` from the project directory. Run crawling locally and commit/upload the resulting index; do not rely on running a crawl during web-app startup. The `/health` endpoint reports whether the index loaded.

## Notes and limitations

- This is a learning project, not a production-grade search engine.
- It searches only pages already stored in `documents.json`; it is not a live web search service.
- Tokenization supports Unicode text, including Arabic and English. English stemming is applied only to ASCII/English tokens. HTML extraction is intentionally simple. The quality and breadth of results depend on the pages successfully indexed.
- PythonAnywhere's WSGI server imports `app.py`; do not call `app.run()` from the WSGI configuration.
# OpenSearch
