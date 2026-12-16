import json, re, time, html, urllib.parse, urllib.request, datetime, pathlib
OUT = pathlib.Path("docs/jobs.json")
COMPANIES = pathlib.Path("companies.txt")
KW_TITLE = re.compile(r"(front.?end|full.?stack|product engineer|react|next\.?js|typescript|web engineer|ui engineer)", re.I)
SENIOR = re.compile(r"(senior|staff|lead|principal|sr\.)", re.I)
SKILLS = ["react","typescript","next.js","node","ai","llm","supabase","design system","accessib","ci/cd","product"]
PLACE = re.compile(r"(berlin|remote|germany|deutschland|europe|emea|dach|worldwide|anywhere)", re.I)
EU_OK = re.compile(r"(europe|emea|germany|deutschland|berlin|dach|eu\b|worldwide|anywhere|global)", re.I)
NON_EU = re.compile(r"(united states|\busa?\b|canada|latam|latin america|india|apac|brazil|mexico|australia)", re.I)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "jobboard-personal/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)

def clean(t):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(t or "")))[:4000]

def iso_ms(ms):
    return datetime.datetime.fromtimestamp(ms / 1000).date().isoformat()

def greenhouse(slug):
    try: d = get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    except Exception: d = get(f"https://boards-api.eu.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    for j in d.get("jobs", []):
        loc = (j.get("location") or {}).get("name", "")
        yield dict(source="Greenhouse", id=f"gh-{slug}-{j['id']}", title=j["title"], company=slug,
            location=loc, remote="remote" in loc.lower(), url=j["absolute_url"],
            posted=(j.get("updated_at") or "")[:10], text=clean(j.get("content")))

def lever(slug):
    try: d = get(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    except Exception: d = get(f"https://api.eu.lever.co/v0/postings/{slug}?mode=json")
    for j in d:
        cat = j.get("categories") or {}
        loc = cat.get("location") or ""
        if cat.get("allLocations"): loc = " / ".join(cat["allLocations"])
        yield dict(source="Lever", id=f"lv-{slug}-{j['id']}", title=j["text"], company=slug,
            location=loc, remote=(j.get("workplaceType") == "remote") or "remote" in loc.lower(),
            url=j["hostedUrl"], posted=iso_ms(j["createdAt"]) if j.get("createdAt") else "",
            text=clean(j.get("descriptionPlain") or j.get("description")))

def ashby(slug):
    d = get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true")
    for j in d.get("jobs", []):
        if j.get("isListed") is False: continue
        loc = j.get("location") or ""
        yield dict(source="Ashby", id=f"ab-{slug}-{j['id']}", title=j["title"], company=slug,
            location=loc, remote=bool(j.get("isRemote")) or "remote" in loc.lower(),
            url=j.get("jobUrl") or j.get("applyUrl"), posted=(j.get("publishedAt") or "")[:10],
            text=clean(j.get("descriptionPlain") or j.get("descriptionHtml")))

ATS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}

def from_ats():
    if not COMPANIES.exists(): return []
    out = []
    for line in COMPANIES.read_text().splitlines():
        line = line.split("#")[0].strip()
        if ":" not in line: continue
        kind, slug = [x.strip().lower() for x in line.split(":", 1)]
        fn = ATS.get(kind)
        if not fn: print("unknown ATS", line); continue
        try:
            jobs = [j for j in fn(slug) if KW_TITLE.search(j["title"])]
            out += jobs
            print(f"{kind}:{slug} -> {len(jobs)} matching")
        except Exception as e:
            print(f"{kind}:{slug} failed: {e}")
        time.sleep(1)
    return out

def arbeitnow():
    jobs = []
    for page in range(1, 6):
        try: d = get(f"https://www.arbeitnow.com/api/job-board-api?page={page}")
        except Exception as e: print("arbeitnow", e); break
        for j in d.get("data", []):
            jobs.append(dict(source="Arbeitnow", id="an-"+j["slug"], title=j["title"], company=j["company_name"],
                location=j.get("location",""), remote=bool(j.get("remote")), url=j["url"],
                posted=datetime.datetime.fromtimestamp(j["created_at"]).date().isoformat(), text=clean(j.get("description"))))
        time.sleep(1)
    return jobs

def remotive():
    jobs = []
    for q in ["react", "frontend", "full stack", "typescript"]:
        try: d = get("https://remotive.com/api/remote-jobs?category=software-dev&search="+urllib.parse.quote(q))
        except Exception as e: print("remotive", e); continue
        for j in d.get("jobs", []):
            jobs.append(dict(source="Remotive", id="rm-%s" % j["id"], title=j["title"], company=j["company_name"],
                location=j.get("candidate_required_location",""), remote=True, url=j["url"],
                posted=j["publication_date"][:10], text=clean(j.get("description"))))
        time.sleep(1)
    return jobs

def li_people(company, kind):
    q = {"hm": f'"{company}" "engineering manager" OR "head of engineering" OR "VP Engineering" OR "CTO"',
         "rec": f'"{company}" recruiter OR "talent acquisition"'}[kind]
    return "https://www.linkedin.com/search/results/people/?keywords=" + urllib.parse.quote(q)

def score(j):
    t = (j["title"]+" "+j["text"]).lower(); s = 0
    s += 30 if SENIOR.search(j["title"]) else 0
    s += sum(6 for k in SKILLS if k in t)
    s += 15 if "berlin" in j["location"].lower() else 0
    s += 10 if j["remote"] else 0
    return min(s, 100)

def keep(j):
    if not KW_TITLE.search(j["title"]): return False
    loc = j["location"]
    if "berlin" in loc.lower(): return True
    if not j["remote"]: return False
    if NON_EU.search(loc) and not EU_OK.search(loc): return False
    return True

def norm(s): return re.sub(r"[^a-z0-9]", "", s.lower())

def main():
    old = json.load(open(OUT)) if OUT.exists() else {"jobs": []}
    seen = {j["id"]: j for j in old["jobs"]}
    keys = {norm(j["company"]) + norm(j["title"]): j["id"] for j in seen.values()}
    today = datetime.date.today().isoformat()
    for j in from_ats() + arbeitnow() + remotive():
        if not keep(j) or not j.get("url"): continue
        key = norm(j["company"]) + norm(j["title"])
        if key in keys and keys[key] != j["id"]: continue
        j["score"] = score(j); j.pop("text")
        j["hiring_manager_search"] = li_people(j["company"], "hm")
        j["recruiter_search"] = li_people(j["company"], "rec")
        prev = seen.get(j["id"], {})
        j["first_seen"] = prev.get("first_seen", today)
        j["status"] = prev.get("status", "new")
        j["posted"] = j["posted"] or today
        seen[j["id"]] = j; keys[key] = j["id"]
    cutoff = (datetime.date.today() - datetime.timedelta(days=45)).isoformat()
    jobs = [j for j in seen.values() if j.get("posted", today) >= cutoff or j.get("manual")]
    jobs.sort(key=lambda j: (-j.get("score", 0), j.get("posted", "")))
    json.dump({"updated": datetime.datetime.now().isoformat(timespec="minutes"), "jobs": jobs}, open(OUT, "w"), indent=1, ensure_ascii=False)
    print(len(jobs), "jobs")

main()
