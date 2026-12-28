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
      nodes { defaultBranchRef {target {oid}} name url isFork isArchived pushedAt primaryLanguage { name }
        languages(first:100,orderBy:{field:SIZE,direction:DESC}) {
          totalCount edges { size node { name } }
        }
      }
    }
  }
  prs:search(type:ISSUE,query:"is:pr author:Maulanahb is:public sort:created-desc",first:100) {
    issueCount pageInfo {endCursor hasNextPage} nodes { ... on PullRequest { number url state repository { nameWithOwner } } }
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
    from stack import inventory,api
    prs=data['prs']
    cursor=prs['pageInfo']
    while cursor['hasNextPage']:
        q=QUERY[QUERY.index('prs:search'):QUERY.index('merged:search')].replace('first:100','first:100,after:$cursor')
        page=api('graphql',{'query':'query($cursor:String!){'+q+'}','variables':{'cursor':cursor['endCursor']}})['data']['prs']
        prs['nodes'].extend(page['nodes'])
        cursor=page['pageInfo']
    if len({pr['url'] for pr in prs['nodes']})!=prs['issueCount']:
        raise ValueError('Incomplete public pull request list')
    inventory(repos,LOGIN)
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
    recent = [r for r in own if not r['isArchived'] and r['pushedAt']][:3]
    pulls = data['prs']['nodes'][:3]
    from stack import detect,ensure_icons
    for repo in repos:
        repo['stack']=detect(repo)
    freq=Counter(t for repo in own for t in repo['stack'])
    languages=[n for n,v in sizes.most_common()]
    tools=sorted(freq,key=lambda t:(-freq[t],t.lower()))
    logos=ensure_icons(list(dict.fromkeys(languages+tools)),ROOT)
    framework={'Laravel','React','Flutter','Vue.js','Express','Next.js','Django','Svelte','Astro','Angular','Tailwind CSS','Nuxt','Bootstrap','FastAPI','Flask','Symfony','Rails','NestJS'}
    ranked=sorted(tools,key=lambda t:(t not in framework,-freq[t],t.lower()))
    def logo_list(names):
        return list(dict.fromkeys(logos[k] for k in names if k in logos))
    langs=logo_list(languages)
    deps=logo_list(ranked)
    dock=list(dict.fromkeys(langs[:6]+deps+langs[6:]))[:12]
    symbols=list(dict.fromkeys(dock+logo_list(languages[:5])))
    def draw(phone,light):
        W,H=(420,1856) if phone else (960,1160)
        ink,dim,bg,line=('#17181d','#555964','#f5f5f8','#dedee5') if light else ('#fafafe','#b6b8c3','#151519','#2b2b32')
        a=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
           '<title>Maulana Ahmad Bukhori · GitHub</title>',
           '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}</style>']
        add=a.append
        def box(x,y,w,h,c=bg,r=26,attrs=''):
            add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}" {attrs}/>')
        def text(x,y,s,size=17,color=dim,weight=400,anchor='start',spacing=0):
            add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}" letter-spacing="{spacing}">{escape(str(s))}</text>')
        def title(x,y,s):
            text(x,y,s,23,ink,650,'start',-.7)
        def grad(name,colors,vertical=False):
            add(f'<linearGradient id="{name}" x2="{0 if vertical else 1}" y2="{1 if vertical else 0}">')
            for j,c in enumerate(colors):
                add(f'<stop offset="{j/(len(colors)-1):.3f}" stop-color="{c}"/>')
            add('</linearGradient>')
        add('<defs>')
        for n in symbols:
            raw=(ROOT/'icons'/(n+'.svg')).read_text(encoding='utf8')
            raw=raw[raw.index('<svg'):].split('>',1)[1].split('</svg>')[0]
            import re
            for ident in set(re.findall(r'id="([^"]+)"',raw)):
                raw=raw.replace(f'id="{ident}"',f'id="{n}-{ident}"').replace(f'#{ident})',f'#{n}-{ident})').replace(f'href="#{ident}"',f'href="#{n}-{ident}"')
            add(f'<symbol id="mark{n}" viewBox="0 0 256 256" fill="none">{raw}</symbol>')
        grad('sky',['#eef1ff','#e7eaff','#b5dffa'] if light else ['#080910','#10132b','#23357b'])
        grad('silk',['#66dcff','#4476ff','#9e67fd','#ff77b0','#ffb760'])
        grad('fold',['#101762','#3955ff','#87d9ff','#ffc2ed','#ff6477'])
        grad('edge',['#c3ebff','#719fff','#efc4ff','#fff1d6'])
        grad('glass',['#ffffff','#cbd3ff'],True)
        add(f'<clipPath id="banner"><rect width="{W}" height="300" rx="28"/></clipPath></defs>')
        def icon(n,x,y,size):
            add(f'<use href="#mark{n}" x="{x}" y="{y}" width="{size}" height="{size}"/>')
        add('<g clip-path="url(#banner)">')
        box(0,0,W,300,'url(#sky)',0)
        add('<g transform="translate(-214 154) scale(.68 .52)">' if phone else '<g>')
        add('<path d="M100 345 C540 324 560 233 651 83 S833 -16 1020 99 V370Z" fill="url(#silk)"/>')
        add('<path d="M185 345 C520 258 589 274 740 83 S945 -32 1030 -9 V380Z" fill="url(#fold)"/>')
        add('<path d="M354 350 C642 171 695 327 887 52 Q957 -49 1050 34 V370Z" fill="url(#silk)"/>')
        for i in range(32):
            t=i/31
            add(f'<path d="M{266+210*t:.1f} 325 C{530+120*t:.1f} {210-155*t:.1f} {712+75*t:.1f} {391-97*t:.1f} 1020 {16+150*t:.1f}" fill="none" stroke="url(#edge)" opacity="{.08+.43*t**5:.3f}" stroke-width="1.4"/>')
        add('</g>')
        if phone:
            box(0,0,420,300,'#fff' if light else '#09091a',0,'opacity=".25"')
        x=24 if phone else 40
        text(x,51 if phone else 60,'Halo, aku',19 if phone else 23,ink,500)
        text(x,94 if phone else 121,'Maulana Ahmad Bukhori',32 if phone else 49,ink,700,'start',-1.55 if phone else -2)
        text(x,129 if phone else 164,'Full-stack developer  /  Malang, Indonesia',16 if phone else 20,ink,400)
        box(20 if phone else 40,158 if phone else 201,380 if phone else 880,124 if phone else 81,'url(#glass)',24,'fill-opacity=".6" stroke="#fff" stroke-opacity=".75"' if light else 'fill-opacity=".19" stroke="#fff" stroke-opacity=".42"')
        for j,n in enumerate(dock):
            icon(n,37+(j%6)*60 if phone else 58+j*72,169+(j//6)*56 if phone else 215,46 if phone else 53)
        add('</g>')
        box(0,316,420 if phone else 506,232)
        cx,cy=(104 if phone else 120),432
        for i,(label,num,den,accent,deep) in enumerate([
            ('Active days',active,365,'#ff436c','#c10c45'),
            ('Current streak',current,best,'#bbf747','#397400'),
            ('Public PRs merged',merged,prs,'#52dcff','#006bb5')]):
            r=(76-i*20) if phone else (89-i*23)
            base=f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke-width="{17 if phone else 20}" fill="none"'
            add(base+f' stroke="{deep if light else accent}" opacity=".15"/>')
            if den and num:
                add(base+f' stroke="{accent if not light or i!=1 else "#81c71d"}" pathLength="100" stroke-dasharray="{100*num/den} 100" stroke-linecap="round" transform="rotate(-90 {cx} {cy})"/>')
            x=203 if phone else 242
            text(x,358+i*66,label,16,dim,500)
            v=f'{num} days · best {den}' if i==1 else f'{num} of {den}'
            text(x,386+i*66,v,21 if phone else 25,deep if light else accent,650,'start',-.6)
        x,y,w=(0,564,420) if phone else (522,316,438)
        box(x,y,w,232)
        title(x+24,y+39,'Contributions')
        text(x+w-24,y+37,'365 days',16,dim,400,'end')
        text(x+22,y+106,f'{sum(counts):,}',62,ink,680,'start',-2)
        for i,v in enumerate(counts[-30:]):
            h=round(3+56*v/max(1,max(counts[-30:])),2)
            box(x+w-231+i*7,y+108-h,5,h,'#368bf6' if v else line,2.5)
        text(x+w-24,y+131,'Last 30 days',14,dim,400,'end')
        for i,(v,k) in enumerate([(len(repos),'Public repos'),(prs,'Total PRs'),(opened,'Open PRs')]):
            xx=x+24+i*int((w-40)/3)
            text(xx,y+181,v,31,ink,630)
            text(xx,y+207,k,16)
        y=812 if phone else 564
        box(0,y,W,347 if phone else 226)
        title(24,y+39,'Activity')
        text(W-24,y+38,today.strftime('%d %b %Y'),16,dim,400,'end')
        palette=['#dde3ec','#accff8','#65a6ef','#237be1','#00469c'] if light else ['#2a2c35','#183c6a','#205fba','#4099fa','#8feaff']
        for i,(date,n) in enumerate(zip(dates,counts)):
            col,row=divmod(i+dates[0].weekday(),7)
            step=14 if phone else 17.25
            x=23+(col%27 if phone else col)*step
            yy=y+86+(col//27*134 if phone else 0)
            if date.day<=7 and row==0 and col<51 and (not phone or col%27<25):
                text(x,yy-12,date.strftime('%b'),14)
            s=11.4 if phone else 14
            box(x,yy+row*step,s,s,palette[sum(n>=k for k in (1,3,6,10))],3.5)
        y=1175 if phone else 806
        w=420 if phone else 414
        box(0,y,w,332 if phone else 354)
        title(24,y+40,'Languages')
        text(w-24,y+39,'By code size',15,dim,400,'end')
        for i,(lang,size) in enumerate(top):
            yy=y+82+i*(43 if phone else 47)
            n=logos.get(lang)
            if n in symbols: icon(n,24,yy-20,29)
            else: text(25,yy+1,'‹/›',21,dim,700)
            text(64,yy+1,lang[:14],17,ink,550)
            box(198,yy-9,103,8,line,4)
            box(198,yy-9,round(103*size/top[0][1],2),8,['#7289ec','#358bff','#eebd2a','#20c5b1','#fa705c','#96959b'][i],4)
            text(w-24,yy+1,f'{size/total:.1%}',17,ink,550,'end')
        x,y,w=(0,1523,420) if phone else (430,806,530)
        box(x,y,w,333 if phone else 354)
        for group,items in enumerate((recent,pulls)):
            yy=y+37+group*(161 if phone else 170)
            title(x+24,yy,['Recent projects','Pull requests'][group])
            for i,item in enumerate(items):
                row=yy+37+37*i
                if group:
                    name=item['repository']['nameWithOwner'].split('/')[-1]
                    name=name[:20]+('…' if len(name)>20 else '')+' #'+str(item['number'])
                    status=item['state'].lower()
                    color={'merged':'#9864ed','open':'#28b466','closed':'#f45245'}[status]
                    path='M5 6 V16 M5 7 Q5 13 15 13 M5 1 a2.5 2.5 0 1 0 .01 0 M5 16 a2.5 2.5 0 1 0 .01 0 M17 10.5 a2.5 2.5 0 1 0 .01 0'
                else:
                    name=item['name'][:24]
                    status=dt.date.fromisoformat(item['pushedAt'][:10]).strftime('%d %b')
                    color='#409bff'
                    path='M2 17 V5 Q2 2 5 2 H18 V19 H5 Q2 19 2 16 Q2 13 5 13 H18 M6 6 H12'
                add(f'<path d="{path}" transform="translate({x+23} {row-16})" fill="none" stroke="{color}" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round"/>')
                text(x+56,row,name,16 if phone else 18,ink,500)
                text(x+w-24,row,status,15 if phone else 16,dim,400,'end')
        return '\n'.join(a+['</svg>',''])
    images={name:draw(phone,light) for phone,light,name in [(False,False,'dashboard.svg'),(True,False,'mobile.svg'),(False,True,'dashboard-light.svg'),(True,True,'mobile-light.svg')]}
    alt = f'Maulana Ahmad Bukhori · Full-stack developer · Malang, Indonesia. {sum(counts)} contributions in 365 days, {active} active days, current streak {current} days, best {best} days, {prs} public PRs ({merged} merged, {opened} open), {len(repos)} public repos. '
    alt += 'Tools: '+', '.join(next(k for k in logos if logos[k]==n) for n in dock)+'. '
    alt += ', '.join(f'{k} {v/total:.1%}' for k,v in top)
    lines = [f'<a href="{URL}?tab=overview">','  <picture>',
        '    <source media="(max-width: 620px) and (prefers-color-scheme: light)" srcset="mobile-light.svg">',
        '    <source media="(prefers-color-scheme: light) and (min-width: 621px)" srcset="dashboard-light.svg">',
        '    <source media="(max-width: 620px)" srcset="mobile.svg">',
        f'    <img src="dashboard.svg" width="100%" alt="{escape(alt)}">',
        '  </picture>','</a>', '',
        '[Portfolio ↗](https://www.maulanaportofolio.web.id/) &nbsp; · &nbsp; [Repositories ↗](https://github.com/Maulanahb?tab=repositories) &nbsp; · &nbsp; [Pull requests ↗](https://github.com/pulls?q=is%3Apr+author%3AMaulanahb+is%3Apublic)', '',
        '<details><summary>Statistik dan metode perhitungan</summary>', '',
        f'Diperbarui {today} UTC. Aktivitas dan streak mencakup 365 hari terakhir. PR publik dihitung sejak awal. Bahasa dihitung dari ukuran kode di repo publik milik sendiri, tanpa fork dan repo profil.', '',
        f'- {sum(counts)} kontribusi dalam {active} hari aktif',
        f'- Streak saat ini {current} hari · Terpanjang {best} hari',
        f'- {prs} PR publik · {merged} merged · {opened} open · {prs-merged-opened} closed tanpa merge',
        f'- {len(repos)} repo publik',
        '- '+', '.join(f'{k} {v/total:.1%}' for k,v in top),
        '', '</details>', '',
        f'<details><summary>Semua bahasa ({len(languages)}) dan teknologi ({len(tools)})</summary>', '',
        'Bahasa diurutkan berdasarkan ukuran kode. Framework dan alat diurutkan berdasarkan jumlah repo yang memakainya. Bagian atas menampilkan 12 logo pilihan secara otomatis. Inisial biru menandai teknologi tanpa logo di katalog. Data berasal dari repo publik non-fork di luar repo profil.', '',
        'Bahasa | Ukuran kode | Porsi', '--- | ---: | ---:']
    def tile(label):
        import re
        if label in logos:
            return f'icons/{logos[label]}.svg'
        # Neutral monograms distinguish missing marks from brand artwork.
        code=''.join(re.findall('[A-Z0-9]',label))[:3]
        if len(code)<2:code=label[:2]
        code={'Blade':'Bl','Dockerfile':'Df','Laravel Sanctum':'LS','Laravel Sail':'Sa','Recharts':'Rc','React Router':'RR','PHPUnit':'PU','Base UI':'UI','shadcn/ui':'sh','Livewire':'Lw','Puppeteer':'Pp','Objective-C':'OC','PostCSS':'PC'}.get(label,code)
        file='icons/tag-'+label.encode().hex()+'.svg'
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><rect width="64" height="64" rx="15" fill="#242938"/><text x="32" y="41" text-anchor="middle" font-family="Arial,sans-serif" font-size="{24 if len(code)>2 else 29}" font-weight="bold" fill="#b4d7ff">{escape(code)}</text></svg>'
        (ROOT/file).write_bytes(svg.encode())
        return file
    def badge(label):
        return f'<img src="{tile(label)}" width="24" height="24" alt="{escape(label)}"> {escape(label)}'
    for name in languages:
        ratio=sizes[name]/total
        pct=f'{ratio:.3%}' if ratio>=.00001 else '&lt;0.001%'
        lines.append(f'{badge(name)} | {sizes[name]:,} B | {pct}')
    lines.extend(['','Framework, library & tools | Repo publik','--- | ---:'])
    for t in tools:
        lines.append(f'{badge(t)} | {freq[t]}')
    lines.extend(['','Deteksi memakai deklarasi dependensi dan konfigurasi yang dikenali di branch bawaan. Termasuk dev dependencies. Jumlah repo tidak mengukur tingkat keahlian.', '',
                  '</details>', '', f'<details><summary>Semua repository publik ({len(repos)})</summary>', '',
                  'Repository | Bahasa dan teknologi | Last push (UTC)', '--- | --- | ---'])
    for r in repos:
        label=' · fork' if r['isFork'] else ' · profil' if r['name'].lower()==LOGIN.lower() else ''
        if r['isArchived']:label+=' · arsip'
        tech=list(dict.fromkeys([e['node']['name'] for e in r['languages']['edges']]+r['stack']))
        desc=' · '.join(map(escape,tech)) or '—'
        lines.append(f"[{r['name']}]({r['url']}){label} | {desc} | {(r['pushedAt'] or '—')[:10]}")
    lines.extend(['','</details>', '', f'<details><summary>Semua pull request publik ({prs})</summary>', '',
                  'Pull request | Status', '--- | ---'])
    for p in data['prs']['nodes']:
        lines.append(f"[{p['repository']['nameWithOwner']}#{p['number']}]({p['url']}) | {p['state'].lower()}")
    lines.extend(['','</details>'])
    return images,'\n'.join(lines)

def update(data, today):
    images,block = render(data,today)
    path = ROOT/'README.md'
    start,end = '<!-- dashboard:start -->','<!-- dashboard:end -->'
    old = path.read_text(encoding='utf-8-sig')
    if old.count(start)!=1 or old.count(end)!=1 or old.index(start)>old.index(end):
        raise ValueError('Check README markers')
    new = old.split(start)[0]+start+'\n'+block+'\n'+end+old.split(end)[1]
    for name,svg in images.items():
        (ROOT/name).write_bytes(svg.encode())
    path.write_bytes(new.encode())

if __name__=='__main__':
    update(*fetch())
