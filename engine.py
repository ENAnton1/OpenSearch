"""الخطوات 2 → 8: المعالجة، الـ inverted index، TF-IDF، الاستعلام، التشابه، الترتيب، النتائج."""
import math
import re
from collections import Counter, defaultdict

from nltk.stem import PorterStemmer

# ---------------------------------------------------------------- الخطوة 2: Preprocessing
STOP_WORDS = set("""
a about above after again against all am an and any are as at be because been before being below
between both but by can did do does doing down during each few for from further had has have having
he her here hers him his how i if in into is it its itself just me more most my no nor not of off on
once only or other our out over own same she should so some such than that the their them then there
these they this those through to too under until up very was we were what when where which while who
whom why will with you your also may one two can could would
""".split())

_stemmer = PorterStemmer()
TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def preprocess(text, stem=True, stop=True):
    """tokenization -> lowercase (normalization) -> stop words -> stemming."""
    tokens = TOKEN_RE.findall(text.lower())
    if stop:
        tokens = [t for t in tokens if t not in STOP_WORDS]
    if stem:
        tokens = [_stemmer.stem(t) if t.isascii() else t for t in tokens]
    return tokens


# ---------------------------------------------------------------- محرك البحث
class SearchEngine:
    def __init__(self, docs, stem=True, stop=True, title_boost=1):
        self.docs = {d["id"]: d for d in docs}
        self.stem, self.stop, self.title_boost = stem, stop, title_boost
        self.N = len(docs)
        self.build_index()
        self.build_vectors()

    def tokens(self, text):
        return preprocess(text, self.stem, self.stop)

    # ------------------------------------------------ الخطوة 3: Inverted index  term -> {doc_id: tf}
    def build_index(self):
        self.index = defaultdict(dict)
        self.doc_len = {}
        for d in self.docs.values():
            # title_boost: العنوان بيتكرر عشان يبقى وزنه أعلى (field weighting)
            toks = self.tokens(d["title"]) * self.title_boost + self.tokens(d["text"])
            self.doc_len[d["id"]] = len(toks)
            for term, tf in Counter(toks).items():
                self.index[term][d["id"]] = tf
        self.avgdl = sum(self.doc_len.values()) / max(self.N, 1)

    # ------------------------------------------------ الخطوة 4: TF-IDF  w = (1+log tf) * log(N/df)
    def idf(self, term):
        return math.log(self.N / len(self.index[term]))

    def build_vectors(self):
        self.vectors = defaultdict(dict)       # doc_id -> {term: weight}
        for term, postings in self.index.items():
            idf = self.idf(term)
            for doc_id, tf in postings.items():
                self.vectors[doc_id][term] = (1 + math.log(tf)) * idf
        self.norms = {d: math.sqrt(sum(w * w for w in v.values())) or 1.0
                      for d, v in self.vectors.items()}

    # ------------------------------------------------ الخطوة 5: معالجة الاستعلام -> vector
    def query_vector(self, query):
        counts = Counter(t for t in self.tokens(query) if t in self.index)
        return {t: (1 + math.log(tf)) * self.idf(t) for t, tf in counts.items()}

    # ------------------------------------------------ الخطوة 6: التشابه
    def cosine_scores(self, query):
        q = self.query_vector(query)
        q_norm = math.sqrt(sum(w * w for w in q.values())) or 1.0
        scores = defaultdict(float)
        for term, wq in q.items():                 # بنمشي على الـ postings بس (أسرع من المقارنة بكل المستندات)
            idf = self.idf(term)
            for doc_id, tf in self.index[term].items():
                scores[doc_id] += wq * (1 + math.log(tf)) * idf
        return {d: s / (self.norms[d] * q_norm) for d, s in scores.items()}

    def bm25_scores(self, query, k1=1.5, b=0.75):
        scores = defaultdict(float)
        for term in set(t for t in self.tokens(query) if t in self.index):
            df = len(self.index[term])
            idf = math.log((self.N - df + 0.5) / (df + 0.5) + 1)
            for doc_id, tf in self.index[term].items():
                norm = tf + k1 * (1 - b + b * self.doc_len[doc_id] / self.avgdl)
                scores[doc_id] += idf * tf * (k1 + 1) / norm
        return dict(scores)

    # ------------------------------------------------ الخطوة 7 + 8: الترتيب + أعلى X نتائج
    def search(self, query, top_k=10, method="tfidf"):
        scores = self.bm25_scores(query) if method == "bm25" else self.cosine_scores(query)
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)  # ترتيب تنازلي
        if top_k:
            ranked = ranked[:top_k]
        results = []
        for rank, (doc_id, score) in enumerate(ranked, 1):
            d = self.docs[doc_id]
            results.append({"rank": rank, "id": doc_id, "score": round(score, 4),
                            "title": d["title"], "url": d["url"],
                            "snippet": self.snippet(d["text"], query)})
        return results

    def snippet(self, text, query, size=200):
        """بنختار الجملة اللي فيها أكتر كلمات من الاستعلام."""
        q_terms = set(self.tokens(query))
        best, best_hits = text[:size], 0
        for sent in re.split(r"(?<=[.!?])\s+", text):
            hits = len(q_terms & set(self.tokens(sent)))
            if hits > best_hits:
                best, best_hits = sent, hits
        return best[:size] + ("..." if len(best) > size else "")

