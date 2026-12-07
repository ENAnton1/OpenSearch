import json, time
from collections import deque
from urllib.parse import urljoin, urldefrag, urlparse, urlunparse
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup

SKIP = (".jpg",".jpeg",".png",".gif",".svg",".pdf",".zip",".mp4",".mp3",".css",".js",".ico",".webp")

def normalize(url):
    p = urlparse(url)
    if p.scheme not in ("http","https") or not p.netloc: return None
    return urlunparse((p.scheme.lower(),p.netloc.lower(),p.path or "/", "", "", ""))

def extract(page_html, url):
    soup = BeautifulSoup(page_html, "html.parser")
    for n in soup(["script","style","noscript","svg","nav","footer","header"]): n.decompose()
    title_node = soup.find("title") or soup.find("h1")
    title = title_node.get_text(" ",strip=True) if title_node else url
    root = soup.find("main") or soup.find("article") or soup.body or soup
    text = " ".join(root.stripped_strings)
    links = []
    for a in root.find_all("a",href=True):
        link = normalize(urljoin(url,a["href"]))
        if link and not urlparse(link).path.lower().endswith(SKIP): links.append(link)
    return title[:300], text[:12000], links

def crawl(max_pages=120, delay=1.0, out="documents.json", seeds=None,
          user_agent="OpenSearchStudentBot/1.0 (replace-with-contact)"):
    seeds = seeds or ["https://en.wikipedia.org/wiki/Search_engine"]
    seeds = [normalize(s) for s in seeds]
    seeds = [s for s in seeds if s]
    hosts = {urlparse(s).netloc for s in seeds}
    if not seeds: raise ValueError("At least one valid http(s) seed URL is required.")
    session = requests.Session()
    session.headers.update({"User-Agent":user_agent})
    robots, last = {}, {}
    def can_fetch(url):
        host = urlparse(url).netloc
        if host not in robots:
            rp = RobotFileParser()
            robots_url = "{}://{}/robots.txt".format(urlparse(url).scheme,host)
            try:
                response = session.get(robots_url,timeout=10)
                if response.status_code == 200: rp.parse(response.text.splitlines())
                else: rp.parse(["User-agent: *","Allow: /"])
            except requests.RequestException: rp.parse(["User-agent: *","Disallow: /"])
            robots[host] = rp
        return robots[host].can_fetch(user_agent,url)
    queue, seen, docs = deque(seeds), set(seeds), []
    while queue and len(docs) < max_pages:
        url = queue.popleft()
        if urlparse(url).netloc not in hosts or not can_fetch(url): continue
        host = urlparse(url).netloc
        wait = delay-(time.time()-last.get(host,0))
        if wait > 0: time.sleep(wait)
        try:
            response = session.get(url,timeout=15); last[host] = time.time()
            if response.status_code != 200 or "text/html" not in response.headers.get("Content-Type","").lower(): continue
        except requests.RequestException as exc:
            print("skip",url,exc); continue
        title, body, links = extract(response.text,url)
        if len(body) >= 250:
            docs.append({"id":len(docs),"url":url,"title":title,"text":body})
            print("[{}/{}] {}".format(len(docs),max_pages,title))
        for link in links:
            if urlparse(link).netloc in hosts and link not in seen:
                seen.add(link); queue.append(link)
    with open(out,"w",encoding="utf-8") as f: json.dump(docs,f,ensure_ascii=False,indent=2)
    print("Saved {} documents across {} host(s)".format(len(docs),len(hosts)))
    return docs

if __name__ == "__main__": crawl()
