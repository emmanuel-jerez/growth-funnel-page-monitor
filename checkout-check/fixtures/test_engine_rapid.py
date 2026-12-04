"""Offline engine-page rapid fixtures; mutate temporary copies only, never saved evidence."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / 'checkout-check'
GATE = ROOT / 'staging-runs/2026-10-01-engine-rapid-switch/source/gate'
FIXED = ROOT / 'staging-runs/2026-09-30-rapid-switch/source/trigger-bundle.js'
UNFIXED_BOF = ROOT / 'staging-runs/2026-09-29/source/offer-02b0f41e48f19401258783eda3c43078fe13305ba3227b71d9bcaaf97c614cb1.js'
ENGINE_BUNDLE = (GATE / 'eg41-3pack-v1.js').read_bytes()
ENGINE_SHA = hashlib.sha256(ENGINE_BUNDLE).hexdigest()
ENGINE_UI = {
    'text': 'TARGETED FIX\n1 Pack\n$29.99\n/each\nOne-Time Purchase - $29.99/each\nShips once for $29.99 — nothing to cancel\nSubscribe & save - $23.99',
    'cards': [
        {'option': '3', 'class': 'pb-quantity__card qz-pack-card u-overflow-hidden', 'aria': None, 'text': 'BEST DEAL\n3 Pack\n$25.99\n/each'},
        {'option': '2', 'class': 'pb-quantity__card qz-pack-card u-overflow-hidden', 'aria': None, 'text': 'MOST POPULAR\n2 Pack\n$27.99\n/each'},
        {'option': '1', 'class': 'pb-quantity__card qz-pack-card os--selected u-overflow-hidden', 'aria': None, 'text': 'TARGETED FIX\n1 Pack\n$29.99\n/each'},
    ],
    'displayedMode': 'buy-once',
}


def node(script):
    return subprocess.run(['node', '--input-type=module', '-e', script], cwd=TOOL, check=True, capture_output=True, text=True).stdout


def engine_log():
    """A real September 30 rapid log, re-targeted to the engine page offline."""
    log = json.loads((ROOT / 'staging-runs/2026-09-30-rapid-switch/cases/R-box1-950-r1/case.json').read_text())
    registry = json.loads((GATE / 'live-intents.json').read_text())
    log['test'].update({'id': 'engine-fixture', 'slug': 'eg41-3pack', 'registryFile': str(GATE / 'live-intents.json'), 'acceptedBundleSha256': [ENGINE_SHA]})
    log['registry'] = {key: registry[key] for key in ('version', 'updatedAt')}
    log['pageUrl'] = 'https://beauty-co-funnels.webflow.io/offers/eg41-3pack?nc=1790900000000'
    log['beforeCheckout']['ui'] = copy.deepcopy(ENGINE_UI)
    return log


def flight(requests, epoch):
    return [r['id'] for r in requests if r['sentEpochMs'] <= epoch and (r.get('finishedEpochMs') is None or r['finishedEpochMs'] > epoch)]


def analyze(log, bundle=ENGINE_BUNDLE, pinned=None, declared_sha=None):
    with tempfile.TemporaryDirectory(prefix='engine-fixture-') as tmp:
        root = Path(tmp)
        case = root / 'cases/engine-fixture'
        case.mkdir(parents=True)
        (case / 'before-checkout.png').write_bytes(b'offline screenshot placeholder')
        source = root / 'source'
        source.mkdir()
        sha = hashlib.sha256(bundle).hexdigest()
        (source / ('offer-' + sha + '.js')).write_bytes(bundle)
        log = copy.deepcopy(log)
        log['sourceDirectory'] = 'source'
        log['offerBundles'] = [{'url': 'https://cdn-wf.beautyco.example/js/offers/eg41-3pack-v1.js', 'sha256': sha}]
        if pinned is not None:
            (case / 'source').mkdir()
            (case / 'source/engine-pages.json').write_bytes(pinned)
            log['enginePages'] = {'file': 'cases/engine-fixture/source/engine-pages.json', 'sha256': declared_sha or hashlib.sha256(pinned).hexdigest()}
        (case / 'case.json').write_text(json.dumps(log))
        result = subprocess.run(['python3', str(TOOL / 'analyze.py'), str(root)], capture_output=True, text=True)
        if not (root / 'analysis.json').exists():
            raise AssertionError(result.stdout + result.stderr)
        return json.loads((root / 'analysis.json').read_text())['cases'][0]


class EngineRapidFixtures(unittest.TestCase):
    def test_engine_pages_match_catalog_variants_and_loaded_bundle(self):
        pages = json.loads((TOOL / 'engine-pages.json').read_text())
        page = pages['eg41-3pack']
        catalog = json.loads((ROOT / 'catalog-snapshots/2026-09-29/qa-targets.json').read_text())
        entry = next(p for p in catalog['pages'] if p['slug'] == 'eg41-3pack')
        self.assertEqual(entry['offers'], [])  # why the numbers come from source, not the snapshot
        bof = next(o for o in next(p for p in catalog['pages'] if p['slug'] == 'eg41-bof')['offers'] if o['offerCode'] == 'EG41QGP')['packages']
        for servings in (1, 2, 3):
            own, shared = page['packages'][str(servings)], next(p for p in bof if p['servings'] == servings)
            self.assertEqual((own['variantId'], own['comparePrice']), (shared['variantId'], shared['comparePrice']))
        self.assertEqual(page['packages']['1']['oneTimePrice'], next(p for p in bof if p['servings'] == 1)['oneTimePrice'])
        text = ENGINE_BUNDLE.decode()
        config = text[text.index('EG41V1:{offerCode:"EG41V1"'):text.index('upgradePaths', text.index('EG41V1:{offerCode:"EG41V1"'))]
        for servings, own in page['packages'].items():
            self.assertIn('oneTimePrice:%s' % format(own['oneTimePrice'], 'g'), config)
            self.assertIn('id:"%s"' % own['variantId'], config)
        self.assertIn('otpCodes:{"2-jars":"OTPDISCOUNT-2PACK","3-jars":"OTPDISCOUNT-3PACK"}', text)

    def test_expectations_scope_and_delegation(self):
        out = node("""
import fs from 'node:fs'; import assert from 'node:assert/strict';
import {expectedFor} from './expectations.mjs'; import {engineExpectedFor,expectedForCase} from './engine-pages.mjs';
const catalog=JSON.parse(fs.readFileSync('../catalog-snapshots/2026-09-29/qa-targets.json'));
const ok={slug:'eg41-3pack',box:1,target:'1o',history:'rapid',delay:900,address:false};
const e=expectedForCase(ok,catalog,{version:'fixture'});
assert.equal(e.subtotal,29.99); assert.deepEqual(e.codes,[]); assert.equal(e.lines.length,1); assert.equal(e.lines[0].variantId,'47890348998708'); assert.equal(e.wrongPackVariantId,'47890355650612');
for(const bad of [{target:'2o'},{box:2},{address:true},{delay:1200},{history:'settled'}])assert.throws(()=>engineExpectedFor({...ok,...bad},{}));
for(const target of ['1s','2s','3s','1o','2o','3o'])assert.deepEqual(expectedForCase({slug:'eg41-bof',target},catalog,{version:'v'}),expectedFor({slug:'eg41-bof',target},catalog,{version:'v'}));
assert.deepEqual(expectedForCase({slug:'eg41-bof',target:'1o',address:false,history:'rapid'},catalog,{}),expectedFor({slug:'eg41-bof',target:'1o',address:false,history:'rapid'},catalog,{}));
console.log('ok');
""")
        self.assertEqual(out.strip(), 'ok')

    def test_isSynced_classification(self):
        out = json.loads(node("""
import fs from 'node:fs'; import {classifyIsSynced} from './engine-pages.mjs';
console.log(JSON.stringify(process.argv.slice(1).map(f=>classifyIsSynced(fs.readFileSync(f,'utf8')))));
""".replace("process.argv.slice(1)", json.dumps([str(GATE / 'eg41-3pack-v1.js'), str(FIXED), str(UNFIXED_BOF)]))))
        self.assertEqual([x['checksIsUpdating'] for x in out], [False, True, False])
        self.assertEqual([x['definitions'] for x in out], [1, 1, 1])

    def test_engine_rapid_pass_wrong_pack_and_invalid_timing(self):
        base = engine_log()
        wrong_cart = json.loads((ROOT / 'staging-runs/2026-09-29/cases/A-box1-900-r1/case.json').read_text())['destinationCart']
        pre = base['rapid']['cartReuse']['preSwitchCartId']
        for scenario, outcome in [('correct', 'PASS'), ('wrong', 'FAIL wrong-pack'), ('late', 'INVALID-TIMING'), ('wrong-late', 'FAIL wrong-pack')]:
            with self.subTest(scenario=scenario):
                log = copy.deepcopy(base)
                if scenario.startswith('wrong'):
                    cart = copy.deepcopy(wrong_cart)
                    cart['data']['cart']['id'] = pre  # the pre-switch cart received the 2-pack
                    log['destinationCart'] = cart
                    log['destinationCartLater'] = copy.deepcopy(cart)
                    log['destinationUrl'] = 'https://shop.beautyco.example/cart/c/' + pre.split('/Cart/')[1].split('?')[0] + '?key=fixture'
                    log['rapid']['cartReuse'].update(destinationCartId=pre, sameCart=True)
                if scenario.endswith('late'):
                    rapid = log['rapid']
                    cta = rapid['timing']['checkout']
                    cta['epochMs'] = rapid['timing']['return']['epochMs'] + 450
                    for click in rapid['clicks']:
                        if click.get('action') == 'submit':
                            click['epochMs'] = cta['epochMs']
                    rapid['timing']['returnToCheckoutMs'] = 450
                    rapid['timing']['inFlightAtCheckout'] = flight(rapid['requests'], cta['epochMs'])
                row = analyze(log)
                self.assertEqual(row['outcome'], outcome, row['reasons'])
                checks = {c['assertion']: c for c in row['checks']}
                self.assertEqual(checks['rapid:bundle_matches_confirmation_target']['status'], 'PASS')
                self.assertEqual(checks['rapid:displayed_1pack_OTP_catalog_price']['status'], 'PASS')
                if scenario == 'correct':
                    self.assertEqual(row['reasons'], [])
                if scenario.startswith('wrong'):
                    self.assertEqual(checks['rapid:destinationCart:no_wrong_pack']['id'], 'wrong-pack')
                    self.assertEqual(checks['rapid:destinationCart:no_wrong_pack']['detail'], {'wrongVariant': '47890355650612'})
                    self.assertEqual(checks['rapid:destinationCartLater:no_wrong_pack']['status'], 'FAIL')
                if scenario.endswith('late'):
                    self.assertEqual(checks['rapid:timing_valid']['status'], 'INVALID-TIMING')
                    self.assertEqual(checks['rapid:timing_valid']['id'], 'missed-window')
                    self.assertEqual(checks['rapid:timing_valid']['detail']['returnToCheckoutMs'], 450)
                if scenario == 'late':
                    self.assertEqual(row['reasons'], [])
                if scenario == 'correct':
                    # An out-of-range pack gap or no qualifying overlap also invalidates a correct cart.
                    for kind in ('gap', 'no-overlap'):
                        invalid = copy.deepcopy(log)
                        rapid = invalid['rapid']
                        if kind == 'gap':
                            two = rapid['timing']['two']
                            two['epochMs'] = rapid['timing']['return']['epochMs'] - 1500
                            for click in rapid['clicks']:
                                if click.get('option') == '2':
                                    click['epochMs'] = two['epochMs']
                            rapid['timing']['gapMs'] = 1500
                        else:
                            ret = rapid['timing']['return']['epochMs']
                            for request in rapid['requests']:
                                if request['id'] in rapid['timing']['inFlightAtReturn']:
                                    request['finishedEpochMs'] = ret - 1
                                    request['arrivedEpochMs'] = min(request['arrivedEpochMs'], ret - 1)
                                    request['sentEpochMs'] = min(request['sentEpochMs'], ret - 2)
                            rapid['timing']['inFlightAtReturn'] = flight(rapid['requests'], ret)
                            rapid['timing']['inFlightAtCheckout'] = flight(rapid['requests'], rapid['timing']['checkout']['epochMs'])
                        bad = analyze(invalid)
                        self.assertEqual(bad['outcome'], 'INVALID-TIMING', kind)
                        self.assertEqual(next(c for c in bad['checks'] if c['assertion'] == 'rapid:timing_valid')['status'], 'INVALID-TIMING')

    def test_pinned_engine_pages_copy_is_used_and_hash_checked(self):
        committed = (TOOL / 'engine-pages.json').read_bytes()
        self.assertEqual(analyze(engine_log(), pinned=committed)['outcome'], 'PASS')
        # A pinned copy with a different 1-pack price is what the analyzer evaluates, not the working tree.
        changed = json.loads(committed)
        changed['eg41-3pack']['packages']['1']['oneTimePrice'] = 31.99
        changed_bytes = json.dumps(changed).encode()
        row = analyze(engine_log(), pinned=changed_bytes)
        self.assertEqual(row['outcome'], 'FAIL')
        self.assertIn('rapid:destinationCart:exact_1pack_OTP', row['reasons'])
        # A pinned copy whose bytes do not match the recorded SHA-256 fails the case.
        row = analyze(engine_log(), pinned=changed_bytes, declared_sha=hashlib.sha256(committed).hexdigest())
        check = next(c for c in row['checks'] if c['assertion'] == 'evidence_complete_and_readable')
        self.assertEqual(check['status'], 'FAIL')
        self.assertIn('SHA-256 mismatch', check['detail'])

    def test_harness_pins_engine_pages_bytes(self):
        with tempfile.TemporaryDirectory(prefix='engine-pin-fixture-') as tmp:
            out = json.loads(node("""
import {pinEnginePages} from './engine-pages.mjs';
const log={}; await pinEnginePages(%s,log,'cases/x/source'); console.log(JSON.stringify(log));
""" % json.dumps(tmp)))
            saved = (Path(tmp) / 'engine-pages.json').read_bytes()
            self.assertEqual(saved, (TOOL / 'engine-pages.json').read_bytes())
            self.assertEqual(out['enginePages'], {'file': 'cases/x/source/engine-pages.json', 'sha256': hashlib.sha256(saved).hexdigest()})

    def test_engine_bundle_requires_attestation(self):
        log = engine_log()
        log['test']['acceptedBundleSha256'] = []
        row = analyze(log)
        check = next(c for c in row['checks'] if c['assertion'] == 'rapid:bundle_matches_confirmation_target')
        self.assertEqual((row['outcome'], check['id']), ('FAIL', 'unaccepted-bundle'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
