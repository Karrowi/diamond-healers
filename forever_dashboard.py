#!/usr/bin/env python3
"""WoW Forever healer dashboard. Run: python forever_dashboard.py  (Python 3.8+, no installs)"""
import base64, json, os, sys, time, webbrowser, urllib.request, urllib.parse, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API = "https://www.warcraftlogs.com/api/v2/client"
TOKEN = "https://www.warcraftlogs.com/oauth/token"
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "wcl_cache")
KEY = os.path.join(HERE, "wcl_key.json")
os.makedirs(CACHE, exist_ok=True)
tok = None

def creds():
    if os.path.exists(KEY):
        return json.load(open(KEY))
    c = [input("Client ID: ").strip(), input("Client secret: ").strip()]
    json.dump(c, open(KEY, "w"))
    return c

def post(url, data, headers):
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

def gql(query):
    global tok
    try:
        if not tok:
            auth = base64.b64encode(":".join(creds()).encode()).decode()
            tok = post(TOKEN, b"grant_type=client_credentials", {"Authorization": "Basic " + auth})["access_token"]
        r = post(API, json.dumps({"query": query}).encode(),
                 {"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise RuntimeError("Hourly API limit reached. Cached kills are safe; try again later.")
        raise RuntimeError("Warcraft Logs returned %s: %s" % (e.code, e.read().decode()[:300]))
    if r.get("errors"):
        raise RuntimeError(r["errors"][0]["message"])
    return r["data"]

def cached(name, maxage, make):
    p = os.path.join(CACHE, name + ".json")
    if os.path.exists(p) and (maxage is None or time.time() - os.path.getmtime(p) < maxage):
        return json.load(open(p))
    v = make()
    json.dump(v, open(p, "w"))
    return v

def bosses():
    q = "{worldData{" + " ".join("z%d:zone(id:%d){name encounters{id name}}" % (z, z) for z in (3002, 3003, 3001)) + "}}"
    return [z for z in gql(q)["worldData"].values() if z]

def fetch_kill(code, fight):
    args = "fightIDs:[%d]" % fight
    q = ('{reportData{report(code:%s){p:playerDetails(%s) h:table(%s,dataType:Healing) '
         'd:table(%s,dataType:DamageTaken) x:table(%s,dataType:Deaths)}}}') % (json.dumps(code), args, args, args, args)
    r = gql(q)["reportData"]["report"]
    roles = r["p"]["data"]["playerDetails"]
    heal = {e["id"]: e for e in r["h"]["data"]["entries"]}
    dmg = {e["id"]: e.get("total", 0) for e in r["d"]["data"]["entries"]}
    players = []
    for role in ("tanks", "healers", "dps"):
        for m in (roles or {}).get(role, []):
            h = heal.get(m["id"], {})
            specs = m.get("specs") or []
            spec = specs[0] if specs else ""
            if isinstance(spec, dict):
                spec = spec.get("spec", "")
            players.append({"name": m["name"], "role": role, "spec": (spec + " " + m.get("type", "")).strip(),
                            "heal": h.get("total", 0), "over": h.get("overheal", 0), "taken": dmg.get(m["id"], 0)})
    if not players:
        raise ValueError("no player details")
    return {"players": players, "deaths": len(r["x"]["data"]["entries"])}

def boss(eid):
    def ranks():
        q = "{worldData{encounter(id:%d){fightRankings(metric:speed)}}}" % eid
        j = gql(q)["worldData"]["encounter"]["fightRankings"]
        if j.get("error"):
            raise RuntimeError(j["error"])
        return j.get("rankings", [])[:25]
    kills, skipped = [], 0
    for i, k in enumerate(cached("rank_%d" % eid, 900, ranks)):
        try:
            code, fight = k["report"]["code"], int(k["report"]["fightID"])
            d = cached("kill_%s_%d" % (code, fight), None, lambda: fetch_kill(code, fight))
            d.update(rank=i + 1, secs=k["duration"] / 1000, guild=(k.get("guild") or {}).get("name") or "Unknown guild",
                     url="https://forever.warcraftlogs.com/reports/%s?fight=%d" % (code, fight))
            kills.append(d)
        except (KeyError, TypeError, ValueError):
            skipped += 1  # private or incomplete log
    return {"kills": kills, "skipped": skipped, "at": time.strftime("%H:%M")}

PAGE = r"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Forever healer count</title>
<meta name="claude:search" content="A WoW Forever raid dashboard showing healer counts, healing per spec and damage taken across speed kills, with tables per boss.">
<style>
:root{color-scheme:light dark;--bg:#f3f6f4;--fg:#14251f;--line:#c5d3cc;--hot:#14795a}
@media(prefers-color-scheme:dark){:root{--bg:#101c19;--fg:#e2eee8;--line:#2d463e;--hot:#5fdcae}}
body{font:15px/1.5 "Trebuchet MS",sans-serif;background:var(--bg);color:var(--fg);margin:auto;max-width:1100px;padding:16px}
select,button{font:inherit;padding:6px}
.big{font-size:4.5rem;font-weight:700;color:var(--hot);line-height:1}
.w{overflow-x:auto}table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid var(--line);padding:5px 8px;text-align:right;white-space:nowrap}
td:nth-child(2),th:nth-child(2){text-align:left}
tr[data-i]{cursor:pointer}a{color:var(--hot)}
</style>
<h1>Forever healer count</h1>
<select id="s" aria-label="Boss"></select> <button id="b">Scan all bosses</button>
<p id="note"></p><p id="st">Loading bosses</p><div id="all"></div><div id="out"></div>
<script>
const $=i=>document.getElementById(i),esc=s=>String(s).replace(/[&<>"]/g,c=>'&#'+c.charCodeAt(0)+';');
const sum=(a,f)=>a.reduce((t,x)=>t+f(x),0),med=a=>{a=[...a].sort((x,y)=>x-y);const m=a.length>>1;return a.length%2?a[m]:(a[m-1]+a[m])/2};
const n=v=>Math.round(v).toLocaleString(),time=s=>Math.floor(s/60)+':'+String(Math.round(s)%60).padStart(2,'0');
const table=(h,r)=>'<div class=w><table><tr>'+h.map(x=>'<th>'+x).join('')+r.join('')+'</table></div>';
const row=(c,a='')=>'<tr '+a+'>'+c.map(x=>'<td>'+x).join('');
let K=[];
async function get(u){if(window.DATA){if(!DATA[u])throw Error('This boss is not in the export');return DATA[u]}const r=await (await fetch(u)).json();if(r.error)throw Error(r.error);return r}
function stats(k){const P=k.players,H=P.filter(p=>p.role=='healers'),T=P.filter(p=>p.role=='tanks'),R=P.filter(p=>p.role!='tanks'),all=sum(P,p=>p.heal);
 return{...k,H,n:H.length,hps:all/k.secs,per:H.length?sum(H,p=>p.heal)/H.length/k.secs:0,
 tank:sum(T,p=>p.taken)/k.secs,raid:sum(R,p=>p.taken)/k.secs,tt:sum(T,p=>p.taken),rt:sum(R,p=>p.taken),
 off:all?1-sum(H,p=>p.heal)/all:0,over:sum(H,p=>p.over)/(sum(H,p=>p.heal+p.over)||1)}}
function why(b){const m=f=>med(K.map(f)),cmp=(label,v,mv,fmt)=>'<li>'+label+': <b>'+fmt(v)+'</b> (top-25 median '+fmt(mv)+', '+(v<mv?'lower':v>mv?'higher':'equal')+')';
 const pct=v=>Math.round(v*100)+'%';
 return '<ul>'+cmp('Raid damage taken per second, without tanks',b.raid,m(k=>k.raid),n)+cmp('Tank damage taken per second',b.tank,m(k=>k.tank),n)
 +cmp('Fight length (less time to run out of mana)',b.secs,m(k=>k.secs),time)+cmp('Healing per healer per second',b.per,m(k=>k.per),n)
 +cmp('Healing done by tanks and damage dealers',b.off,m(k=>k.off),pct)+cmp('Healer overhealing',b.over,m(k=>k.over),pct)+cmp('Deaths',b.deaths,m(k=>k.deaths),n)+'</ul>'}
function detail(k){$('kill').innerHTML='<h3>#'+k.rank+' '+esc(k.guild)+' <a href="'+k.url+'" target=_blank>open log</a></h3>'+
 table(['Role','Player','Spec','Healing','HPS','Overheal','Damage taken','DTPS'],[...k.players].sort((a,b)=>b.heal-a.heal).map(p=>row([p.role,esc(p.name),esc(p.spec),n(p.heal),n(p.heal/k.secs),Math.round(100*p.over/((p.heal+p.over)||1))+'%',n(p.taken),n(p.taken/k.secs)])))}
function show(d){K=d.kills.map(stats);if(!K.length){$('out').innerHTML='<p>No public kills with full data for this boss yet.';return}
 const valid=K.filter(k=>k.n);if(!valid.length){$('out').innerHTML='<p>No healers identified in these logs.';return}
 const low=Math.min(...valid.map(k=>k.n)),L=valid.filter(k=>k.n==low),clean=[...L].sort((a,b)=>a.deaths-b.deaths||a.secs-b.secs)[0];
 const need=med(K.map(k=>k.hps*(1-k.off))),each=med(valid.map(k=>k.per)),counts={},S={};
 valid.forEach(k=>{counts[k.n]=(counts[k.n]||0)+1;k.H.forEach(p=>(S[p.spec]=S[p.spec]||[]).push({p,k}))});
 $('out').innerHTML='<p class=big>'+low+'</p><p>Fewest healers in the top '+K.length+' speed kills, used in '+L.length+' of them. '+
 'Throughput check: the median healer load ('+n(need)+' HPS) divided by the median healer ('+n(each)+' HPS) suggests about '+Math.ceil(need/each-.05)+'. This is an estimate, not proof: mechanics, dispels and gear also matter.'+
 '<h2>Why '+low+' worked for '+esc(clean.guild)+' ('+clean.deaths+' deaths, '+time(clean.secs)+')</h2>'+why(clean)+
 '<h2>Healer counts used</h2>'+table(['Healers','Kills','Median time','Median deaths'],Object.keys(counts).map(c=>{const g=valid.filter(k=>k.n==c);return row([c,g.length,time(med(g.map(k=>k.secs))),med(g.map(k=>k.deaths))])}))+
 '<h2>Every healer spec</h2>'+table(['Uses','Spec','Avg healing per fight','Avg HPS','Overheal','In '+low+'-healer kills'],Object.entries(S).sort((a,b)=>b[1].length-a[1].length).map(([s,a])=>row([a.length,esc(s),n(sum(a,x=>x.p.heal)/a.length),n(sum(a,x=>x.p.heal/x.k.secs)/a.length),Math.round(100*sum(a,x=>x.p.over)/(sum(a,x=>x.p.heal+x.p.over)||1))+'%',a.filter(x=>x.k.n==low).length])))+
 '<h2>Top speed kills (select one for every player)</h2>'+table(['Rank','Guild','Time','Healers','Raid HPS','Tank taken','Tank DTPS','Others taken','Others DTPS','Deaths'],K.map((k,i)=>row([k.rank,esc(k.guild),time(k.secs),k.n,n(k.hps),n(k.tt),n(k.tank),n(k.rt),n(k.raid),k.deaths],'data-i='+i+' tabindex=0')))+'<div id=kill></div>';
 $('out').onclick=$('out').onkeydown=e=>{const r=e.target.closest('tr[data-i]');if(r&&(e.type=='click'||e.key=='Enter'))detail(K[r.dataset.i])}}
let seq=0;
async function load(){const id=$('s').value,me=++seq;$('st').textContent='Reading logs. The first load of a boss can take a minute.';
 try{const d=await get('/api/boss?id='+id);if(me!=seq)return;show(d);$('st').textContent=(window.DATA?'Saved snapshot from ':'Live, refreshes every 15 minutes. Updated ')+d.at+'. Skipped logs: '+d.skipped}
 catch(e){if(me==seq){$('st').textContent=e.message;$('out').innerHTML=''}}}
$('b').onclick=async()=>{const rows=[];$('b').disabled=true;
 try{for(const o of $('s').options){$('st').textContent='Scanning '+o.text;const d=await get('/api/boss?id='+o.value),c=d.kills.map(stats).filter(k=>k.n);
  const low=c.length?Math.min(...c.map(k=>k.n)):'-';rows.push(row([c.length,esc(o.text),low,c.length?med(c.map(k=>k.n)):'-']));
  $('all').innerHTML=table(['Kills','Boss','Fewest healers','Median healers'],rows)}$('st').textContent='Scan finished'}
 catch(e){$('st').textContent=e.message}$('b').disabled=false};
(async()=>{try{for(const z of await get('/api/bosses'))for(const e of z.encounters)$('s').add(new Option(z.name+': '+e.name,e.id));
 $('s').onchange=load;load();setInterval(load,900000)}catch(e){$('st').textContent=e.message}})();
</script>"""

def snapshot(data, note="", out="forever_report.html"):
    js = json.dumps(data).replace("<", "\\u003c")
    html = PAGE.replace("<script>", "<script>window.DATA=%s</script>\n<script>" % js, 1)
    html = html.replace('<p id="note"></p>', '<p id="note"><b>%s</b></p>' % note)
    with open(os.path.join(HERE, out), "w", encoding="utf-8") as f:
        f.write(html)

def export():
    zones, data = cached("bosses", 86400, bosses), {}
    done = []
    try:
        for z in zones:
            kept = []
            done.append({"name": z["name"], "encounters": kept})
            for e in z["encounters"]:
                print("Reading", e["name"])
                data["/api/boss?id=%d" % e["id"]] = boss(e["id"])
                kept.append(e)
    except RuntimeError as err:
        print("Stopped early:", err)
    data["/api/bosses"] = done
    snapshot(data)
    print("Wrote forever_report.html")

def all_events(code, fight, kind, start, end):
    out, at = [], start
    while at is not None:
        q = ('{reportData{report(code:%s){events(fightIDs:[%d],dataType:%s,startTime:%f,endTime:%f,limit:10000)'
             '{data nextPageTimestamp}}}}') % (json.dumps(code), fight, kind, at, end)
        r = gql(q)["reportData"]["report"]["events"]
        out += r["data"]
        at = r["nextPageTimestamp"]
    return out

def fight_detail(code, fight):
    q = ('{reportData{report(code:%s){masterData{abilities{gameID name}} fights(fightIDs:[%d]){startTime endTime} '
         'p:playerDetails(fightIDs:[%d])}}}') % (json.dumps(code), fight, fight)
    r = gql(q)["reportData"]["report"]
    start, end = r["fights"][0]["startTime"], r["fights"][0]["endTime"]
    names = {a["gameID"]: a["name"] for a in r["masterData"]["abilities"]}
    roles = r["p"]["data"]["playerDetails"]
    tanks = {m["id"] for m in roles.get("tanks", [])}
    friends = {m["id"] for group in roles.values() for m in group}
    healers = {}
    for m in roles.get("healers", []):
        spec = (m.get("specs") or [""])[0]
        if isinstance(spec, dict):
            spec = spec.get("spec", "")
        healers[m["id"]] = (spec + " " + m.get("type", "")).strip()
    n = int((end - start) / 1000) + 1
    d = {"tank": [0] * n, "raid": [0] * n, "src": {}, "ab": {}, "heal": {}, "hit": 0}
    for e in all_events(code, fight, "DamageTaken", start, end):
        t, amount = e.get("targetID"), e.get("amount", 0) + e.get("absorbed", 0)
        if e.get("type") != "damage" or t not in friends or e.get("sourceID") in friends:
            continue
        i = min(n - 1, int((e["timestamp"] - start) / 1000))
        name = names.get(e.get("abilityGameID"), "Unknown")
        key = "tank" if t in tanks else "raid"
        d[key][i] += amount
        src = d["src"].setdefault(name, [0, 0, 0])
        src[0] += amount
        src[1] = max(src[1], amount)
        if t in tanks:
            src[2] += amount
            d["hit"] = max(d["hit"], amount)
        b = d["ab"].setdefault(str(i), {})
        b[name] = b.get(name, 0) + amount
    for e in all_events(code, fight, "Healing", start, end):
        spec = healers.get(e.get("sourceID"))
        if spec and e.get("amount"):
            i = str(min(n - 1, int((e["timestamp"] - start) / 1000)))
            key = spec + "|" + names.get(e.get("abilityGameID"), "Unknown")
            b = d["heal"].setdefault(i, {})
            b[key] = b.get(key, 0) + e["amount"]
    return d

def spike_data():
    """Second-by-second damage and healing for the Hyjal speed kills, saved to hyjal_spikes.json"""
    out = {}
    zone = [z for z in cached("bosses", 86400, bosses) if "Hyjal" in z["name"]][0]
    try:
        for e in zone["encounters"]:
            print("Damage detail:", e["name"], flush=True)
            q = "{worldData{encounter(id:%d){fightRankings(metric:speed)}}}" % e["id"]
            ranks = gql(q)["worldData"]["encounter"]["fightRankings"].get("rankings", [])[:25]
            kills = out[e["name"]] = []
            for k in ranks:
                try:
                    code, fight = k["report"]["code"], int(k["report"]["fightID"])
                    d = cached("ev_%s_%d" % (code, fight), None, lambda: fight_detail(code, fight))
                    d = dict(d, secs=k["duration"] / 1000)
                    if len(kills) < 2:  # spell IDs and icons: one small query, two reports per boss
                        def abilities():
                            q = '{reportData{report(code:%s){masterData{abilities{gameID name icon}}}}}' % json.dumps(code)
                            found = gql(q)["reportData"]["report"]["masterData"]["abilities"]
                            return {a["name"]: [a["gameID"], a["icon"]] for a in found if a.get("name")}
                        d["ids"] = cached("ids_" + code, None, abilities)
                    kills.append(d)
                except (KeyError, TypeError, ValueError, IndexError, AttributeError) as err:
                    print("  skipped one log:", repr(err))
    except RuntimeError as err:
        print("Stopped early:", err)
    with open(os.path.join(HERE, "hyjal_spikes.json"), "w") as f:
        json.dump(out, f)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        kind = "application/json"
        try:
            if u.path == "/":
                body, kind = PAGE, "text/html; charset=utf-8"
            elif u.path == "/api/bosses":
                body = json.dumps(cached("bosses", 86400, bosses))
            elif u.path == "/api/boss":
                body = json.dumps(boss(int(urllib.parse.parse_qs(u.query)["id"][0])))
            else:
                return self.send_error(404)
        except Exception as e:
            body = json.dumps({"error": str(e)})
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *a):
        pass

if __name__ == "__main__":
    creds()
    if "spikes" in sys.argv:
        spike_data()
        sys.exit()
    if "export" in sys.argv:
        export()
        sys.exit()
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    print("Dashboard at http://127.0.0.1:8765  (Ctrl+C to stop)")
    webbrowser.open("http://127.0.0.1:8765")
    server.serve_forever()
