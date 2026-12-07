"""Flask web interface for OpenSearch. The index is loaded lazily from documents.json."""
import html
import json
import math
import os
from functools import lru_cache
from urllib.parse import urlparse, urlencode

from flask import Flask, abort, make_response, request

from engine import SearchEngine

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOCS_FILE = os.path.join(BASE_DIR, "documents.json")
BEST_FILE = os.path.join(BASE_DIR, "best_config.json")
DEFAULT_CFG = {"stem": True, "stop": True, "title_boost": 3, "method": "bm25"}
PAGE_SIZE = 10

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024


def esc(value):
    return html.escape(str(value), quote=True)


def load_config():
    if os.path.isfile(BEST_FILE):
        try:
            with open(BEST_FILE, encoding="utf-8") as f:
                saved = json.load(f)
            return {key: saved.get(key, default) for key, default in DEFAULT_CFG.items()}
        except (OSError, ValueError, TypeError):
            pass
    return dict(DEFAULT_CFG)


@lru_cache(maxsize=1)
def get_engine():
    if not os.path.isfile(DOCS_FILE):
        return None, load_config()
    try:
        with open(DOCS_FILE, encoding="utf-8") as f:
            docs = json.load(f)
        if not isinstance(docs, list):
            raise ValueError("documents.json must contain a JSON list")
        cfg = load_config()
        return SearchEngine(docs, cfg["stem"], cfg["stop"], cfg["title_boost"]), cfg
    except (OSError, ValueError, KeyError, TypeError) as exc:
        app.logger.exception("Could not load search index")
        return None, {**load_config(), "error": str(exc)}


def make_url(q, method, page, domain):
    return "/?" + urlencode({"q": q, "method": method, "page": page, "domain": domain})


def render_page(q, method, results, total, elapsed, page, pages, domain, domains, error=None):
    method_options = "".join(
        '<option value="{0}" {1}>{0}</option>'.format(m, "selected" if method == m else "")
        for m in ("bm25", "tfidf")
    )
    domain_options = '<option value="">كل المواقع</option>' + "".join(
        '<option value="{0}" {1}>{0}</option>'.format(esc(d), "selected" if domain == d else "")
        for d in domains
    )
    cards = []
    for r in results:
        raw_url = str(r.get("url", "#"))
        parsed = urlparse(raw_url)
        safe_url = raw_url if parsed.scheme in ("http", "https") and parsed.netloc else "#"
        url, title = esc(safe_url), esc(r.get("title", "Untitled"))
        host = esc(parsed.netloc)
        cards.append(
            '<article class="result"><div class="host">{}</div>'
            '<a class="title" href="{}" target="_blank" rel="noopener noreferrer">{}</a>'
            '<div class="url">{}</div><p>{}</p><small>Relevance score: {}</small></article>'.format(
                host, url, title, url, esc(r.get("snippet", "")), esc(r.get("score", ""))
            )
        )
    if error:
        body = '<div class="empty">تعذر تحميل فهرس البحث. راجع ملف documents.json وسجل الأخطاء.</div>'
    else:
        body = "".join(cards) if cards else '<div class="empty">مفيش نتائج مطابقة. جرّب كلمات مختلفة.</div>'
    summary = "حوالي {} نتيجة · {:.2f} ms".format(total, elapsed) if q else "{} صفحة مفهرسة".format(total)
    nav = ""
    if q and pages > 1:
        prev_link = '<a href="{}">السابق</a>'.format(make_url(q, method, page - 1, domain)) if page > 1 else ""
        next_link = '<a href="{}">التالي</a>'.format(make_url(q, method, page + 1, domain)) if page < pages else ""
        nav = '<nav>{}<span>صفحة {} من {}</span>{}</nav>'.format(prev_link, page, pages, next_link)
    template = '''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OpenSearch</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f6f8fc;color:#172033;font-family:Arial,Tahoma,sans-serif}}
main{{max-width:920px;margin:38px auto;padding:0 18px}}h1{{font-size:30px}}h1 span{{color:#2563eb}}.tag,.summary{{color:#667085}}
form{{display:grid;grid-template-columns:1fr 120px 170px auto;gap:9px;background:white;padding:12px;border:1px solid #e5eaf1;border-radius:14px}}
input,select,button{{padding:12px;border:1px solid #dce2ea;border-radius:9px;font-size:15px;min-width:0}}input{{direction:ltr;text-align:left}}button{{background:#2563eb;color:white;border:0;cursor:pointer}}
.summary{{font-size:13px;margin:22px 3px 12px}}.result{{background:white;border:1px solid #e5eaf1;border-radius:12px;padding:17px;margin:12px 0;direction:ltr;text-align:left}}
.host{{font-size:12px;color:#16804a;margin-bottom:5px}}.title{{font-size:19px;color:#1d4ed8;text-decoration:none;font-weight:bold}}.url{{font-size:12px;color:#16804a;overflow-wrap:anywhere;margin-top:5px}}
.result p{{font-size:14px;line-height:1.6;color:#344054}}small{{color:#667085}}.empty{{background:white;padding:28px;text-align:center;border-radius:12px;color:#667085}}
nav{{display:flex;justify-content:center;align-items:center;gap:24px;padding:24px}}nav a{{color:#2563eb;text-decoration:none;font-weight:bold}}nav span{{color:#667085;font-size:13px}}
footer{{text-align:center;color:#98a2b3;font-size:12px;margin:32px}}
@media(max-width:650px){{form{{grid-template-columns:1fr 1fr}}form input{{grid-column:1/-1}}}}
</style></head><body><main><h1>Open<span>Search</span></h1><div class="tag">محرك بحث تجريبي متعدد المصادر</div>
<form method="get"><input name="q" value="{q}" placeholder="ابحث في الصفحات المفهرسة..." maxlength="300"><select name="method">{methods}</select><select name="domain">{domains}</select><button>بحث</button></form>
<div class="summary">{summary}</div>{body}{nav}<footer>النتائج من الصفحات التي تمت فهرستها مسبقًا.</footer></main></body></html>'''
    return template.format(q=esc(q), methods=method_options, domains=domain_options,
                           summary=summary, body=body, nav=nav)


@app.get("/")
def home():
    started = __import__("time").perf_counter()
    q = request.args.get("q", "").strip()[:300]
    method = request.args.get("method", "")
    domain = request.args.get("domain", "").strip().lower()[:253]
    try:
        page = max(1, int(request.args.get("page", "1")))
    except ValueError:
        page = 1
    eng, cfg = get_engine()
    if eng is None:
        body = render_page(q, "bm25", [], 0, 0, 1, 1, "", [], error=True)
        return make_response(body, 503)
    if method not in ("bm25", "tfidf"):
        method = cfg["method"] if cfg["method"] in ("bm25", "tfidf") else "bm25"
    all_results = eng.search(q, None, method) if q else []
    domains = sorted({urlparse(d["url"]).netloc.lower() for d in eng.docs.values()
                      if d.get("url") and urlparse(d["url"]).netloc})
    if domain:
        all_results = [r for r in all_results if urlparse(r["url"]).netloc.lower() == domain]
    total = len(all_results)
    pages = max(1, math.ceil(total / PAGE_SIZE))
    page = min(page, pages)
    results = all_results[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]
    elapsed = (__import__("time").perf_counter() - started) * 1000
    response = make_response(render_page(q, method, results, total if q else eng.N,
                                         elapsed, page, pages, domain, domains))
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/health")
def health():
    eng, _ = get_engine()
    return {"status": "ok" if eng is not None else "index_missing_or_invalid",
            "documents": eng.N if eng is not None else 0}
