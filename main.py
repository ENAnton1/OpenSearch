import argparse, html, json, os, sys, time
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOCS_FILE, QRELS_FILE, BEST_FILE = (
    os.path.join(BASE_DIR, "documents.json"),
    os.path.join(BASE_DIR, "qrels.json"),
    os.path.join(BASE_DIR, "best_config.json"),
)
SEEDS_FILE = os.path.join(BASE_DIR, "seeds.txt")
DEFAULT_CFG = dict(stem=True, stop=True, title_boost=3, method="bm25")
PAGE_SIZE = 10

def load_docs():
    if not os.path.exists(DOCS_FILE):
        sys.exit("documents.json مش موجود. شغّل crawl الأول.")
    with open(DOCS_FILE, encoding="utf-8") as f:
        return json.load(f)

def load_config():
    if os.path.exists(BEST_FILE):
        with open(BEST_FILE, encoding="utf-8") as f:
            cfg = json.load(f)
        return {k: cfg.get(k, v) for k, v in DEFAULT_CFG.items()}
    return dict(DEFAULT_CFG)

def build_engine():
    from engine import SearchEngine
    cfg = load_config()
    return SearchEngine(load_docs(), cfg["stem"], cfg["stop"], cfg["title_boost"]), cfg

def cmd_crawl(a):
    from crawler import crawl
    if a.seed:
        seeds = a.seed
    else:
        with open(SEEDS_FILE, encoding="utf-8") as f:
            seeds = [line.strip() for line in f if line.strip() and not line.lstrip().startswith("#")]
    crawl(a.pages, a.delay, DOCS_FILE, seeds, a.user_agent)

def cmd_search(a):
    eng, cfg = build_engine()
    method = a.method or cfg["method"]
    if a.query:
        for r in eng.search(" ".join(a.query), a.k, method):
            print(f"#{r['rank']} {r['title']}\\n{r['url']}\\n{r['snippet']}\\n")
    else:
        while True:
            q = input("search> ").strip()
            if q.lower() in ("exit", "quit", "q"): break
            if q:
                for r in eng.search(q, a.k, method): print(r["title"], r["url"], r["snippet"])

def cmd_eval(a):
    import evaluate as ev
    docs = load_docs()
    if a.regen or not os.path.exists(QRELS_FILE): ev.make_template(docs, QRELS_FILE)
    ev.optimize(docs, QRELS_FILE)

def cmd_serve(a):
    from app import app
    print("Serving Flask app on {}:{}".format(a.host, a.port))
    app.run(host=a.host, port=a.port, debug=False, threaded=True)


def main():
    p = argparse.ArgumentParser(description="OpenSearch mini search engine")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crawl")
    c.add_argument("--pages", type=int, default=120); c.add_argument("--delay", type=float, default=1.0)
    c.add_argument("--seed", action="append"); c.add_argument("--user-agent", default="OpenSearchStudentBot/1.0 (replace-with-contact)")
    c.set_defaults(f=cmd_crawl)
    s = sub.add_parser("search"); s.add_argument("query", nargs="*"); s.add_argument("-k", type=int, default=5)
    s.add_argument("--method", choices=["tfidf", "bm25"]); s.set_defaults(f=cmd_search)
    e = sub.add_parser("eval"); e.add_argument("--regen", action="store_true"); e.set_defaults(f=cmd_eval)
    v = sub.add_parser("serve"); v.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    v.add_argument("--host", default="127.0.0.1"); v.set_defaults(f=cmd_serve)
    a = p.parse_args(); a.f(a)

if __name__ == "__main__": main()
