import json, subprocess, time, re
from pathlib import PurePosixPath

def api(path, body=None):
    args=['gh','api',path]
    if body: args+=['--input','-']
    for attempt in range(3):
        try:
            result=json.loads(subprocess.check_output(args,input=json.dumps(body).encode() if body else None,timeout=55))
            if isinstance(result,dict) and result.get('errors'):
                raise ValueError('Incomplete API result')
            return result
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
            if attempt==2: raise
            time.sleep(3)

def inventory(repos,login):
    targets=[]
    for r in repos:
        r['manifests']={}
        r['tools']=[]
        if not r['defaultBranchRef'] or r['name'].lower()==login.lower():continue
        sha=r['defaultBranchRef']['target']['oid']
        tree=api(f"repos/{login}/{r['name']}/git/trees/{sha}?recursive=1")
        if tree['truncated']: raise ValueError('Incomplete tree for '+r['name'])
        for blob in tree['tree']:
            if blob['type']!='blob':continue
            path=PurePosixPath(blob['path'])
            if set(path.parts)&{'vendor','node_modules','.venv','dist','build','target','.next','Pods','.dart_tool','coverage','third_party'}:continue
            if path.name in {'package.json','composer.json','pubspec.yaml','requirements.txt','pyproject.toml','Cargo.toml','Gemfile','go.mod','pom.xml','build.gradle','build.gradle.kts','deno.json'} and blob.get('size',0)<500000:
                targets.append((r,str(path),blob['sha']))
            if str(path).startswith('.github/workflows/') and path.suffix in ('.yml','.yaml'):r['tools'].append('GitHub Actions')
            if path.name in ('Dockerfile','docker-compose.yml','compose.yaml'):r['tools'].append('Docker')
            if path.name in ('wrangler.toml','wrangler.jsonc'):r['tools'].append('Cloudflare')
    for i in range(0,len(targets),30):
        batch=targets[i:i+30]
        fields=[]
        for j,(repo,path,oid) in enumerate(batch):
            fields.append('r%d:repository(owner:%s,name:%s){object(oid:%s){... on Blob{text}}}'%(j,json.dumps(login),json.dumps(repo['name']),json.dumps(oid)))
        items=api('graphql',{'query':'{'+ ' '.join(fields)+'}'})['data']
        for j,(repo,path,oid) in enumerate(batch):
            repo['manifests'][path]=items['r'+str(j)]['object']['text'] or ''
        time.sleep(.5)

PACKAGES={
    'laravel/framework':'Laravel','react':'React','react-native':'React Native','next':'Next.js',
    'vue':'Vue.js','nuxt':'Nuxt','astro':'Astro','@angular/core':'Angular','svelte':'Svelte',
    'tailwindcss':'Tailwind CSS','bootstrap':'Bootstrap','alpinejs':'Alpine.js','jquery':'jQuery',
    'express':'Express','@nestjs/core':'NestJS','vite':'Vite','webpack':'Webpack','prisma':'Prisma',
    'firebase':'Firebase','firebase-admin':'Firebase','@supabase/supabase-js':'Supabase',
    'electron':'Electron','@tauri-apps/api':'Tauri','@inertiajs/react':'Inertia.js',
    'inertiajs/inertia-laravel':'Inertia.js','@inertiajs/vue3':'Inertia.js','livewire/livewire':'Livewire',
    'symfony/framework-bundle':'Symfony','codeigniter4/framework':'CodeIgniter','three':'Three.js',
    'vitest':'Vitest','jest':'Jest','cypress':'Cypress','@playwright/test':'Playwright',
    'playwright':'Playwright','phpunit/phpunit':'PHPUnit','pestphp/pest':'Pest',
    'framer-motion':'Motion','motion':'Motion','sass':'Sass','@mui/material':'Material UI',
    'solid-js':'SolidJS','pinia':'Pinia','redux':'Redux','@reduxjs/toolkit':'Redux','@remix-run/react':'Remix',
    '@cloudflare/workers-types':'Cloudflare','wrangler':'Cloudflare','aws-sdk':'AWS',
    'mongoose':'MongoDB','mysql2':'MySQL','pg':'PostgreSQL','better-sqlite3':'SQLite',
    'fastify':'Fastify','hono':'Hono','@sveltejs/kit':'SvelteKit','@astrojs/react':'React',
    '@astrojs/tailwind':'Tailwind CSS','@tailwindcss/vite':'Tailwind CSS','@tailwindcss/postcss':'Tailwind CSS',
    'laravel-vite-plugin':'Vite','@playwright/experimental-ct-react':'Playwright'
}
def detect(repo):
    tech=set(repo['tools'])
    for filename,raw in repo['manifests'].items():
        name=PurePosixPath(filename).name
        if name.endswith('.json'):
            try: obj=json.loads(raw.lstrip('\ufeff'))
            except ValueError: continue
            if not isinstance(obj,dict):continue
            for group in ['dependencies','devDependencies','peerDependencies','optionalDependencies','require','require-dev','imports']:
                deps=obj.get(group)
                if not isinstance(deps,dict):continue
                tech.update(PACKAGES[p] for p in deps if p in PACKAGES)
                if any(p.startswith('@aws-sdk/') for p in deps):tech.add('AWS')
        elif name=='pubspec.yaml':
            for key,label in [('flutter','Flutter'),('firebase_core','Firebase'),('supabase_flutter','Supabase'),('sqflite','SQLite')]:
                if re.search(r'(?m)^\s+'+key+r'\s*:',raw):tech.add(label)
        else:
            for key,label in [('django','Django'),('fastapi','FastAPI'),('flask','Flask'),('pytest','pytest'),('torch','PyTorch'),('tensorflow','TensorFlow'),('rails','Rails'),('actix-web','Actix'),('tauri','Tauri'),('spring-boot','Spring'),('gin-gonic/gin','Gin')]:
                if re.search(r'(?im)^\s*(?!#).*?(?<![\w-])'+key+r'(?!\w)',raw):tech.add(label)
    return sorted(tech)
PACKAGES.update({'shadcn':'shadcn/ui','@radix-ui/react-dialog':'Radix UI','@base-ui/react':'Base UI','laravel/dusk':'Laravel Dusk','puppeteer':'Puppeteer','postcss':'PostCSS','recharts':'Recharts','chart.js':'Chart.js','react-router-dom':'React Router','@google/genai':'Google Gen AI','esbuild':'esbuild','laravel/sail':'Laravel Sail','laravel/sanctum':'Laravel Sanctum','laravel/breeze':'Laravel Breeze'})

ALIASES={'Shell':'Bash','PowerShell':'Powershell','C++':'CPP','C#':'CS','Go':'GoLang','Tailwind CSS':'TailwindCSS','GitHub Actions':'GithubActions','Three.js':'ThreeJS','Vue.js':'VueJS','Alpine.js':'AlpineJS','Express':'ExpressJS','Next.js':'NextJS','Nuxt':'NuxtJS','Material UI':'MaterialUI','jQuery':'JQuery','Objective-C':None,'Dockerfile':'Docker'}
def mark(label):
    return ALIASES.get(label,label)

def ensure_icons(labels,root):
    """Only read catalogued artwork at a fixed upstream revision."""
    import xml.etree.ElementTree as ET
    from urllib.request import urlopen
    from urllib.error import URLError
    catalog=json.loads((root/'scripts/icons.json').read_text())
    available={}
    for label in labels:
        key=mark(label)
        if key not in catalog:continue
        dest=root/'icons'/(key+'.svg')
        if not dest.exists():
            try:
                url='https://raw.githubusercontent.com/tandpfun/skill-icons/7f7e691e71aec64e8354bf697835e009d1ad80f8/icons/'+catalog[key]
                with urlopen(url,timeout=10) as response:
                    raw=response.read(240000)
                svg=ET.fromstring(raw)
                if svg.get('viewBox')!='0 0 256 256': continue
                if any(e.tag.split('}')[-1] in ('script','foreignObject','style') or any(k.lower().startswith('on') or (k.endswith('href') and not v.startswith(('#','data:image/png;base64,'))) for k,v in e.attrib.items()) for e in svg.iter()):continue
                dest.write_bytes(raw)
            except (URLError,TimeoutError,ET.ParseError):
                continue
        available[label]=key
    return available
