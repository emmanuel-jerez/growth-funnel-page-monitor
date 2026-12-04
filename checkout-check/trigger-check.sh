#!/usr/bin/env bash
# Network-read-only trigger probe. Never launches a browser or checkout.
set -euo pipefail
python3 - "$@" <<'PYTHON'
import sys, json, time, hashlib, subprocess, argparse, os, tempfile, re
from pathlib import Path
parser=argparse.ArgumentParser(description='Read-only CDN probe; exit 3 CHANGED, 0 UNCHANGED, other nonzero on error. No browser or notifications.')
parser.add_argument('state',type=Path)
parser.add_argument('source_dir',nargs='?',type=Path)
parser.add_argument('--update-state',type=Path,metavar='FILE',help='explicitly replace this local comparison state after printing')
args=parser.parse_args();state=args.state;ts=str(time.time_ns()//1000000)
out=args.source_dir or state.parent/('trigger-'+ts)
def refuse(message):
    print('Refusing --update-state: '+message,file=sys.stderr)
    raise SystemExit(2)

def validate_update_target(target):
    # Check both spelling and resolved destination so aliases cannot bypass evidence protection.
    protected={'staging-runs','catalog-snapshots','intents','source-snapshots','purchase-evidence',
               'discount-investigation','shipping-patterns','discovery-evidence','impact-check'}
    resolved=target.resolve()
    if protected.intersection(target.absolute().parts) or protected.intersection(resolved.parts):
        refuse('target is under a protected evidence directory: '+str(target))
    for parent in resolved.parents:
        if (parent/'case.json').is_file() or next(parent.glob('*/case.json'),None) is not None or next((parent/'cases').rglob('case.json'),None) is not None:
            refuse('target is under a directory containing case evidence: '+str(parent))
    if resolved.parent==Path(resolved.anchor) or next(resolved.parent.rglob('case.json'),None) is not None:
        refuse('target directory contains case evidence or is a filesystem root: '+str(resolved.parent))
    if resolved in {(out/n).resolve() for n in ('trigger-bundle.js','live-intents.json','trigger-state.json')}:
        refuse('comparison state must be separate from immutable probe captures')
    if target.is_symlink():refuse('symlink comparison state: '+str(target))
    if target.exists():
        try:
            previous_target=json.loads(target.read_text())
        except (OSError,ValueError,UnicodeError):
            refuse('existing file is not trigger-state JSON: '+str(target))
        if not isinstance(previous_target,dict) or not isinstance(previous_target.get('bundleSha256'),str) or not re.fullmatch(r'[0-9a-fA-F]{64}',previous_target['bundleSha256']) or not isinstance(previous_target.get('version'),str) or not previous_target['version'].strip():
            refuse('existing file is not trigger-state JSON (requires bundleSha256 and version): '+str(target))

if args.update_state:validate_update_target(args.update_state)
out.mkdir(parents=True,exist_ok=True)
for name in ('trigger-bundle.js','live-intents.json','trigger-state.json'):
    if (out/name).exists(): raise SystemExit('Refusing existing output: '+str(out/name))
def get(path):
    # No -L: never follow redirects. Keep the status separate from saved bytes.
    data=subprocess.check_output(['curl','--silent','--show-error','--fail','--max-time','30','--max-redirs','0','--write-out','\n%{http_code}','https://cdn-wf.beautyco.example/'+path+'?nc='+ts])
    body,status=data.rsplit(b'\n',1)
    if status!=b'200': raise RuntimeError('Unexpected status '+status.decode())
    return body
bundle=get('js/offers/eg41-quiz-gift-pack.js'); raw=get('assets/funnel-intents.json'); registry=json.loads(raw)
current={'bundleSha256':hashlib.sha256(bundle).hexdigest(),'version':registry['version'],'updatedAt':registry['updatedAt']}
previous=json.loads(state.read_text()) if state.exists() else {}
for name,data in [('trigger-bundle.js',bundle),('live-intents.json',raw),('trigger-state.json',(json.dumps(current,indent=2)+'\n').encode())]:
    with (out/name).open('xb') as f:f.write(data)
print('bundle SHA-256:',current['bundleSha256'])
print('registry version:',current['version'],'updatedAt:',current['updatedAt'])
changed=any(previous.get(k)!=v for k,v in current.items())
print('CHANGED' if changed else 'UNCHANGED')
print('Saved:',out,flush=True)
if args.update_state:
    target=args.update_state
    validate_update_target(target)
    target.parent.mkdir(parents=True,exist_ok=True)
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',dir=target.parent,prefix='.'+target.name+'-',delete=False) as f:
            temporary=Path(f.name);f.write(json.dumps(current,indent=2)+'\n')
        validate_update_target(target)
        os.replace(temporary,target)
    finally:
        if temporary and temporary.exists():temporary.unlink()
    print('Updated comparison state:',target)
raise SystemExit(3 if changed else 0)
PYTHON
