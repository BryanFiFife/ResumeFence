from __future__ import annotations
import argparse,json,subprocess,sys
from pathlib import Path
from .core import FenceError,capture_manifest,load_manifest,verify_manifest

def _json_spec(s):
    if '::' not in s:raise argparse.ArgumentTypeError('JSON check must be PATH::/pointer')
    a,b=s.split('::',1);return a,b

def main(argv=None):
    p=argparse.ArgumentParser(prog='resumefence',description='Revalidate state before a paused agent workflow resumes');sub=p.add_subparsers(dest='cmd',required=True)
    c=sub.add_parser('capture');c.add_argument('--id',required=True);c.add_argument('--root',default='.');c.add_argument('--file',action='append',default=[]);c.add_argument('--dir',action='append',default=[]);c.add_argument('--json',dest='json_checks',action='append',type=_json_spec,default=[]);c.add_argument('--ttl',type=int);c.add_argument('-o','--output',required=True)
    v=sub.add_parser('verify');v.add_argument('manifest');v.add_argument('--root');v.add_argument('--json',action='store_true')
    r=sub.add_parser('run');r.add_argument('manifest');r.add_argument('--root');r.add_argument('command',nargs=argparse.REMAINDER)
    ns=p.parse_args(argv)
    try:
        if ns.cmd=='capture':
            m=capture_manifest(ns.id,ns.root,ns.file,ns.dir,ns.json_checks,ns.ttl);Path(ns.output).write_text(json.dumps(m,indent=2,sort_keys=True)+'\n');print(ns.output);return 0
        m=load_manifest(ns.manifest);res=verify_manifest(m,ns.root)
        if ns.cmd=='verify':
            if ns.json:print(json.dumps(res.to_dict(),indent=2,sort_keys=True))
            else:
                print('RESUME OK' if res.valid else 'RESUME BLOCKED')
                for x in res.results:print(f"  {x.kind}:{x.path}: {'ok' if x.ok else x.reason}")
                for reason in res.reasons:print(f'  reason: {reason}')
            return 0 if res.valid else 2
        if not res.valid:print('resumefence: checkpoint no longer valid',file=sys.stderr);return 2
        cmd=ns.command
        if cmd and cmd[0]=='--':cmd=cmd[1:]
        if not cmd:raise FenceError('run requires a command after --')
        return subprocess.run(cmd,check=False).returncode
    except (FenceError,OSError) as e:print(f'resumefence: {e}',file=sys.stderr);return 3
if __name__=='__main__':raise SystemExit(main())
