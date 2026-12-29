import json,collections,os,time,datetime,zoneinfo
D=json.load(open('data.json'))
from statistics import median as md
import html
C=collections.Counter; E=html.escape
short=lambda s:{'Restoration Druid':'R.Druid','Restoration Shaman':'R.Shaman','Holy Priest':'H.Priest','Discipline Priest':'Disc','Holy Paladin':'H.Paladin'}.get(s,s)
col={'R.Druid':'#a8530a','R.Shaman':'#2459b0','H.Priest':'#596273','Disc':'#5546b0','H.Paladin':'#a8336f'}
chip=lambda s:'<i style="--c:%s">%s</i>'%(col.get(s,'#777'),E(s))
n=lambda v:format(round(v),',')
t=lambda s:'%d:%02d'%divmod(round(s),60)
def tab(h,rows):return '<div class=w><table><tr>'+''.join('<th>%s'%x for x in h)+''.join('<tr>'+''.join('<td>%s'%c for c in r) for r in rows)+'</table></div>'
B=[]
for e in D['/api/bosses'][0]['encounters']:
    K=D['/api/boss?id=%d'%e['id']]['kills']
    for k in K:
        k['H']=[p for p in k['players'] if p['role']=='healers']
        k['c']=tuple(sorted(short(p['spec']) for p in k['H']));k['n']=len(k['H'])
        for role,f in (('t',lambda p:p['role']=='tanks'),('r',lambda p:p['role']!='tanks')):
            k[role]=sum(p['taken'] for p in k['players'] if f(p))/k['secs']
    avg=lambda f:sum(map(f,K))/len(K)
    dm=dict(tt=avg(lambda k:k['t']*k['secs']),rt=avg(lambda k:k['r']*k['secs']),ta=avg(lambda k:k['t']),ra=avg(lambda k:k['r']),
      each=avg(lambda k:k['t']/(sum(p['role']=='tanks' for p in k['players']) or 1)))
    cnt=C(k['n'] for k in K); plan=min([c for c in cnt if cnt[c]>=3] or [cnt.most_common(1)[0][0]])
    G=[k for k in K if k['n']==plan]; comp,m=C(k['c'] for k in G).most_common(1)[0]
    B.append(dict(dm=dm,name=e['name'],K=K,cnt=cnt,plan=plan,comp=comp,m=m,low=min(cnt),dur=md(k['secs'] for k in K),td=md(k['t'] for k in K),rd=md(k['r'] for k in K),
      deaths=md(k['deaths'] for k in G)))
top=lambda key:{b['name'] for b in sorted(B,key=lambda b:-b[key])[:4]}
hard_t,hard_r=top('td'),top('rd')
flag=lambda b:' '.join(x for x,s in (('<em>Tank heavy</em>',hard_t),('<em>Raid heavy</em>',hard_r)) if b['name'] in s) or '—'
summary=tab(['Boss','Plan','Most used team at that count','Fewest seen'],
 [['<a href="#b%d">%s</a>'%(i,E(b['name'])),'<strong>%d</strong>'%b['plan'],''.join(map(chip,b['comp'])),
   '%d (%d kill%s)'%(b['low'],b['cnt'][b['low']],'s'*(b['cnt'][b['low']]>1))] for i,b in enumerate(B)])
damage='<h2>Average damage taken</h2><p>Averages of the 25 kills. “Raid” means everyone except tanks.</p>'+tab(['Boss','Tanks, per second','Raid, per second'],
 [[E(b['name'])]+[n(b['dm'][x]) for x in ('ta','ra')] for b in B])
import os
SP='hyjal_spikes.json'
SP=os.environ.get('SP',SP)
spk=json.load(open(SP)) if os.path.exists(SP) else {}
def meter(label,v,vals):
    lv=1+sum(v>sorted(vals)[i] for i in (3,8))
    return '<span class=m>%s <b>%s</b> %s</span>'%(label,'<i class=d></i>'*lv+'<i class="d e"></i>'*(3-lv),('light','moderate','heavy')[lv-1])
IDS={}
for kills in spk.values():
    for k in kills:IDS.update(k.get('ids',{}))
def ab(name):
    i,icon=IDS.get(name,(0,None))
    if not icon:return E(name)
    img='<img class=ab src="https://assets.rpglogs.com/img/warcraft/abilities/%s" alt="" onerror="this.remove()">'%E(icon)
    if i>1:return '<a href="https://www.wowhead.com/forever/spell=%d" target=_blank rel=noopener>%s%s</a>'%(i,img,E(name))
    return img+E(name)
def through(b):
    K=[k for k in spk.get(b['name'],[]) if 'heal' in k]
    if not K:return ''
    end=int(md(k['secs'] for k in K))
    live=lambda x:[k for k in K if x<len(k['raid'])]
    def curve(key):
        c=[md(k[key][x] for k in live(x)) if live(x) else 0 for x in range(end)]
        return [sum(c[max(0,i-1):i+2])/len(c[max(0,i-1):i+2]) for i in range(len(c))]
    tank,raid=curve('tank'),curve('raid');tot=[a+b for a,b in zip(tank,raid)]
    if not tot or not max(tot):return ''
    base=sum(tot)/len(tot)
    hot=[]
    for i,v in enumerate(tot):
        if v>=1.5*base:
            if hot and i-hot[-1][1]<=2:hot[-1][1]=i+1
            else:hot.append([i,i+1])
    hot=sorted(sorted(hot,key=lambda h:-max(tot[h[0]:h[1]]))[:4])
    src=C();tk=C();big=C()
    for k in K:
        for name,(amt,mx,tanked) in k['src'].items():src[name]+=amt;tk[name]+=tanked;big[name]=max(big[name],mx)
    total=sum(src.values()) or 1
    peak=lambda c,w:max(sum(c[i:i+w])/len(c[i:i+w]) for i in range(len(c)))
    def tile(label,value,note):return '<div class=tile><small>%s</small><b>%s</b><small>%s</small></div>'%(label,value,note)
    out=''
    for name,c,w,extra in (('🛡 Tanks',tank,3,tile('Biggest single hit',n(md(k['hit'] for k in K)),'on a tank')),('⚔ Raid',raid,5,'')):
        out+='<h3>%s</h3><div class=tiles>%s%s%s</div>'%(name,tile('Normal damage',n(sum(c)/end),'per second, whole fight'),tile('Hardest %d seconds'%w,n(peak(c,w)),'per second'),extra)
    out+='<h3>Where the damage comes from</h3>'+tab(['Damage source','Share','Mostly hits','Biggest hit'],[[ab(a),'%d%%'%round(100*v/total),'tanks' if tk[a]>v/2 else 'raid',n(big[a])] for a,v in src.most_common(5)])
    def chart(title,c,color):
        mx=max(c) or 1;W=600/end;avg=sum(c)/len(c)
        bands=''.join('<rect fill="#ffb02e55" x="%.1f" width="%.1f" y=0 height=100 />'%(a*W,(z-a)*W) for a,z in hot)
        tags=''.join('<span style="left:%.1f%%">%d</span>'%(100*(a+z)/2/end,i+1) for i,(a,z) in enumerate(hot))
        pts='0,100 '+' '.join('%.1f,%.1f'%((i+.5)*W,100-v/mx*95) for i,v in enumerate(c))+' 600,100'
        y=100-avg/mx*95
        return ('<div class=chart><h4 style="color:%s">%s</h4><small>Top of chart = %s damage per second. Dashed line = normal (%s).</small><div class=tags>%s</div>'
          '<svg viewBox="0 0 600 100" preserveAspectRatio=none style="height:150px">%s<polygon fill="%s" points="%s"/><line x1=0 x2=600 y1="%.1f" y2="%.1f" stroke="#fff" stroke-dasharray="6 4" vector-effect="non-scaling-stroke"/></svg>'
          '<div class=axis>%s</div></div>')%(color,title,n(mx),n(avg),tags,bands,color,pts,y,y,''.join('<span>%s</span>'%t(end*i/4) for i in range(5)))
    out+='<h3>Through the fight</h3><p>Taller means more damage. <b style="color:#ffb02e">Orange numbered bars</b> are spikes, matching the list below.</p>'
    out+=chart('Tank damage',tank,'#ff7ab6')+chart('Raid damage',raid,'#22e6dd')+chart('All damage combined (tanks + raid)',tot,'#b98cff')
    rows=[];prep={}
    for a,z in hot:
        why=C();done={}
        for k in K:
            for i in range(a,z):why.update(k['ab'].get(str(i),{}))
            for i in range(max(0,a-2),z+2):
                for key,v in k['heal'].get(str(i),{}).items():
                    spec,spell=key.split('|',1);done.setdefault(spec,C())[spell]+=v
        cause=', '.join(ab(x) for x,_ in why.most_common(2))
        rows.append(['<b>%d</b>'%(len(rows)+1),'%s to %s'%(t(a),t(z)),'%d s'%(z-a),'%s/s (%.1f×)'%(n(max(tot[a:z])),max(tot[a:z])/base),cause])
        for spec,c in done.items():prep.setdefault(spec,[]).append((a,cause,c))
    if not rows:return out+'<p>No spike reaches 1.5× the average damage.</p>'
    out+='<h3>Spikes</h3>'+tab(['#','When','Lasts','Peak','Mostly from'],rows)+'<h3>Healers: get ready</h3>'
    for spec,l in sorted(prep.items()):
        spells=C()
        for _,_,c in l:spells.update(c)
        s_=sum(spells.values()) or 1
        out+='<p class=tile>%s Be ready by <b>%s</b>. In spike windows, top kills healed mostly with %s.</p>'%(chip(short(spec)),', '.join(t(max(0,a-2)) for a,_,_ in l),
            ', '.join('<b>%s</b> (%d%%)'%(ab(x),round(100*v/s_)) for x,v in spells.most_common(3)))
    return out+'<p><small>From %d speed kills. Spike times shift with kill speed and boss health.</small></p>'%len(K)
out=''
for i,b in enumerate(B):
    S={}
    for k in b['K']:
        for p in k['H']:S.setdefault(short(p['spec']),[]).append((p,k))
    specs=tab(['Spec','Uses','Healing per fight','HPS','Overheal'],[[chip(s),len(a),n(md(p['heal'] for p,k in a)),n(md(p['heal']/k['secs'] for p,k in a)),
      '%d%%'%round(100*sum(p['over'] for p,k in a)/(sum(p['heal']+p['over'] for p,k in a) or 1))] for s,a in sorted(S.items(),key=lambda x:-len(x[1]))])
    counts=' · '.join('%d healers: %d kills'%(c,v) for c,v in sorted(b['cnt'].items()))
    guilds=tab(['#','Guild','Time','Healers (HPS)','Tank DTPS','Others DTPS','Deaths'],
     [['<a href="%s">%d</a>'%(E(k['url']),k['rank']),E(k['guild']),t(k['secs']),''.join(chip('%s %s'%(short(p['spec']),n(p['heal']/k['secs']))).replace('#777',col.get(short(p['spec']),'#777')) for p in k['H']),n(k['t']),n(k['r']),k['deaths']] for k in b['K']])
    meters='<p>'+meter('Tank damage',b['td'],[x['td'] for x in B])+meter('Raid damage',b['rd'],[x['rd'] for x in B])+'</p>'
    out+='<section id=b%d><h2>%s</h2>%s<p><b>Plan %d healers:</b> %s<br>%s. Median kill %s. Median deaths at the planned count: %g.</p>%s<div class=dd><details><summary>All 25 guilds and their healers</summary>%s</details><details><summary>Damage taken and spikes, all 25 kills</summary>%s</details></div></section>'%(i,E(b['name']),meters,b['plan'],''.join(map(chip,b['comp'])),counts,t(b['dur']),b['deaths'],specs,guilds,through(b) or '<p>Damage detail arrives with the next log pull.</p>')
css=''':root{color-scheme:light dark;--bg:#f6f3ec;--card:#fffdf8;--fg:#202a27;--line:#d8d0bf;--ac:#2d6b4f}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#141a18;--card:#1c2421;--fg:#e8e4d9;--line:#34413c;--ac:#7fd1a8}}
:root[data-theme=dark]{--bg:#141a18;--card:#1c2421;--fg:#e8e4d9;--line:#34413c;--ac:#7fd1a8}
body{margin:0 auto;max-width:1060px;padding:16px;background:var(--bg);color:var(--fg);font:14px/1.5 Verdana,sans-serif}
h1,h2{font-family:Georgia,serif;color:var(--ac)}section{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:2px 14px 12px;margin:16px 0}
.w{overflow-x:auto}table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:5px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
a{color:var(--ac)}strong{font-size:1.5em}summary{cursor:pointer;margin-top:8px}
i{font-style:normal;display:inline-block;border-left:4px solid var(--c);padding:0 6px;margin:1px 4px 1px 0;background:color-mix(in srgb,var(--c) 16%,transparent)}em{font-style:normal;font-weight:700}.dd{display:flex;flex-wrap:wrap;gap:0 32px}.dd details[open]{flex-basis:100%;min-width:0}button{font:inherit;color:inherit;background:none;border:1px solid var(--line);border-radius:6px;margin:3px;cursor:pointer}#box{border:2px dashed var(--ac);border-radius:8px;min-height:44px;padding:8px}#pal button,#box button{border:0;padding:0;margin:3px;border-radius:999px}#pal button i,#box button i{display:block;margin:0;border:0;border-radius:999px;padding:1px 9px;color:#fff;background:linear-gradient(#ffffff55,#ffffff00 55%),var(--c);box-shadow:0 1px 3px #0005,inset 0 -2px 3px #0003}#pal i::after{content:' +'}#box i::after{content:' ×'}#clr{border-radius:999px;padding:6px 16px}.m{display:inline-block;font-size:2em;margin-right:36px}.m b{color:var(--ac)}svg{width:100%;height:110px}polyline{fill:none;stroke:var(--ac);stroke-width:2;vector-effect:non-scaling-stroke}.hot{fill:#e0603a55}'''
data=[]
for b in B:
    comps={}
    for k in b['K']:comps.setdefault(k['c'],[]).append(k)
    data.append(dict(name=b['name'],plan=b['plan'],usual=max(b['cnt'],key=lambda c:(b['cnt'][c],c)),uses=C(s for k in b['K'] for s in k['c']),
      comps=[[list(c),len({k['guild'] for k in v}),md(k['deaths'] for k in v),
        round(100*sum(p['over'] for k in v for p in k['H'])/(sum(p['heal']+p['over'] for k in v for p in k['H']) or 1)),min(v,key=lambda k:(k['deaths'],k['secs']))['url']] for c,v in comps.items()]))
specs=sorted({s for d in data for s in d['uses']})
builder=("<section><h2>Build your healing team</h2><p>Drag or tap a spec to add one healer, once for each player you have. Tap a healer in your box to remove them. Results come from the speed-kill logs on this page.</p>"
 "<div id=pal></div><div id=box aria-label='Your healers'></div><p><label><input type=radio name=m value=plan checked> Fewest healers that 2 or more guilds used</label> "
 "<label><input type=radio name=m value=usual> Safer: the most common healer count</label> <button id=clr>Clear</button></p><div id=res aria-live=polite></div></section>")
js=r"""<script>
const D=__D__,SP=__S__,COL=__C__,$=i=>document.getElementById(i);
let R=[];try{R=JSON.parse(localStorage.getItem('roster'))||[]}catch(e){}
const chip=s=>`<i style="--c:${COL[s]||'#777'}">${s}</i>`;
function pick(d,size,roster){
 const fits=c=>{const l=[...roster];return c.every(s=>{const i=l.indexOf(s);if(i<0)return false;l.splice(i,1);return true})};
 const can=d.comps.filter(c=>fits(c[0])),best=(a,b)=>a[0].length-b[0].length||b[1]-a[1]||a[2]-b[2];
 const want=Math.min(size,roster.length);
 let m=size?can.filter(c=>c[1]>=2&&c[2]<=2).sort(best)[0]:can.filter(c=>c[0].length==want).sort((a,b)=>b[1]-a[1]||a[2]-b[2])[0];
 if(size&&!m)m=can.sort(best)[0];
 let team,why;
 if(m){team=m[0];why=`${m[1]==1?'<b>only 1 guild</b>':m[1]+' guilds'}, ${m[3]}% overheal, median deaths ${m[2]} · <a href="${m[4]}" target=_blank>example log</a>`}
 else{team=[...roster].sort((a,b)=>(d.uses[b]||0)-(d.uses[a]||0)).slice(0,Math.min(size||d.usual,roster.length));why='<b>untested team</b>: no speed kill used a team you can make'}
 if(!size&&roster.length<d.usual)why=`<b>${d.usual-roster.length} short of ${d.usual}</b>; `+why;
 const spare=[...roster];team.forEach(s=>spare.splice(spare.indexOf(s),1));
 return{team,spare,why}}
function draw(){
 try{localStorage.setItem('roster',JSON.stringify(R))}catch(e){}
 $('box').innerHTML=R.length?R.map((s,i)=>`<button data-i=${i}>${chip(s)}</button>`).join(''):'Drop your healers here';
 if(!R.length){$('res').innerHTML='';return}
 const mode=document.querySelector('[name=m]:checked').value;
 $('res').innerHTML='<div class=w><table><tr><th>Boss<th>Heal with<th>Can swap to DPS<th>Basis'+D.map(d=>{const p=pick(d,mode=='plan'?d.plan:0,R);
  return `<tr><td>${d.name}<td>${p.team.map(chip).join('')}<td>${p.spare.map(chip).join('')||'nobody'}<td>${p.why}`}).join('')+'</table></div>'}
$('pal').innerHTML=SP.map(s=>`<button draggable=true data-s="${s}">${chip(s)}</button>`).join('');
$('pal').onclick=e=>{const b=e.target.closest('[data-s]');if(b){R.push(b.dataset.s);draw()}};
$('pal').ondragstart=e=>e.dataTransfer.setData('text',e.target.closest('[data-s]').dataset.s);
$('box').ondragover=e=>e.preventDefault();
$('box').ondrop=e=>{e.preventDefault();const s=e.dataTransfer.getData('text');if(SP.includes(s)){R.push(s);draw()}};
$('box').onclick=e=>{const b=e.target.closest('[data-i]');if(b){R.splice(+b.dataset.i,1);draw()}};
$('clr').onclick=()=>{R=[];draw()};
document.querySelectorAll('[name=m]').forEach(x=>x.onchange=draw);
R=R.filter(s=>SP.includes(s));draw();
</script>"""
js=js.replace('__D__',json.dumps(data).replace('<','\\u003c')).replace('__S__',json.dumps(specs)).replace('__C__',json.dumps(col))
page='<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover"><title>&lt;Diamond&gt; Healer Playbook</title><meta name="claude:search" content="A Hyjal Summit healer planning sheet for WoW Forever, with suggested healer counts per boss, spec performance and each guild’s healers from fast kills."><style>'+css+'</style><header><img src="__LOGO__" alt="Diamond guild logo"><h1>&lt;Diamond&gt; Healer Playbook</h1></header><p>13 bosses, 25 speed kills each, from Warcraft Logs. <b>Plan</b> is the lowest healer count used in at least 3 of the 25 kills. These are fast guilds’ results, not a guarantee.</p>'+builder+summary+out+js
page=page.replace('</style>','html:root:root{color-scheme:dark;--bg:#07040d;--card:#150d24;--fg:#fdfcff;--line:#3d2a5e;--ac:#d6bdff}html{background:#07040d}body{background:transparent}html{background-image:radial-gradient(ellipse at top,#2a1150,#07040d 65%);background-attachment:fixed}</style>',1)
import base64
page=page.replace('__LOGO__','data:image/png;base64,'+base64.b64encode(open('logo.png','rb').read()).decode())
page=page.replace('</style>','header{display:flex;align-items:center;gap:20px;flex-wrap:wrap}header img{width:150px;filter:drop-shadow(0 0 10px #22e6dd88) drop-shadow(0 0 28px #8a4dff99)}header h1{margin:0;color:#fff;text-shadow:0 0 6px #7ffcf4,0 0 14px #22e6dd,0 0 30px #8a4dff,0 0 48px #8a4dff}</style>',1)
repo=os.environ.get('GITHUB_REPOSITORY')
when=datetime.datetime.fromtimestamp(int(os.environ['DATA_TIME']),zoneinfo.ZoneInfo('America/New_York')).strftime('%d %B %Y, %I:%M %p %Z')
btn=r'''<button id=upd>Update logs</button> <span id=updmsg aria-live=polite></span><script>(()=>{
const b=document.getElementById("upd"),m=document.getElementById("updmsg"),next=__NEXT__,K="gh_token";
const ET=t=>new Date(t).toLocaleString("en-US",{timeZone:"America/New_York",timeZoneName:"short"});
if(Date.now()<next){b.disabled=true;m.textContent="Next update available "+ET(next);return}
b.onclick=async()=>{let t=localStorage.getItem(K);
 if(!t){t=(prompt("Owner only: paste your GitHub token. It is saved in this browser.")||"").trim();if(!t)return}
 b.disabled=true;m.textContent="Starting...";
 try{const r=await fetch("https://api.github.com/repos/__REPO__/actions/workflows/update.yml/dispatches",{method:"POST",headers:{Authorization:"Bearer "+t,Accept:"application/vnd.github+json"},body:JSON.stringify({ref:"main"})});
  if(!r.ok){if(r.status==401||r.status==403||r.status==404)localStorage.removeItem(K);throw Error("GitHub said "+r.status+". Check the token and try again.")}
  localStorage.setItem(K,t);m.textContent="Update started. Refresh this page in a few minutes."}
 catch(e){b.disabled=false;m.textContent=e.message}}})()</script>'''
stamp='<p>Logs updated '+when+(' · '+btn.replace('__REPO__',repo).replace('__NEXT__',str((int(os.environ['DATA_TIME'])+21600)*1000)) if repo else '')+'</p>'
page=page.replace('</header>','</header>'+stamp,1)
import re
def toggles(m):
    out='<div class=dd>'
    for i,title in enumerate((m[1],m[3])):
        out+='<button class=tg aria-expanded=false data-p=%d>%s</button>'%(i,title)
    return out+''.join('<div class=pn hidden>%s</div>'%x for x in (m[2],m[4]))+'</div>'
page,count=re.subn(r'<div class=dd><details><summary>(.*?)</summary>(.*?)</details><details><summary>(.*?)</summary>(.*?)</details></div>',toggles,page,flags=re.S)
print('toggle rows:',count)
page=page.replace('</style>','.dd{display:grid;grid-template-columns:max-content max-content minmax(0,1fr);gap:8px 32px}.dd .tg{border:0;padding:0;margin:0;text-align:left;border-radius:0}.tg::before{content:"▶ "}.tg[aria-expanded=true]::before{content:"▼ "}.pn{grid-column:1/-1;min-width:0}@media(max-width:560px){.dd{grid-template-columns:minmax(0,1fr)}.dd .tg{grid-row:auto}}</style>',1)
page+='<script>document.addEventListener("click",e=>{const b=e.target.closest(".tg");if(!b)return;const p=b.parentNode.querySelectorAll(".pn")[b.dataset.p];p.hidden=!p.hidden;b.setAttribute("aria-expanded",!p.hidden)})</script>'
import shutil
if os.path.isdir('bosses'):shutil.copytree('bosses','site/bosses',dirs_exist_ok=True)
pics={}
for e in D['/api/bosses'][0]['encounters']:
    slug=re.sub(r'[^a-z0-9]+','-',e['name'].lower()).strip('-')
    pics[e['name']]=['bosses/%s.%s'%(slug,x) for x in ('png','jpg','webp')]+['https://assets.rpglogs.com/img/warcraft/bosses/%d-icon.jpg'%e['id']]
    print('picture name:',slug)
page+=("<style>img.boss{width:64px;height:64px;object-fit:cover;border-radius:10px;border:2px solid var(--ac);box-shadow:0 0 10px #8a4dff99;vertical-align:middle;margin-right:12px}h2 img.boss{width:150px;height:150px;border-radius:16px;margin-right:20px}@media(max-width:560px){img.boss{width:44px;height:44px}h2 img.boss{width:90px;height:90px}}h2+p+.w img.boss{width:48px;height:48px}@media(max-width:560px){h2+p+.w img.boss{width:33px;height:33px}}.dd{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.dd button.tg{font-size:1em;font-weight:700;line-height:1.25;text-align:center;padding:8px;min-height:68px;cursor:pointer;color:#fff;border:2px solid #8a4dff;border-radius:9px;background:repeating-linear-gradient(45deg,#ffffff14 0 6px,#0000 6px 12px),linear-gradient(#4a2390,#21103f);box-shadow:0 3px 0 #12072a,0 4px 8px #0008;text-shadow:0 2px 3px #000}.dd button.tg::after{content:'Click to open';display:block;font-size:.75em;font-weight:400;color:#d6bdff}.dd button.tg:hover{filter:brightness(1.25)}.dd button.tg[aria-expanded=true]{transform:translateY(2px);border-color:#7ffcf4;background:repeating-linear-gradient(45deg,#ffffff26 0 6px,#0000 6px 12px),linear-gradient(#0c6f78,#0a3e55);box-shadow:0 2px 0 #052a30,0 0 10px #22e6dd}.dd button.tg[aria-expanded=true]::after{content:'OPEN • click to close';color:#7ffcf4;font-weight:700}@media(max-width:560px){.dd{grid-template-columns:minmax(0,1fr)}.dd button.tg{font-size:.9em}}#res td{white-space:normal;vertical-align:middle;overflow-wrap:anywhere}#res td:first-child{overflow-wrap:normal}@media(max-width:760px){#res table,#res tbody,#res tr,#res td{display:block}#res tr:first-child{display:none}#res tr{padding:8px 0;border-bottom:2px solid var(--line)}#res td{border:0;padding:3px 0}#res td:nth-child(2)::before{content:'Heal with: '}#res td:nth-child(3)::before{content:'Swap to DPS: '}#res td:nth-child(4)::before{content:'Basis: '}}</style>"
 "<script>(()=>{const M="+json.dumps(pics).replace('<','\\u003c')+";function add(){document.querySelectorAll('td,h2').forEach(el=>{const l=M[el.textContent.trim()];if(!l||el.dataset.pic)return;el.dataset.pic=1;const i=new Image();let n=0;i.className='boss';i.alt='';i.onerror=()=>{if(++n<l.length)i.src=l[n];else i.remove()};i.src=l[0];el.prepend(i)})}add();const r=document.getElementById('res');if(r)new MutationObserver(add).observe(r,{childList:true})})()</script>")
page=page.replace('</style>','i.d{width:1.25em;height:1.4em;padding:0;margin:0 2px;border:0;vertical-align:-.35em;background:url(data:image/png;base64,'+base64.b64encode(open('logo.png','rb').read()).decode()+') center/contain no-repeat}i.d.e{filter:grayscale(1) brightness(.75);opacity:.65}</style>',1)
page=page.replace('</style>','.pn h3{margin:36px 0 12px;border-top:1px solid var(--line);padding-top:18px}.tiles{display:flex;flex-wrap:wrap;gap:14px}.tile{border:1px solid var(--line);border-radius:12px;padding:12px 18px;line-height:1.8}.tiles .tile{min-width:170px}.tiles small{display:block}.tiles b{font-size:2em}.chart{margin:24px 0 34px}.chart h4{font-size:1.3em;margin:0}.tags{position:relative;height:26px}.tags span{position:absolute;transform:translateX(-50%);background:#ffb02e;color:#000;font-weight:700;border-radius:50%;width:22px;text-align:center}.axis{display:flex;justify-content:space-between;border-top:2px solid var(--line)}</style>',1)
page=page.replace('</style>','img.ab{width:28px;height:28px;border-radius:6px;border:1px solid var(--line);vertical-align:middle;margin-right:8px}</style>',1)
page+='<script>window.whTooltips={colorLinks:false,iconizeLinks:false,renameLinks:false}</script><script src="https://wow.zamimg.com/js/tooltips.js"></script>'
page,hits=re.subn(r'<header>(<img [^>]*>)<h1>(.*?)</h1></header>',lambda m:'<header><a class=apply href="https://log-rx.app/diamond/apply" target=_blank rel=noopener>'+m[1]+'<span>Apply here</span></a><div class=title><h1>'+m[2].replace('&gt; ','&gt;<br>',1)+'</h1><p>Made by Karrowi</p></div></header>',page,count=1,flags=re.S)
assert hits==1
page=page.replace('</style>','header{flex-wrap:nowrap}.apply{text-align:center;text-decoration:none;font-size:1.1em;font-weight:700}.apply img{display:block}.title{flex:1;text-align:center;min-width:0}header .title h1{font-size:clamp(2rem,6.5vw,4.5rem);line-height:1.1}.title p{font-size:1.3em;margin:8px 0 0;color:var(--ac)}@media(max-width:600px){header{flex-direction:column}}</style>',1)
css=''.join('#pal i[style*="%s"]::before,#box i[style*="%s"]::before,#res i[style*="%s"]::before{content:"";display:inline-block;width:22px;height:22px;margin-right:6px;border-radius:50%%;vertical-align:-6px;background:url(https://wow.zamimg.com/images/wow/icons/medium/%s.jpg) center/cover}'%(c,c,c,icon) for c,icon in (('a8530a','spell_nature_healingtouch'),('2459b0','spell_nature_magicimmunity'),('596273','spell_holy_guardianspirit'),('5546b0','spell_holy_powerwordshield'),('a8336f','spell_holy_holybolt')))
css+=('p:has(>label>[name=m]){display:grid;grid-template-columns:1fr 1fr;gap:12px}p:has(>label>[name=m]) #clr{grid-column:1/-1;justify-self:start}'
 'label:has([name=m]){position:relative;display:block;text-align:center;font-weight:700;padding:10px;min-height:68px;cursor:pointer;color:#fff;border:2px solid #8a4dff;border-radius:9px;background:repeating-linear-gradient(45deg,#ffffff14 0 6px,#0000 6px 12px),linear-gradient(#4a2390,#21103f);box-shadow:0 3px 0 #12072a}'
 'label input[name=m]{position:absolute;opacity:0}label:has([name=m])::after{content:"Click to select";display:block;font-size:.75em;font-weight:400;color:#d6bdff}'
 'label:has([name=m]:checked){border-color:#7ffcf4;background:repeating-linear-gradient(45deg,#ffffff26 0 6px,#0000 6px 12px),linear-gradient(#0c6f78,#0a3e55);box-shadow:0 0 10px #22e6dd;transform:translateY(2px)}'
 'label:has([name=m]:checked)::after{content:"SELECTED ✓";color:#7ffcf4;font-weight:700}label:has([name=m]:focus-visible){outline:3px solid #fff}'
 '@media(max-width:560px){p:has(>label>[name=m]){grid-template-columns:1fr}}')
page=page.replace('</style>',css+'</style>',1)
open('site/index.html','w',encoding='utf-8').write(page)
for b in B:print(b['name'],b['plan'],b['comp'],b['m'],b['cnt'][b['plan']],b['low'],b['cnt'][b['low']],flag(b))
