"""Owner-approved binding lifecycle. No shell, build scripts or package hooks."""
import asyncio
import copy
import hashlib
import json
import os
import platform
import re
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.error import HTTPError, URLError

from .config import AppConfig, CLIConfig, valid_resource_key
from .runner import ProcessRunner
from .server import build_server

NAME = re.compile(r'[a-z][a-z0-9_-]{0,62}')
REPO = r'[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+'
PART = r'[A-Za-z0-9_+.-]+'
SHA = re.compile(r'[a-fA-F0-9]{64}')
RESERVED = {'manage_clis', 'propose_cli_binding'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source_repo(url):
    m = re.fullmatch(r'https://github\.com/('+REPO+r')(?:/releases/download/'+PART+'/'+PART+r')?/?', url)
    require(m and not any(p in {'.','..'} for p in url.split('/')), 'Expected a GitHub repository or versioned release asset URL')
    return m[1]


def check_skill(url):
    url=re.sub(r'^https://github\.com/('+REPO+r')/blob/',r'https://raw.githubusercontent.com/\1/',url)
    prefix=r'(?:https://raw\.githubusercontent\.com/'+REPO+r'/|https://cdn\.jsdelivr\.net/gh/'+REPO+'@)'
    require(re.fullmatch(prefix+r'[0-9a-f]{40}/(?:'+PART+r'/)*'+PART+r'\.md',url)
            and not any(p in {'.','..'} for p in url.split('/')), 'Skill must be a GitHub or jsDelivr Markdown URL pinned to a full commit')
    return url


def fetch(url, limit):
    if url.startswith('https://raw.githubusercontent.com/'):
        # Same public repository, commit and path; no token or user-selected
        # redirect host. Some deployments cannot reach the raw content domain.
        owner,repo,commit,path=urlsplit(check_skill(url)).path.lstrip('/').split('/',3)
        api=f'https://api.github.com/repos/{owner}/{repo}/contents/{path}?ref={commit}'
        try:return _download(api,limit,github_raw=True)
        except (OSError,ValueError):pass
    return _download(url,limit)


def _download(url, limit, github_raw=False):
    class Redirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            dest = urlsplit(newurl)
            require(url.startswith('https://github.com/') and dest.scheme=='https' and
                    dest.netloc in {'release-assets.githubusercontent.com','objects.githubusercontent.com'},
                    'Unexpected redirect for release or Skill')
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    start = time.monotonic()
    for attempt in range(2):
        try:
            headers={'User-Agent':'CLI2MCP-Bindings'}
            if github_raw:headers['Accept']='application/vnd.github.raw+json'
            with build_opener(Redirect()).open(Request(url,headers=headers), timeout=20) as r:
                if github_raw:
                    require(r.headers.get_content_type() in {'application/vnd.github.raw+json','application/vnd.github.raw','text/plain','application/octet-stream'},
                            'GitHub did not return raw document bytes')
                chunks=bytearray()
                while len(chunks)<=limit and time.monotonic()-start<90:
                    block=r.read(min(65536,limit+1-len(chunks)))
                    if not block:return bytes(chunks)
                    chunks.extend(block)
                raise ValueError('Download exceeded size or time limit')
        except HTTPError as exc:
            if attempt or exc.code not in (502,503,504):
                raise ValueError(f'Download from {urlsplit(url).hostname} failed: HTTP {exc.code}') from None
        except (URLError,TimeoutError,ConnectionError) as exc:
            if attempt:raise ValueError(f'Download from {urlsplit(url).hostname} failed: {type(exc).__name__}') from None


def file_hash(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


class Bindings:
    def __init__(self, config, policy_file):
        self.config=config
        raw=json.loads(policy_file.read_text(encoding='utf8'))
        require(isinstance(raw,dict) and set(raw)=={'public_url','state_dir','admin_sha256','existing','release_repositories'}, 'Invalid binding policy fields')
        self.url=raw['public_url'].rstrip('/')
        u=urlsplit(self.url)
        require(u.hostname and not u.username and not u.password and not u.query and not u.fragment and
                u.path in {'','/'} and (u.scheme=='https' or (u.scheme=='http' and u.hostname in {'localhost','127.0.0.1','::1'})), 'public_url must be an HTTPS origin (HTTP on loopback only)')
        require(config.server.endpoint.rstrip('/')!='/bindings','Management and MCP routes collide')
        self.secret_hash=raw['admin_sha256']
        require(SHA.fullmatch(self.secret_hash), 'admin_sha256 must hash a high-entropy owner token')
        self.secret_hash=self.secret_hash.lower()
        require(isinstance(raw['existing'],dict) and isinstance(raw['release_repositories'],list),'Invalid trust policy')
        self.existing={}
        for repo,path in raw['existing'].items():
            require(re.fullmatch(REPO,repo) and Path(path).is_absolute(),'Existing mappings require repo and absolute executable')
            self.existing[repo.lower()]=Path(path)
        self.trusted={source_repo('https://github.com/'+s).lower() for s in raw['release_repositories']}
        self.root=(policy_file.parent/raw['state_dir']).resolve()
        self.root.mkdir(parents=True,exist_ok=True)
        self.writer=(self.root/'writer.lock').open('a+b')
        try:
            if os.name=='nt':
                import msvcrt
                self.writer.seek(0);msvcrt.locking(self.writer.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.writer,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            self.writer.close()
            raise ValueError('Binding state already has an active writer') from None
        try:
            self._load_state()
        except BaseException:
            self.close()
            raise

    def _load_state(self):
        self.db=self.root/'bindings.json'
        self.data=json.loads(self.db.read_text(encoding='utf8')) if self.db.exists() else {'requests':{},'active':{}}
        require(isinstance(self.data,dict) and
                all(isinstance(self.data.get(k),dict) for k in ('active','requests')),
                'Invalid binding state: expected active and requests mappings')
        static_names={v.casefold() for c in self.config.clis for v in (c.name,c.tool_name)}
        self.reserved=RESERVED|static_names
        require(not RESERVED.intersection(static_names), 'Static CLI conflicts with setup tool')
        self.lock=asyncio.Lock()
        self.live={}
        self.unavailable={}
        self.gates={}
        for name,record in self.data['active'].items():
            require(name not in self.reserved,'Persisted binding conflicts with static CLI')
            try:self.live[name]=self.restore(name,record)
            except (OSError,ValueError) as exc:self.unavailable[name]=str(exc)

        # Earlier releases left competing proposals open after publication.
        if self._supersede_open(self.data,lambda r:r['base']!=self.revision(r['name'])):
            self.commit(self.data)

    def close(self):
        self.writer.close()

    def restore(self,name,record):
        required=('mode','command','repo','revision','sha256','skill_sha256','probe_output')
        require(isinstance(record,dict) and all(isinstance(record.get(k),str) for k in required),
                'Invalid binding record: missing or mistyped fields')
        require(NAME.fullmatch(name) and re.fullmatch('[a-f0-9]{32}',record['revision']) and
                record['mode'] in {'existing','release'},'Invalid binding identity or mode')
        command=Path(record['command'])
        if record['mode']=='existing':
            require(command==self.existing.get(record['repo'].lower()),'Existing executable no longer approved by policy')
        else:
            require(record['repo'].lower() in self.trusted and command.resolve().is_relative_to(self.root),'Release no longer approved')
        skill=self.root/record['revision']/'SKILL.md'
        require(file_hash(command)==record['sha256'] and file_hash(skill)==record['skill_sha256'],'Persisted executable or Skill no longer matches verified bytes')
        references={}
        hashes=record.get('reference_hashes',{})
        require(isinstance(hashes,dict) and len(hashes)<=8,'Invalid saved Skill references')
        for i,(key,digest) in enumerate(sorted(hashes.items())):
            path=skill.parent/f'reference-{i}.md'
            require(valid_resource_key(key) and file_hash(path)==digest,'Persisted Skill reference no longer matches verified bytes')
            references[key]=path
        return self.endpoint(name,command,skill,references)

    def endpoint(self,name,command,skill,references):
        cwd=self.root/'work'/name
        cwd.mkdir(parents=True,exist_ok=True)
        cli=CLIConfig(name,str(command),name,cwd=cwd,product_skill=skill,skill_resources=references)
        return build_server(AppConfig(self.config.server,(cli,),self.config.source_path))

    def commit(self,data):
        tmp=self.db.with_suffix('.tmp')
        with tmp.open('w',encoding='utf8') as f:
            json.dump(data,f,indent=2);f.flush();os.fsync(f.fileno())
        tmp.replace(self.db)
        self.data=data

    def request(self,rid):
        require(rid in self.data['requests'],'Unknown request')
        return self.data['requests'][rid]

    def revision(self,name):
        record=self.data['active'].get(name)
        revision=record.get('revision') if isinstance(record,dict) else None
        return revision if isinstance(revision,str) else ''

    async def submit(self,name,source,skill):
        require(NAME.fullmatch(name) and name not in self.reserved,'Invalid or reserved tool name')
        require(name not in {'con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10))},'Reserved filesystem name')
        repo=source_repo(source);skill=check_skill(skill)
        async with self.lock:
            rid=uuid.uuid4().hex;data=copy.deepcopy(self.data)
            data['requests'][rid]=dict(name=name,repo=repo,source=source,skill=skill,status='pending',base=self.revision(name))
            self.commit(data);return rid

    def info(self,rid=''):
        result=dict(management_url=self.url+'/bindings',platform=platform.system(),architecture=platform.machine(),
                    bound=sorted(self.live))
        if rid:
            r=self.request(rid);repo=r['repo'].lower()
            result.update(request=r,existing_available=repo in self.existing and self.existing[repo].is_file(),
                          release_allowed=repo in self.trusted,probe=['--version'])
        return result

    async def propose(self,rid,mode,asset='',sha256='',reason='',references=None):
        async with self.lock:
            r=self.request(rid);require(r['status']=='pending','Request already has a proposal; create a new request')
            repo=r['repo'].lower()
            references=[] if references is None else references
            require(isinstance(references,list) and len(references)<=8 and
                    all(valid_resource_key(k) and len(k)<=256 and k.endswith('.md') for k in references)
                    and len(set(references))==len(references), 'Expected at most eight distinct relative Markdown paths')
            require(mode!='manual' or not references,'Manual proposals cannot publish documents')
            if mode=='release':
                require(repo in self.trusted and source_repo(asset).lower()==repo and '/releases/download/' in asset
                        and not asset.endswith('/') and SHA.fullmatch(sha256),'Release must match trusted repository, versioned asset and SHA256')
                require('/releases/download/' not in r['source'] or asset==r['source'],'Asset differs from the user-selected release')
            elif mode=='existing':
                require(repo in self.existing and self.existing[repo].is_file(),'No operator-approved existing executable')
            else:
                require(mode=='manual' and 0<len(reason.strip())<=500,'Unsupported plan; provide a short manual-resolution reason')
            data=copy.deepcopy(self.data)
            data['requests'][rid].update(mode=mode,asset=asset if mode=='release' else '',sha256=sha256.lower() if mode=='release' else '',
                                        references=sorted(references),reason=reason[:500],status='manual' if mode=='manual' else 'proposed')
            self.commit(data)
            return self.info(rid)

    def prepare(self,r,rev):
        repo=r['repo'].lower()
        require((r['mode']=='release' and repo in self.trusted) or
                (r['mode']=='existing' and repo in self.existing),'Source is no longer approved by deployment policy')
        folder=self.root/rev;folder.mkdir()
        def snapshot(url,path):
            doc=fetch(url,512*1024)
            require(doc.decode('utf-8').strip() and b'\0' not in doc,'Skill must be nonempty UTF-8 Markdown')
            path.write_bytes(doc)
            return hashlib.sha256(doc).hexdigest()

        skill=folder/'SKILL.md'
        skill_hash=snapshot(r['skill'],skill)
        references={}
        reference_hashes={}
        for i,key in enumerate(sorted(r.get('references',[]))):
            path=folder/f'reference-{i}.md'
            reference_hashes[key]=snapshot(check_skill(r['skill'].rsplit('/',1)[0]+'/'+key),path)
            references[key]=path
        if r['mode']=='existing':
            command=self.existing[r['repo'].lower()]
        else:
            blob=fetch(r['asset'],64*1024*1024)
            require(hashlib.sha256(blob).hexdigest()==r['sha256'],'Release SHA256 mismatch')
            signatures={'Windows':(b'MZ',),'Linux':(b'\x7fELF',),'Darwin':(bytes.fromhex('cffaedfe'),bytes.fromhex('cafebabe'))}
            require(blob.startswith(signatures.get(platform.system(),())), 'Expected a native standalone binary for the server OS; archives and scripts require manual provisioning')
            command=folder/('cli.exe' if os.name=='nt' else 'cli');command.write_bytes(blob);command.chmod(0o700)
        return command,skill,file_hash(command),skill_hash,references,reference_hashes

    async def approve(self,rid):
        async with self.lock:
            r=self.request(rid);name=r['name']
            require(r['status']=='proposed' and r['base']==self.revision(name),'Stale or unapproved plan')
            rev=uuid.uuid4().hex;data=copy.deepcopy(self.data)
            try:
                cmd,skill,bhash,shash,references,reference_hashes=await asyncio.to_thread(self.prepare,r,rev)
                require(cmd.suffix.lower() not in {'.cmd','.bat'},'Batch wrappers require manual provisioning')
                result=await ProcessRunner(10,4096).run(str(cmd),['--version'],cwd=self.root/rev)
                require(result.exit_code==0 and not result.timed_out,'CLI --version failed; check OS, architecture, dependencies and execution permissions')
                endpoint=self.endpoint(name,cmd,skill,references)
            except (OSError,ValueError) as exc:
                data['requests'][rid].update(status='failed',error=str(exc)[:400]);self.commit(data);raise
            data['active'][name]=dict(revision=rev,repo=r['repo'],source=r['source'],skill=r['skill'],asset=r['asset'],mode=r['mode'],
                                      reference_hashes=reference_hashes,
                                      command=str(cmd),sha256=bhash,skill_sha256=shash,probe_output=(result.stdout or result.stderr).strip()[:256])
            data['requests'][rid]['status']='bound'
            self._supersede_open(data,lambda r:r['name']==name)
            self.commit(data);self.live={**self.live,name:endpoint};self.unavailable.pop(name,None)

    @staticmethod
    def _supersede_open(data,obsolete):
        changed=False
        for request in data['requests'].values():
            if request['status'] in {'pending','proposed'} and obsolete(request):
                request['status']='superseded'
                changed=True
        return changed

    async def unbind(self,name,revision):
        async with self.lock:
            require(name in self.data['active'] and self.revision(name)==revision,'Stale binding')
            data=copy.deepcopy(self.data);del data['active'][name]
            # Invalidate pending revisions too (including initial-create ABA).
            self._supersede_open(data,lambda r:r['name']==name)
            self.commit(data);self.live={k:v for k,v in self.live.items() if k!=name};self.unavailable.pop(name,None)
