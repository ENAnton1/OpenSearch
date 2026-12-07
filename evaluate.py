"""الخطوة 9 (التقييم) + الخطوة 10 (التحسين)."""
import json
import os
import re

from engine import SearchEngine

QUERIES = [
    "search engine ranking", "neural network learning", "pyramids of ancient egypt",
    "football world cup", "black hole gravity", "planets of the solar system",
    "python programming language", "world war two battles",
    "climate change global warming", "plant photosynthesis energy",
]

# أنماط الموضوع لكل استعلام: بنستخدمها في الحكم التلقائي (مستقلة عن الـ stemming والـ TF-IDF)
TOPIC_PATTERNS = {
    "search engine ranking": r"search engine|ranking|information retrieval|pagerank|web search",
    "neural network learning": r"neural network|deep learning|machine learning|perceptron|backpropagation",
    "pyramids of ancient egypt": r"pyramid|pharaoh|ancient egypt|giza|nile|sphinx",
    "football world cup": r"world cup|fifa|football|soccer",
    "black hole gravity": r"black hole|gravity|gravitation|event horizon|relativity",
    "planets of the solar system": r"solar system|planet|jupiter|saturn|mars|venus|mercury|neptune|uranus",
    "python programming language": r"python|programming language|interpreter|guido",
    "world war two battles": r"world war ii|world war 2|second world war|battle|wehrmacht|allies",
    "climate change global warming": r"climate change|global warming|greenhouse|carbon dioxide|emissions",
    "plant photosynthesis energy": r"photosynthesis|chlorophyll|chloroplast|glucose|sunlight",
}


def auto_relevant(doc, query, min_hits=8, per_1000=2.0):
    """حكم تلقائي مبسّط (silver judgments): المستند مناسب لو العنوان فيه موضوع الاستعلام،
    أو لو كلمات الموضوع بتتكرر بكثافة كفاية في النص."""
    pat = TOPIC_PATTERNS.get(query)
    if not pat:
        return 0
    rx = re.compile(pat, re.I)
    if rx.search(doc["title"]):
        return 1
    text = doc["text"]
    hits = len(rx.findall(text))
    density = hits / max(len(text.split()), 1) * 1000
    return 1 if hits >= min_hits and density >= per_1000 else 0


# 3+ إعدادات للمقارنة (الخطوة 10)
CONFIGS = [
    dict(name="A: no stem, no stop, tfidf", stem=False, stop=False, title_boost=1, method="tfidf"),
    dict(name="B: stop only, tfidf",        stem=False, stop=True,  title_boost=1, method="tfidf"),
    dict(name="C: stem + stop, tfidf",      stem=True,  stop=True,  title_boost=1, method="tfidf"),
    dict(name="D: stem + stop + title x3",  stem=True,  stop=True,  title_boost=3, method="tfidf"),
    dict(name="E: stem + stop + title x3, BM25", stem=True, stop=True, title_boost=3, method="bm25"),
]


# ------------------------------------------------------------ المقاييس
def precision_at_k(ranked, relevant, k):
    return sum(1 for d in ranked[:k] if d in relevant) / k


def recall_at_k(ranked, relevant, k):
    return sum(1 for d in ranked[:k] if d in relevant) / len(relevant) if relevant else 0.0


def average_precision(ranked, relevant):
    hits, total = 0, 0.0
    for i, d in enumerate(ranked, 1):
        if d in relevant:
            hits += 1
            total += hits / i
    return total / len(relevant) if relevant else 0.0


def reciprocal_rank(ranked, relevant):
    for i, d in enumerate(ranked, 1):
        if d in relevant:
            return 1 / i
    return 0.0


# ------------------------------------------------------------ الـ judgments
def make_template(docs, path="qrels.json", pool_k=10, auto=True):
    """بيعمل ملف فيه أعلى نتايج لكل استعلام (من كل الإعدادات) وانت بتغيّر relevant لـ 1 أو 0 يدويًا."""
    engines = [(c, SearchEngine(docs, c["stem"], c["stop"], c["title_boost"])) for c in CONFIGS]
    qrels = {}
    for q in QUERIES:
        pool = {}
        for c, e in engines:
            for r in e.search(q, pool_k, c["method"]):
                pool[r["id"]] = r["title"]
        qrels[q] = [{"id": i, "title": t,
                     "relevant": auto_relevant(docs[i], q) if auto else 0}
                    for i, t in pool.items()]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(qrels, f, ensure_ascii=False, indent=1)
    print(f"Template saved to {path}. " + ("الأحكام اتعملت تلقائيًا - راجعها وعدّل relevant (1/0) لو محتاج." if auto else "افتحه وغيّر relevant لـ 1 للمستندات المناسبة."))


def load_qrels(path="qrels.json"):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    return {q: {x["id"] for x in items if x["relevant"] == 1} for q, items in raw.items()}


# ------------------------------------------------------------ التقييم + التحسين
def evaluate(docs, qrels, config, ks=(5, 10)):
    e = SearchEngine(docs, config["stem"], config["stop"], config["title_boost"])
    rows = {f"P@{k}": [] for k in ks}
    rows.update({"Recall": [], "AP": [], "RR": []})
    for q, rel in qrels.items():
        if not rel:
            continue                      # استعلام مفيهوش مستندات مناسبة منقدرش نقيّمه
        ranked = [r["id"] for r in e.search(q, top_k=None, method=config["method"])]
        for k in ks:
            rows[f"P@{k}"].append(precision_at_k(ranked, rel, k))
        rows["Recall"].append(recall_at_k(ranked, rel, 10))
        rows["AP"].append(average_precision(ranked, rel))
        rows["RR"].append(reciprocal_rank(ranked, rel))
    n = max(len(rows["AP"]), 1)
    out = {m: sum(v) / n for m, v in rows.items()}
    out["MAP"], out["MRR"] = out.pop("AP"), out.pop("RR")
    return out


def optimize(docs, path="qrels.json"):
    qrels = load_qrels(path)
    if not any(qrels.values()):
        raise SystemExit("qrels.json مفيهوش أي مستند relevant=1، فكل المقاييس هتبقى صفر. "
                         "شغّل: python main.py eval --regen  أو عدّل الملف يدويًا.")
    results = []
    print(f"{'Setting':42} {'P@5':>6} {'P@10':>6} {'R@10':>7} {'MAP':>6} {'MRR':>6}")
    for c in CONFIGS:
        m = evaluate(docs, qrels, c)
        results.append((c, m))
        print(f"{c['name']:42} {m['P@5']:6.3f} {m['P@10']:6.3f} {m['Recall']:7.3f} {m['MAP']:6.3f} {m['MRR']:6.3f}")
    best = max(results, key=lambda x: x[1]["MAP"])
    print("\nBest setting (by MAP):", best[0]["name"])
    with open("best_config.json", "w") as f:
        json.dump(best[0], f, indent=1)
    return best[0]

