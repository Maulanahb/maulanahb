import json, subprocess, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGIN = "Maulanahb"
URL = "https://github.com/" + LOGIN
QUERY = """
query($login:String!, $from:DateTime!, $to:DateTime!, $after:String) {
  user(login:$login) {
    contributionsCollection(from:$from,to:$to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
    repositories(first:50,after:$after,ownerAffiliations:[OWNER],privacy:PUBLIC,orderBy:{field:PUSHED_AT,direction:DESC}) {
      totalCount pageInfo { endCursor hasNextPage }
      nodes { name url isFork isArchived pushedAt primaryLanguage { name }
        languages(first:100,orderBy:{field:SIZE,direction:DESC}) {
          totalCount edges { size node { name } }
        }
      }
    }
  }
  prs:search(type:ISSUE,query:"is:pr author:Maulanahb is:public sort:created-desc",first:4) {
    issueCount nodes { ... on PullRequest { number url state repository { nameWithOwner } } }
  }
  merged:search(type:ISSUE,query:"is:pr author:Maulanahb is:public is:merged",first:1) { issueCount }
  opened:search(type:ISSUE,query:"is:pr author:Maulanahb is:public is:open",first:1) { issueCount }
}
"""

def fetch():
    now = dt.datetime.now(dt.timezone.utc)
    start = now.date() - dt.timedelta(days=364)
    variables = {'login':LOGIN,'from':str(start)+'T00:00:00Z','to':now.strftime('%Y-%m-%dT%H:%M:%SZ')}
    repos = []
    while True:
        payload = json.dumps(dict(query=QUERY,variables=variables)).encode()
        raw = subprocess.check_output(['gh','api','graphql','--input','-'],input=payload)
        result = json.loads(raw)
        if result.get('errors'):
            raise ValueError(result['errors'])
        data = result['data']
        page = data['user']['repositories']
        repos.extend(page['nodes'])
        if not page['pageInfo']['hasNextPage']:
            break
        variables['after'] = page['pageInfo']['endCursor']
    if len(repos) != page['totalCount'] or len({r['name'] for r in repos}) != len(repos):
        raise ValueError('Repository list changed during refresh')
    page['nodes'] = repos
    return data, now.date()
from collections import Counter
from html import escape

def streaks(counts):
    run = best = 0
    for n in counts:
        run = run + 1 if n else 0
        best = max(best, run)
    return run if counts[-1] else trailing(counts[:-1]), best

def trailing(counts):
    return next((i for i,n in enumerate(reversed(counts)) if not n),len(counts))

def render(data, today):
    user = data['user']
    repos = user['repositories']['nodes']
    own = [r for r in repos if not r['isFork'] and r['name'].lower()!=LOGIN.lower()]
    sizes = Counter()
    for repo in own:
        langs = repo['languages']
        if langs['totalCount'] != len(langs['edges']):
            raise ValueError('Incomplete language data')
        for e in langs['edges']:
            sizes[e['node']['name']] += e['size']
    total = sum(sizes.values())
    top = sizes.most_common(5)
    if len(sizes)>5:
        top.append(('Other', total-sum(v for k,v in top)))
    cal = user['contributionsCollection']['contributionCalendar']
    daily = {dt.date.fromisoformat(x['date']):x['contributionCount'] for w in cal['weeks'] for x in w['contributionDays']}
    dates = [today-dt.timedelta(days=i) for i in reversed(range(365))]
    counts = [daily[d] for d in dates]
    current,best = streaks(counts)
    active = sum(n>0 for n in counts)
    prs,merged,opened = [data[k]['issueCount'] for k in ('prs','merged','opened')]
    white,dim,rail = '#f5f5f7','#b2b3bb','#303036'
    pink,green,blue = '#ff476d','#b1f745','#54d9ff'
    def draw(mobile):
        width,height = (420,830) if mobile else (900,650)
        svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
               '<title>GitHub activity · Maulana Ahmad Bukhori</title>',
               '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}</style>']
        def rect(x,y,w,h,color,r=0):
            svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')
        def label(x,y,s,size=16,color=dim,weight=400,anchor='start',tracking=0):
            svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}" letter-spacing="{tracking}">{escape(str(s))}</text>')
        def ring(cx,cy,r,w,color,amount,background):
            base=f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke-width="{w}" fill="none"'
            svg.append(f'{base} stroke="{background}"/>')
            if amount:
                svg.append(f'{base} stroke="{color}" pathLength="100" stroke-dasharray="{amount*100} 100" stroke-linecap="round" transform="rotate(-90 {cx} {cy})"/>')
        m=22 if mobile else 40
        rect(0,0,width,height,'#101012',28)
        label(m,48 if mobile else 54,'Activity',27 if mobile else 32,white,650,tracking=-1)
        label(width-m,46 if mobile else 51,today.strftime('%d %b %Y'),16,dim,400,'end')
        cx,cy=(103,170) if mobile else (148,198)
        for i,(value,limit,color,bg) in enumerate([(active,365,pink,'#451524'),(current,best,green,'#263919'),(merged,prs,blue,'#103641')]):
            ring(cx,cy,(73-i*19) if mobile else (98-i*26),16 if mobile else 22,color,value/limit if limit else 0,bg)
        x=208 if mobile else 304
        for i,(title,value,color) in enumerate([
            ('Active days',f'{active} of 365',pink),
            ('Current streak',f'{current} days · best {best}',green),
            ('Public PRs merged',f'{merged} of {prs}',blue)]):
            y=(101+i*64) if mobile else (111+i*75)
            label(x,y,title,16 if mobile else 18,white,500)
            label(x,y+(27 if mobile else 32),value,22 if mobile else 28,color,600,tracking=-0.6)
        if mobile:
            label(m,302,f'{sum(counts):,}',40,white,650,tracking=-1.5)
            label(m,326,'Contributions',16)
            label(194,302,len(repos),34,white,600)
            label(194,326,'Public repos',16)
            label(328,302,opened,34,white,600)
            label(328,326,'Open PRs',16)
        else:
            rect(581,101,1,190,rail)
            label(628,162,f'{sum(counts):,}',72,white,650,tracking=-3)
            label(630,193,'Contributions this year' if dates[0].year==today.year else 'Contributions in 365 days',18)
            label(630,257,len(repos),34,white,600)
            label(764,257,opened,34,white,600)
            label(630,284,'Public repos',17)
            label(764,284,'Open PRs',17)
        palette=['#28292e','#164365','#1674b4','#32b3f4','#83e4ff']
        offset = dates[0].weekday()
        for i,(d,n) in enumerate(zip(dates,counts)):
            col,row=divmod(i+offset,7)
            half=col//27 if mobile else 0
            step=14 if mobile else 15.5
            x=m+(col%27 if mobile else col)*step
            y=(388+half*143 if mobile else 365)
            if d.day<=7 and row==0 and col<51 and (not mobile or col%27<25):
                label(x,y-13,d.strftime('%b'),14 if mobile else 15)
            size=11.5 if mobile else 13
            rect(x,y+row*step,size,size,palette[sum(n>=k for k in [1,3,6,10])],3.5)
        y=677 if mobile else 524
        label(m,y,'Languages',23 if mobile else 26,white,600,tracking=-0.6)
        label(width-m,y-1,'By code size',15,dim,400,'end')
        colors=['#58acff','#62dfcf','#ffcf58','#ff846c','#ec79ac','#999ba6']
        x=m
        for i,(language,size) in enumerate(top):
            w=(width-2*m)*size/total
            rect(round(x,2),y+20,round(max(0.2,w-2),2),12,colors[i],3)
            x+=w
            cols=2 if mobile else 3
            lx=m+(i%cols)*(197 if mobile else 283)
            ly=y+65+(i//cols)*32
            rect(lx,ly-11,10,10,colors[i],5)
            label(lx+18,ly,language,16 if mobile else 18,white,500)
            label(lx+(178 if mobile else 252),ly,f'{size/total:.1%}',16 if mobile else 18,dim,400,'end')
        return '\n'.join(svg+['</svg>',''])
    desktop,mobile=draw(False),draw(True)
    alt = f'{sum(counts)} contributions in 365 days, {active} active days, current streak {current} days, best {best} days, {prs} public PRs ({merged} merged, {opened} open), {len(repos)} public repos. '
    alt += ', '.join(f'{k} {v/total:.1%}' for k,v in top)
    lines = [f'<a href="{URL}?tab=overview">','  <picture>',
        '    <source media="(max-width: 620px)" srcset="mobile.svg">',
        f'    <img src="dashboard.svg" width="100%" alt="{escape(alt)}">',
        '  </picture>','</a>', '',
        '<details><summary>Statistik dan metode perhitungan</summary>', '',
        f'Diperbarui {today} UTC. Aktivitas dan streak mencakup 365 hari terakhir. PR publik dihitung sejak awal. Bahasa dihitung dari ukuran kode di repo publik milik sendiri, tanpa fork dan repo profil.', '',
        f'- {sum(counts)} kontribusi dalam {active} hari aktif',
        f'- Streak saat ini {current} hari · Terpanjang {best} hari',
        f'- {prs} PR publik · {merged} merged · {opened} open · {prs-merged-opened} closed tanpa merge',
        f'- {len(repos)} repo publik',
        '- '+', '.join(f'{k} {v/total:.1%}' for k,v in top),
        '', '</details>', '', '### Recent work','', 'Repository | Bahasa utama | Last push (UTC)','--- | --- | ---']
    for r in [r for r in own if not r['isArchived'] and r['pushedAt']][:3]:
        lang = (r['primaryLanguage'] or {}).get('name','—')
        lines.append(f"[{r['name']}]({r['url']}) | {lang} | {r['pushedAt'][:10]}")
    lines.extend(['','### Latest pull requests',''])
    for p in data['prs']['nodes'][:3]:
        lines.append(f"- [{p['repository']['nameWithOwner']}#{p['number']}]({p['url']}) · {p['state'].lower()}")
    return desktop,mobile,'\n'.join(lines)

def update(data, today):
    svg,mobile,block = render(data,today)
    path = ROOT/'README.md'
    start,end = '<!-- dashboard:start -->','<!-- dashboard:end -->'
    old = path.read_text(encoding='utf-8-sig')
    if old.count(start)!=1 or old.count(end)!=1 or old.index(start)>old.index(end):
        raise ValueError('Check README markers')
    new = old.split(start)[0]+start+'\n'+block+'\n'+end+old.split(end)[1]
    (ROOT/'dashboard.svg').write_bytes(svg.encode())
    (ROOT/'mobile.svg').write_bytes(mobile.encode())
    path.write_bytes(new.encode())

if __name__=='__main__':
    update(*fetch())
