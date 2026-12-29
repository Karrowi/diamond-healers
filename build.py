"""Fetches the Hyjal speed kills and writes site/index.html. Run by GitHub Actions."""
import json, os, runpy
import forever_dashboard as d

d.creds = lambda: [os.environ["WCL_ID"].strip(), os.environ["WCL_SECRET"].strip()]
zone = [z for z in d.cached("bosses", 86400, d.bosses) if "Hyjal" in z["name"]][0]
data, kept = {}, []
for e in zone["encounters"]:
    print("Reading", e["name"], flush=True)
    result = d.boss(e["id"])  # stops the run at the hourly limit, so the old page stays up
    if any(p["role"] == "healers" for k in result["kills"] for p in k["players"]):
        result["kills"] = [k for k in result["kills"] if any(p["role"] == "healers" for p in k["players"])]
        data["/api/boss?id=%d" % e["id"]] = result
        kept.append(e)
if not kept:
    raise SystemExit("No kills found")
data["/api/bosses"] = [{"name": zone["name"], "encounters": kept}]
with open("data.json", "w") as f:
    json.dump(data, f)
try:
    d.spike_data()
except Exception as err:
    print("Spike data skipped:", err)
os.makedirs("site", exist_ok=True)
runpy.run_path("page.py")
