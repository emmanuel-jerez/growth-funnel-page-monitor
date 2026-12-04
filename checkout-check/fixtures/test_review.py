"""Offline regression fixtures; mutate temporary copies only, never saved evidence."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / 'checkout-check'
MATRIX = ROOT / 'staging-runs/2026-09-29-matrix'


def analyze_fixture(log, return_row=False, bundle_bytes=None):
    with tempfile.TemporaryDirectory(prefix='checkout-fixture-') as tmp:
        root = Path(tmp)
        case = root / 'cases/fixture'
        case.mkdir(parents=True)
        log = copy.deepcopy(log)
        log['test']['registryFile'] = str(MATRIX / 'source/live-intents.json')
        if log['test'].get('history') == 'rapid':
            (case / 'before-checkout.png').write_bytes(b'offline screenshot placeholder')
            source = root / 'source'
            source.mkdir()
            if bundle_bytes is None:
                bundle_bytes = [(ROOT / 'staging-runs/2026-09-30-rapid-switch/source/trigger-bundle.js').read_bytes()]
            log['sourceDirectory'] = 'source'
            log['offerBundles'] = []
            for bundle in bundle_bytes:
                sha = hashlib.sha256(bundle).hexdigest()
                (source / ('offer-' + sha + '.js')).write_bytes(bundle)
                log['offerBundles'].append({'sha256': sha})
        (case / 'case.json').write_text(json.dumps(log))
        result = subprocess.run(['python3', str(TOOL / 'analyze.py'), str(root)], capture_output=True, text=True)
        if not (root / 'analysis.json').exists():
            raise AssertionError(result.stdout + result.stderr)
        row = json.loads((root / 'analysis.json').read_text())['cases'][0]
        return row if return_row else {c['assertion']: c for c in row['checks']}


class ReviewFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.log = json.loads((MATRIX / 'cases/M-bof-gifts-2s-r2/case.json').read_text())

    def test_moved_absolute_registry_uses_only_current_case_copy(self):
        with tempfile.TemporaryDirectory(prefix='checkout-moved-registry-fixture-') as tmp:
            root = Path(tmp)
            case = root / 'run/cases/moved-proof'
            source = case / 'source'
            source.mkdir(parents=True)
            registry = (MATRIX / 'source/live-intents.json').read_bytes()
            local_registry = source / 'live-intents.json'
            local_registry.write_bytes(registry)
            old_registry = root / 'old-checkout/run/cases/moved-proof/source/live-intents.json'
            old_registry.parent.mkdir(parents=True)
            # A stale path that still exists must never override the current case copy.
            old_registry.write_text('{"version":"wrong-old-copy","updatedAt":"wrong"}')
            log = copy.deepcopy(self.log)
            log['test']['registryFile'] = str(old_registry)
            (case / 'case.json').write_text(json.dumps(log))

            def review():
                return subprocess.run(['python3', str(TOOL / 'analyze.py'), str(root / 'run'), '--stdout-only', '--trace-registry'], capture_output=True, text=True)

            result = review()
            self.assertIn('PASS registry_matches_run_source', result.stdout)
            self.assertNotIn('FAIL evidence_complete_and_readable', result.stdout)
            self.assertIn('moved-proof: ' + str(local_registry), result.stderr)
            old_registry.unlink()
            self.assertIn('PASS registry_matches_run_source', review().stdout)
            # Missing local evidence is an error, even when a readable old copy exists.
            old_registry.write_bytes(registry)
            local_registry.unlink()
            result = review()
            self.assertIn('FAIL evidence_complete_and_readable', result.stdout)
            self.assertIn(str(local_registry), result.stdout)
            # Another case's absolute path is not redirected to this case.
            local_registry.write_bytes(registry)
            log['test']['registryFile'] = str(root / 'old-checkout/run/cases/other-case/source/live-intents.json')
            (case / 'case.json').write_text(json.dumps(log))
            result = review()
            self.assertIn('FAIL evidence_complete_and_readable', result.stdout)
            self.assertIn('/other-case/source/live-intents.json', result.stdout)
            # Relative entries retain cwd resolution, even with the same suffix shape.
            log['test']['registryFile'] = str(local_registry.relative_to(root))
            (case / 'case.json').write_text(json.dumps(log))
            result = subprocess.run(['python3', str(TOOL / 'analyze.py'), str(root / 'run'), '--stdout-only', '--trace-registry'], cwd=root, capture_output=True, text=True)
            self.assertIn('PASS registry_matches_run_source', result.stdout)
            self.assertIn('moved-proof: run/cases/moved-proof/source/live-intents.json', result.stderr)

    def test_historical_missing_readback_warns(self):
        log = copy.deepcopy(self.log)
        log.pop('addressVerified', None)
        log.pop('harnessFeatures', None)
        c = analyze_fixture(log)['addressVerified.ok']
        self.assertEqual((c['status'], c['id']), ('WARN', 'historical-no-readback'))

    def test_declared_readback_missing_fails(self):
        log = copy.deepcopy(self.log)
        log.pop('addressVerified', None)
        log['harnessFeatures'] = {'addressReadback': True, 'orderSummaryDisclosure': True}
        c = analyze_fixture(log)['addressVerified.ok']
        self.assertEqual(c['status'], 'FAIL')
        self.assertNotIn('id', c)

    def test_declared_readback_verified_passes(self):
        log = copy.deepcopy(self.log)
        log['harnessFeatures'] = {'addressReadback': True, 'orderSummaryDisclosure': True}
        self.assertEqual(analyze_fixture(log)['addressVerified.ok']['status'], 'PASS')
        log['addressVerified']['ok'] = False
        self.assertEqual(analyze_fixture(log)['addressVerified.ok']['status'], 'FAIL')

    def test_ko1_scope(self):
        for name in ('corroborated', 'charged_lip', 'other_missing', 'summary_absent'):
            with self.subTest(name=name):
                log = json.loads((TOOL / f'fixtures/ko-1-r2/cases/{name}/case.json').read_text())
                checks = analyze_fixture(log)
                lip = checks['destinationCartAfterAddress:50569884565556:quantity_plan_price']
                self.assertEqual(lip['status'], 'WARN' if name in ('corroborated', 'other_missing') else 'FAIL')
                if name == 'other_missing':
                    self.assertEqual(checks['destinationCartAfterAddress:required_line_set_and_count']['status'], 'FAIL')

    def test_history_expectations(self):
        script = """
import fs from 'node:fs'; import assert from 'node:assert/strict';
import {expectedFor} from './expectations.mjs';
const catalog=JSON.parse(fs.readFileSync('../catalog-snapshots/2026-09-29/qa-targets.json'));
for(const target of ['1s','2s','3s','1o','2o','3o']){
 const t={slug:'eg41-bof',target}; const fresh=expectedFor(t,catalog,{version:'fixture'});
 const reused=expectedFor({...t,history:'reused'},catalog,{version:'fixture'});
 const {history,...final}=reused;
 assert.deepEqual(final,fresh);
 assert.equal(history.decoyTarget,(target[0]==='2'?'3':'2')+target[1]);
}
assert.throws(()=>expectedFor({slug:'eg41-bof',target:'2s',history:'rapid'},catalog,{}));
assert.equal(expectedFor({slug:'eg41-bof',target:'1o',address:false,history:'rapid'},catalog,{}).subtotal,29.99);
"""
        subprocess.run(['node', '--input-type=module', '-e', script], cwd=TOOL, check=True)

    def test_reuse_and_replacement_are_both_accepted(self):
        log = json.loads((MATRIX / 'cases/M-bof-2s-reused/case.json').read_text())
        for same in (True, False):
            with self.subTest(sameCart=same):
                if not same:
                    decoy_id = 'gid://shopify/Cart/fixture-decoy'
                    log['historyDecoy']['state']['cartId'] = decoy_id
                    log['historyDecoy']['cart']['data']['cart']['id'] = decoy_id
                    log['historyCartReuse']['decoyCartId'] = decoy_id
                    log['historyCartReuse']['sameCart'] = False
                checks = analyze_fixture(log)
                for name in ('history_decoy_verified_by_state_and_cart', 'history_cart_reuse_or_replacement_recorded', 'history_update_operations_recorded'):
                    self.assertEqual(checks[name]['status'], 'PASS', checks[name])
        log['historyDecoy']['cart']['data']['cart']['lines']['nodes'] = []
        self.assertEqual(analyze_fixture(log)['history_decoy_verified_by_state_and_cart']['status'], 'FAIL')

    def test_rapid_pass_wrong_pack_and_invalid_timing(self):
        historical = json.loads((ROOT / 'staging-runs/2026-09-29/cases/A-box1-900-r1/case.json').read_text())
        initial = next(s for s in historical['steps'] if s.get('type') == 'settled' and s.get('code') == '1o')
        catalog = json.loads((ROOT / 'catalog-snapshots/2026-09-29/qa-targets.json').read_text())
        packages = next(p for p in catalog['pages'] if p['slug'] == 'eg41-bof')['offers'][0]['packages']
        for scenario, outcome in [('correct', 'PASS'), ('wrong', 'FAIL wrong-pack'), ('late', 'INVALID-TIMING'), ('wrong-late', 'FAIL wrong-pack')]:
            with self.subTest(scenario=scenario):
                log = copy.deepcopy(historical)
                log.pop('fatal', None)
                log['checkoutOperations'] = []
                log['test'] = {'slug':'eg41-bof', 'box':1, 'mobile':False, 'target':'1o', 'history':'rapid', 'delay':900, 'address':False}
                log['beforeCheckout']['ui']['displayedMode'] = 'buy-once'
                two = {'type':'dom-click', 'box':'main-offer', 'option':'2', 'action':None, 'epochMs':10000}
                ret = {'type':'dom-click', 'box':'main-offer', 'option':'1', 'action':None, 'epochMs':10950}
                cta = {'type':'dom-click', 'box':'main-offer', 'option':None, 'action':'submit', 'epochMs':11400 if scenario in ('late', 'wrong-late') else 11100}
                log['steps'] = [initial, {'type':'settledAny', 'activeStorefront':0}, two, ret, cta,
                                {'type':'read-only destination/cart query', 'ms':20000}, {'type':'read-only destination/cart query', 'ms':23000}]
                log['navigationAt'] = {'ms':15000}
                log['destinationCart'] = copy.deepcopy(historical['destinationCart'] if scenario in ('wrong', 'wrong-late') else initial['cart'])
                log['destinationCartLater'] = copy.deepcopy(log['destinationCart'])
                cart = log['destinationCart']['data']['cart']
                token = cart['id'].split('/Cart/')[1].split('?')[0]
                log['destinationUrl'] = 'https://shop.beautyco.example/cart/c/' + token
                create = {'query':'mutation createCart($input: CartInput!) { cartCreate(input:$input) { cart { id } } }', 'variables':{}}
                update = {'query':'mutation update($cartId: ID!) { cartLinesAdd(cartId:$cartId, lines:[]) { cart { id } } }', 'variables':{'cartId':initial['state']['cartId']}}
                response = {'data':{'cartCreate':{'cart':initial['cart']['data']['cart']}}}
                log['graphql'] = [{'direction':'request', 'body':create}, {'direction':'response', 'body':response}, {'direction':'request', 'body':update}, {'direction':'response', 'body':{'data':{}}}]
                requests = [{'id':'sf-1', 'sentEpochMs':1000, 'arrivedEpochMs':2000, 'finishedEpochMs':2001, 'body':create, 'operations':['cartCreate'], 'response':response},
                            {'id':'sf-2', 'sentEpochMs':10900, 'arrivedEpochMs':12000, 'finishedEpochMs':12001, 'body':update, 'operations':['cartLinesAdd'], 'response':{'data':{}}}]
                log['rapid'] = {'clicks':[two,ret,cta], 'initial':{'state':initial['state'], 'cart':initial['cart'], 'verified':True}, 'requests':requests,
                                'screenshot':{'requestedEpochMs':10960}, 'timing':{'two':two, 'return':ret, 'checkout':cta, 'gapMs':950, 'returnToCheckoutMs':cta['epochMs']-ret['epochMs'], 'inFlightAtReturn':['sf-2'], 'inFlightAtCheckout':['sf-2']},
                                'cartReuse':{'preSwitchCartId':initial['state']['cartId'], 'destinationCartId':cart['id'], 'sameCart':cart['id']==initial['state']['cartId']}, 'cartCreateCount':1}
                row = analyze_fixture(log, return_row=True)
                self.assertEqual(row['outcome'], outcome, row['reasons'])
                self.assertEqual(row['pass'], scenario == 'correct')
                checks = {c['assertion']:c for c in row['checks']}
                if scenario in ('wrong', 'wrong-late'):
                    self.assertEqual(checks['rapid:destinationCart:no_wrong_pack']['id'], 'wrong-pack')
                    self.assertEqual(checks['rapid:destinationCartLater:no_wrong_pack']['status'], 'FAIL')
                if scenario in ('late', 'wrong-late'):
                    self.assertEqual(checks['rapid:timing_valid']['status'], 'INVALID-TIMING')
                    self.assertEqual(checks['rapid:timing_valid']['id'], 'missed-window')
                    self.assertEqual(checks['rapid:timing_valid']['detail']['returnToCheckoutMs'], 450)
                if scenario == 'correct':
                    # Missing overlap and out-of-range pack gap also invalidate a correct cart.
                    for kind in ('no-overlap', 'gap'):
                        invalid = copy.deepcopy(log)
                        if kind == 'no-overlap':
                            invalid['rapid']['requests'][1]['sentEpochMs'] = 10975
                            invalid['rapid']['timing']['inFlightAtReturn'] = []
                        else:
                            invalid['steps'][2]['epochMs'] = 9000
                            invalid['rapid']['clicks'][0]['epochMs'] = 9000
                            invalid['rapid']['timing']['two']['epochMs'] = 9000
                            invalid['rapid']['timing']['gapMs'] = 1950
                        self.assertEqual(analyze_fixture(invalid, return_row=True)['outcome'], 'INVALID-TIMING')

    def test_rapid_overlap_requires_update_to_pre_switch_cart(self):
        saved = json.loads((ROOT / 'staging-runs/2026-09-30-rapid-switch/cases/R-box1-950-r1/case.json').read_text())
        registry = json.loads((MATRIX / 'source/live-intents.json').read_text())
        saved['registry'] = {key:registry[key] for key in ('version', 'updatedAt')}
        self.assertEqual(analyze_fixture(saved, return_row=True)['outcome'], 'PASS')
        for scenario in ('unrelated-read', 'other-cart-update'):
            with self.subTest(scenario=scenario):
                log = copy.deepcopy(saved)
                requests = log['rapid']['requests']
                inflight = log['rapid']['timing']['inFlightAtReturn']
                self.assertEqual(len(inflight), 1)
                index = next(i for i,r in enumerate(requests) if r['id'] == inflight[0])
                request = requests[index]
                if scenario == 'unrelated-read':
                    request['body'] = {'query':'query readCart($id: ID!) { cart(id:$id) { id } }', 'variables':{'id':log['rapid']['cartReuse']['preSwitchCartId']}}
                    request['operations'] = []
                else:
                    request['body']['variables']['cartId'] = 'gid://shopify/Cart/unrelated-cart'
                # Keep the independent route log consistent with the changed request.
                page_requests = [g for g in log['graphql'] if g['direction'] == 'request' and g.get('source') != 'harness-read']
                page_requests[index]['body'] = copy.deepcopy(request['body'])
                row = analyze_fixture(log, return_row=True)
                self.assertEqual(row['outcome'], 'INVALID-TIMING')
                checks = {c['assertion']:c for c in row['checks']}
                self.assertEqual(checks['rapid:timing_valid']['status'], 'INVALID-TIMING')
                self.assertEqual(row['reasons'], [])

    def test_rapid_requires_baseline_or_operator_attested_bundles(self):
        saved = json.loads((ROOT / 'staging-runs/2026-09-30-rapid-switch/cases/R-box1-950-r1/case.json').read_text())
        registry = json.loads((MATRIX / 'source/live-intents.json').read_text())
        saved['registry'] = {key:registry[key] for key in ('version', 'updatedAt')}
        baseline = (ROOT / 'staging-runs/2026-09-30-rapid-switch/source/trigger-bundle.js').read_bytes()
        unknown = b'offline unaccepted bundle'
        attested = hashlib.sha256(unknown).hexdigest()
        for scenario, bundles, accepted, outcome in [
            ('baseline', [baseline], [], 'PASS'),
            ('unknown', [unknown], [], 'FAIL'),
            ('attested', [unknown], [attested], 'PASS'),
            ('mixed-unaccepted', [baseline, unknown], [], 'FAIL'),
            ('mixed-attested', [baseline, unknown], [attested], 'PASS'),
            ('missing', [], [attested], 'FAIL'),
        ]:
            with self.subTest(scenario=scenario):
                log = copy.deepcopy(saved)
                if accepted:
                    log['test']['acceptedBundleSha256'] = accepted
                row = analyze_fixture(log, return_row=True, bundle_bytes=bundles)
                check = next(c for c in row['checks'] if c['assertion'] == 'rapid:bundle_matches_confirmation_target')
                self.assertEqual(row['outcome'], outcome)
                self.assertEqual(check['status'], outcome)
                if outcome == 'FAIL':
                    self.assertEqual(check['id'], 'unaccepted-bundle')

    def test_runner_counts_case_without_legacy_reservation(self):
        with tempfile.TemporaryDirectory(prefix='checkout-budget-fixture-') as tmp:
            root = Path(tmp)
            (root / 'cases/manual-case').mkdir(parents=True)
            session = root / 'sessions/session-1'
            session.mkdir(parents=True)
            (session / 'case-id.txt').write_text('legacy-case\n')
            config = root / 'cases.json'
            config.write_text(json.dumps([{'id': 'must-not-run'}]))
            result = subprocess.run(['node', str(TOOL / 'run.mjs'), str(config), str(root), '--max-sessions', '2'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Run would exceed session cap', result.stderr)
            self.assertFalse((root / 'cases/must-not-run').exists())
            self.assertEqual(len(list((root / 'sessions').iterdir())), 1)

    def assert_state_update_refused(self, root, target, expected_message):
        fake = root / 'curl'
        fake.write_text('#!/bin/sh\nexit 99\n')
        fake.chmod(0o755)
        before = target.read_bytes() if target.is_file() else None
        output = root / 'must-not-create-captures'
        env = {**os.environ, 'PATH': str(root) + os.pathsep + os.environ['PATH']}
        result = subprocess.run(['bash', str(TOOL / 'trigger-check.sh'), str(root / 'comparison.json'), str(output), '--update-state', str(target)], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(expected_message, result.stderr)
        self.assertFalse(output.exists())
        self.assertEqual(target.read_bytes() if target.is_file() else None, before)

    def test_update_state_refuses_evidence_directories(self):
        with tempfile.TemporaryDirectory(prefix='checkout-protection-fixture-') as tmp:
            root = Path(tmp)
            valid = json.dumps({'bundleSha256': 'a' * 64, 'version': 'fixture-v1'})
            for name in ('staging-runs/run/source', 'archive/run/source'):
                with self.subTest(path=name):
                    directory = root / name
                    directory.mkdir(parents=True)
                    if name.startswith('archive'):
                        case = root / 'archive/run/cases/proof'
                        case.mkdir(parents=True)
                        (case / 'case.json').write_text('{}')
                    target = directory / 'state.json'
                    target.write_text(valid)
                    self.assert_state_update_refused(root, target, 'evidence')
            alias = root / 'aliased-source'
            alias.symlink_to(root / 'staging-runs/run/source', target_is_directory=True)
            self.assert_state_update_refused(root, alias / 'state.json', 'evidence')

    def test_update_state_refuses_existing_non_state_files(self):
        with tempfile.TemporaryDirectory(prefix='checkout-protection-fixture-') as tmp:
            root = Path(tmp)
            for index, content in enumerate(('preserved script', '{}', '[]', '{"bundleSha256":"bad","version":"v1"}')):
                with self.subTest(content=content):
                    target = root / ('evidence-' + str(index) + '.json')
                    target.write_text(content)
                    self.assert_state_update_refused(root, target, 'not trigger-state JSON')

    def test_probe_exit_codes_and_explicit_state_update(self):
        with tempfile.TemporaryDirectory(prefix='checkout-probe-fixture-') as tmp:
            root = Path(tmp)
            fake = root / 'curl'
            fake.write_text("#!/usr/bin/env python3\nimport os,sys\nif os.environ.get('FIXTURE_CURL_FAIL'):sys.exit(22)\nsys.stdout.buffer.write((b'{\"version\":\"fixture-v1\",\"updatedAt\":\"fixture-date\"}' if 'funnel-intents.json' in sys.argv[-1] else b'fixture bundle')+b'\\n200')\n")
            fake.chmod(0o755)
            env = {**os.environ, 'PATH': str(root) + os.pathsep + os.environ['PATH']}
            state = root / 'state.json'
            def probe(name, *args, fail=False):
                return subprocess.run(['bash', str(TOOL / 'trigger-check.sh'), str(state), str(root / name), *args], env={**env, **({'FIXTURE_CURL_FAIL': '1'} if fail else {})}, capture_output=True, text=True)
            first = probe('first')
            self.assertEqual(first.returncode, 3, first.stderr)
            self.assertIn('\nCHANGED\n', first.stdout)
            self.assertFalse(state.exists())
            update = probe('update', '--update-state', str(state))
            self.assertEqual(update.returncode, 3, update.stderr)
            self.assertEqual(json.loads(state.read_text())['version'], 'fixture-v1')
            before = state.read_bytes()
            replace = probe('replace-valid', '--update-state', str(state))
            self.assertEqual(replace.returncode, 0, replace.stderr)
            self.assertEqual(state.read_bytes(), before)
            same = probe('same')
            self.assertEqual(same.returncode, 0, same.stderr)
            self.assertIn('\nUNCHANGED\n', same.stdout)
            error = probe('error', '--update-state', str(state), fail=True)
            self.assertNotIn(error.returncode, (0, 3))
            self.assertEqual(state.read_bytes(), before)


if __name__ == '__main__':
    unittest.main(verbosity=2)
