from __future__ import annotations
from dataclasses import dataclass,asdict
from hashlib import sha256
import json,os,time
from pathlib import Path
from typing import Any,Iterable

class FenceError(ValueError): pass
DEFAULT_EXCLUDES={'.git','__pycache__','.venv','node_modules'}

def _hash_bytes(b:bytes)->str:return sha256(b).hexdigest()
def _regular_file_digest(p:Path)->str:
    try:p.lstat()
    except OSError as e:raise FenceError(f'cannot stat {p}: {e}') from e
    if p.is_symlink():raise FenceError(f'refusing symlink: {p}')
    if not p.is_file():raise FenceError(f'not a regular file: {p}')
    h=sha256()
    try:
        with p.open('rb') as f:
            for c in iter(lambda:f.read(1024*1024),b''):h.update(c)
    except OSError as e:raise FenceError(f'cannot read {p}: {e}') from e
    return h.hexdigest()

def _dir_digest(p:Path,excludes:set[str]|None=None)->tuple[str,int]:
    excludes=DEFAULT_EXCLUDES if excludes is None else excludes
    if p.is_symlink():raise FenceError(f'refusing symlink directory: {p}')
    if not p.is_dir():raise FenceError(f'not a directory: {p}')
    rows=[]
    for base,dirs,files in os.walk(p,followlinks=False):
        basep=Path(base)
        dirs[:]=sorted(d for d in dirs if d not in excludes)
        for d in dirs:
            q=basep/d
            if q.is_symlink():raise FenceError(f'refusing symlink inside directory: {q}')
        for name in sorted(files):
            if name in excludes:continue
            q=basep/name
            if q.is_symlink():raise FenceError(f'refusing symlink inside directory: {q}')
            rel=q.relative_to(p).as_posix();rows.append((rel,_regular_file_digest(q)))
    payload=json.dumps(rows,separators=(',',':'),ensure_ascii=False).encode()
    return _hash_bytes(payload),len(rows)

def _pointer(doc:Any,pointer:str)->Any:
    if pointer=='':return doc
    if not isinstance(pointer,str) or not pointer.startswith('/'):raise FenceError('JSON pointer must be empty or start with /')
    cur=doc
    for raw in pointer.split('/')[1:]:
        token=raw.replace('~1','/').replace('~0','~')
        if isinstance(cur,dict):
            if token not in cur:raise FenceError(f'JSON pointer missing key: {token}')
            cur=cur[token]
        elif isinstance(cur,list):
            if not token.isdigit():raise FenceError(f'JSON pointer expected list index: {token}')
            i=int(token)
            if i>=len(cur):raise FenceError(f'JSON pointer index out of range: {i}')
            cur=cur[i]
        else:raise FenceError(f'JSON pointer traverses scalar at {token}')
    return cur

def _json_value_digest(path:Path,pointer:str)->str:
    if path.is_symlink():raise FenceError(f'refusing symlink JSON file: {path}')
    try:doc=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,json.JSONDecodeError) as e:raise FenceError(f'cannot load JSON {path}: {e}') from e
    val=_pointer(doc,pointer);b=json.dumps(val,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode();return _hash_bytes(b)

def _rel(root:Path,path:str|Path)->tuple[Path,str]:
    p=Path(path)
    candidate=(root/p) if not p.is_absolute() else p
    q=Path(os.path.abspath(candidate))
    try: rel=q.relative_to(root)
    except ValueError as e: raise FenceError(f'path escapes root: {q}') from e
    cur=root
    for part in rel.parts:
        cur=cur/part
        if cur.is_symlink(): raise FenceError(f'refusing symlink path component: {cur}')
    return q,rel.as_posix()

def capture_manifest(checkpoint_id:str,root:str|Path='.',files:Iterable[str]=(),dirs:Iterable[str]=(),json_checks:Iterable[tuple[str,str]]=(),ttl_seconds:int|None=None,now:int|None=None)->dict[str,Any]:
    if not isinstance(checkpoint_id,str) or not checkpoint_id.strip():raise FenceError('checkpoint_id must be non-empty')
    rootp=Path(root).resolve()
    if not rootp.is_dir():raise FenceError('root must be a directory')
    if ttl_seconds is not None and (not isinstance(ttl_seconds,int) or isinstance(ttl_seconds,bool) or ttl_seconds<=0):raise FenceError('ttl_seconds must be integer > 0')
    now=int(time.time()) if now is None else int(now);checks=[];seen=set()
    for path in files:
        q,r=_rel(rootp,path);key=('file',r)
        if key in seen:continue
        seen.add(key);checks.append({'kind':'file','path':r,'sha256':_regular_file_digest(q)})
    for path in dirs:
        q,r=_rel(rootp,path);key=('dir',r)
        if key in seen:continue
        seen.add(key);dig,count=_dir_digest(q);checks.append({'kind':'dir','path':r,'sha256':dig,'files':count})
    for path,pointer in json_checks:
        q,r=_rel(rootp,path);key=('json',r,pointer)
        if key in seen:continue
        seen.add(key);checks.append({'kind':'json','path':r,'pointer':pointer,'sha256':_json_value_digest(q,pointer)})
    if not checks:raise FenceError('at least one check is required')
    checks.sort(key=lambda x:(x['kind'],x['path'],x.get('pointer','')))
    return {'version':1,'checkpoint_id':checkpoint_id.strip(),'created_at':now,'expires_at':None if ttl_seconds is None else now+ttl_seconds,'root':str(rootp),'checks':checks}

@dataclass(frozen=True)
class CheckResult:
    kind:str;path:str;ok:bool;reason:str=''
@dataclass(frozen=True)
class Verification:
    checkpoint_id:str;valid:bool;checked_at:int;results:tuple[CheckResult,...];reasons:tuple[str,...]
    def to_dict(self):return {'checkpoint_id':self.checkpoint_id,'valid':self.valid,'checked_at':self.checked_at,'results':[asdict(x) for x in self.results],'reasons':list(self.reasons)}

def verify_manifest(manifest:dict[str,Any],root_override:str|Path|None=None,now:int|None=None)->Verification:
    if not isinstance(manifest,dict) or manifest.get('version')!=1:raise FenceError('unsupported or malformed manifest')
    cid=manifest.get('checkpoint_id');checks=manifest.get('checks');base=manifest.get('root')
    if not isinstance(cid,str) or not cid.strip():raise FenceError('invalid checkpoint_id')
    if not isinstance(checks,list) or not checks:raise FenceError('checks must be a non-empty list')
    rootp=Path(root_override if root_override is not None else base).resolve()
    if not rootp.is_dir():raise FenceError('verification root must be a directory')
    now=int(time.time()) if now is None else int(now);reasons=[];exp=manifest.get('expires_at')
    if exp is not None:
        if not isinstance(exp,int) or isinstance(exp,bool):raise FenceError('expires_at must be integer or null')
        if now>=exp:reasons.append('checkpoint expired')
    results=[]
    for c in checks:
        if not isinstance(c,dict) or c.get('kind') not in {'file','dir','json'}:raise FenceError('invalid check entry')
        path=c.get('path');expected=c.get('sha256')
        if not isinstance(path,str) or not isinstance(expected,str) or len(expected)!=64:raise FenceError('invalid check path or digest')
        try:q,r=_rel(rootp,path)
        except FenceError as e:results.append(CheckResult(c['kind'],path,False,str(e)));continue
        try:
            if c['kind']=='file':actual=_regular_file_digest(q)
            elif c['kind']=='dir':actual,_=_dir_digest(q)
            else:
                ptr=c.get('pointer')
                if not isinstance(ptr,str):raise FenceError('json check missing pointer')
                actual=_json_value_digest(q,ptr)
            ok=hmac_compare(actual,expected);results.append(CheckResult(c['kind'],path,ok,'' if ok else 'digest changed'))
        except FenceError as e:results.append(CheckResult(c['kind'],path,False,str(e)))
    if any(not x.ok for x in results):reasons.append('one or more checkpoint preconditions changed')
    return Verification(cid,not reasons,now,tuple(results),tuple(reasons))

def hmac_compare(a:str,b:str)->bool:
    import hmac
    return hmac.compare_digest(a,b)

def load_manifest(path:str|Path)->dict[str,Any]:
    try:d=json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError,json.JSONDecodeError) as e:raise FenceError(str(e)) from e
    if not isinstance(d,dict):raise FenceError('top-level JSON must be object')
    return d
