import json, re, time, urllib.parse, urllib.request, datetime, pathlib
OUT = pathlib.Path("docs/jobs.json")
KW_TITLE = re.compile(r"(front.?end|full.?stack|product engineer|react|next\.?js|typescript|web engineer|ui engineer)", re.I)
SENIOR = re.compile(r"(senior|staff|lead|principal|sr\.)", re.I)
SKILLS = ["react","typescript","next.js","node","ai","llm","supabase","design system","accessib","ci/cd","product"]
PLACE = re.compile(r"(berlin|remote|germany|deutschland|europe|emea|dach|worldwide|anywhere)", re.I)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "jobboard-personal/1.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)

def arbeitnow():
    jobs = []
    for page in range(1, 6):
        try: d = get(f"https://www.arbeitnow.com/api/job-board-api?page={page}")
        except Exception as e: print("arbeitnow", e); break
        for j in d.get("data", []):
            jobs.append(dict(source="Arbeitnow", id="an-"+j["slug"], title=j["title"], company=j["company_name"],
                location=j.get("location",""), remote=bool(j.get("remote")), url=j["url"],
                posted=datetime.datetime.fromtimestamp(j["created_at"]).date().isoformat(),
                text=re.sub("<[^>]+>"," ",j.get("description",""))[:4000]))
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
                posted=j["publication_date"][:10], text=re.sub("<[^>]+>"," ",j.get("description",""))[:4000]))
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
    if not (j["remote"] or PLACE.search(j["location"])): return False
    return "berlin" in j["location"].lower() or j["remote"]

def main():
    old = json.load(open(OUT)) if OUT.exists() else {"jobs": []}
    seen = {j["id"]: j for j in old["jobs"]}
    today = datetime.date.today().isoformat()
    for j in arbeitnow() + remotive():
        if not keep(j): continue
        j["score"] = score(j); j.pop("text")
        j["hiring_manager_search"] = li_people(j["company"], "hm")
        j["recruiter_search"] = li_people(j["company"], "rec")
        if j["id"] in seen:
            j["first_seen"] = seen[j["id"]].get("first_seen", today)
            j["status"] = seen[j["id"]].get("status", "new")
        else:
            j["first_seen"] = today; j["status"] = "new"
        seen[j["id"]] = j
    cutoff = (datetime.date.today() - datetime.timedelta(days=45)).isoformat()
    jobs = [j for j in seen.values() if j.get("posted", today) >= cutoff or j.get("manual")]
    jobs.sort(key=lambda j: (-j.get("score", 0), j.get("posted", "")))
    json.dump({"updated": datetime.datetime.now().isoformat(timespec="minutes"), "jobs": jobs}, open(OUT, "w"), indent=1, ensure_ascii=False)
    print(len(jobs), "jobs")

main()
