from pathlib import Path
import json, hashlib
root=Path(__file__).resolve().parents[1]
old=(root/'staging-runs/2026-09-29-matrix/source/r2-tooling-before/harness.mjs').read_text()
new=(root/'checkout-check/harness.mjs').read_text()
checks=[]
for label,a,b in [('network route',' await ctx.route',' const page=await ctx.newPage()'),('submit and sensitive blockers',"  document.addEventListener('submit'",'\n });\n await ctx.route'),('screenshot fallback',' async function shot',' const root='),('address allowlist and initial fills','    const fill=','    await sleep(12000);'),('frame field audit','    log.checkoutFrameFieldAudits=[];','    await shot(`${dir}/after-address.png`'),('destination token and reads','  await snapshot();','  if(t.address')]:
    x=old[old.index(a):old.index(b,old.index(a))]
    end='    const intendedAddress=' if label=='address allowlist and initial fills' else b
    y=new[new.index(a):new.index(end,new.index(a))]
    checks.append((label,x==y))
a=old.index('    log.orderSummary=await page.evaluate(')+len('    log.orderSummary=await page.evaluate(')
b=old.index('    log.checkoutFrameFieldAudits=',a);x=old[a:b].strip()
a=new.index('    const extractOrderSummary=async()=>page.evaluate(')+len('    const extractOrderSummary=async()=>page.evaluate(')
b=new.index('    log.orderSummary=await extractOrderSummary();',a);y=new[a:b].strip()
checks.append(('structured extraction body',x==y))
oldclick=next(l for l in old.splitlines() if "document.addEventListener('click'" in l)
newclick=next(l for l in new.splitlines() if "document.addEventListener('click'" in l)
addition="if(window.__qaIsOrderSummaryDisclosure(el)){window.__qaEvent({type:'allowed order-summary disclosure click',text:el.getAttribute('aria-label')||el.innerText,tag:el.tagName,buttonType:el.type||null,controls:el.getAttribute('aria-controls'),host:location.hostname});return;}"
checks.append(('click guard excluding authorized summary exception',newclick.replace(addition,'').replace("'button,summary,a,[os-option]","'button,a,[os-option]")==oldclick))
for label,ok in checks: print(('PASS' if ok else 'FAIL')+' byte comparison: '+label)
assert all(ok for _,ok in checks)
# Pin safety blocks, not the whole harness: flow/provenance may evolve independently.
for block in json.loads((root/'checkout-check/fixtures/review-safeguard-blocks.json').read_text()):
    start=new.index(block['start']); text=new[start:new.index(block['end'],start)]
    ok=hashlib.sha256(text.encode()).hexdigest()==block['sha256']
    print(('PASS' if ok else 'FAIL')+' byte comparison: '+block['label'])
    assert ok,block['label']
print('PASS all inherited and r2 safeguards remain byte-identical.')
