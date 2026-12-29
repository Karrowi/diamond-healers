"""Fetches the Hyjal speed kills and writes site/index.html. Run by GitHub Actions."""
import json, os, runpy, shutil, time
import forever_dashboard as d

d.creds = lambda: [os.environ["WCL_ID"].strip(), os.environ["WCL_SECRET"].strip()]
WAIT = 6 * 3600
SAVED, SPIKES, STAMP = "wcl_cache/data.json", "wcl_cache/spikes.json", "wcl_cache/updated.txt"

def fetch():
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
    try:
        d.spike_data()
    except Exception as err:
        print("Spike data skipped:", err)
    with open(SAVED, "w") as f:
        json.dump(data, f)
    if os.path.exists("hyjal_spikes.json"):
        shutil.copy("hyjal_spikes.json", SPIKES)
    with open(STAMP, "w") as f:
        f.write(str(int(time.time())))

last = int(open(STAMP).read()) if os.path.exists(STAMP) else 0
rebuild = os.environ.get("REBUILD_ONLY") == "true"
if rebuild and not os.path.exists(SAVED):
    raise SystemExit("No saved logs yet. Run the workflow once with 'Rebuild only' unticked.")
if rebuild or (time.time() - last < WAIT and os.path.exists(SAVED)):
    print("Rebuilding from saved logs. Warcraft Logs is not contacted.")
else:
    fetch()
    last = int(open(STAMP).read())
shutil.copy(SAVED, "data.json")
if os.path.exists(SPIKES):
    shutil.copy(SPIKES, "hyjal_spikes.json")
os.environ["DATA_TIME"] = str(last)
os.makedirs("site", exist_ok=True)
runpy.run_path("page.py")
