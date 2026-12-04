"""Offline catalog recorder/analyzer integration fixtures. Temporary copies only."""
import json
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / 'checkout-check'
MATRIX = ROOT / 'staging-runs/2026-09-29-matrix'
TEMPLATE = MATRIX / 'cases/M-bof-gifts-2s-r2'
RAPID = ROOT / 'staging-runs/2026-09-30-rapid-switch'
CATALOG = ROOT / 'catalog-snapshots/2026-09-29/qa-targets.json'
SCENARIOS = json.loads((Path(__file__).parent / 'catalog-provenance-cases.json').read_text())
CAPTURE = """
import {loadCatalog,captureCatalog} from './catalog-provenance.mjs';
const input=await loadCatalog(process.argv[1],{url:'https://example.invalid/qa-targets.json',fetchedAt:'2026-10-01T00:00:00Z'});
console.log(JSON.stringify(await captureCatalog(input,process.argv[2])));
"""


class CatalogProvenanceFixtures(unittest.TestCase):
    def run_fixture(self, scenario, mutation=None, rapid=False, without_hook=False):
        with tempfile.TemporaryDirectory(prefix='checkout-catalog-fixture-') as tmp:
            run = Path(tmp)
            case = run / 'cases/fixture'
            template = RAPID / 'cases/R-box1-950-r1' if rapid else TEMPLATE
            shutil.copytree(template, case)
            # Bundle and registry remain read-only original evidence. Catalog capture
            # always writes to the separate, newly created case/source directory.
            (run / 'source').symlink_to(template.parent.parent / 'source', target_is_directory=True)
            (case / 'source').mkdir(exist_ok=True)
            log = json.loads((case / 'case.json').read_text())
            log['test']['registryFile'] = str((ROOT / log['test']['registryFile']).resolve())
            log['sourceDirectory'] = 'cases/fixture/source' if rapid else 'source'
            catalog = json.loads(CATALOG.read_bytes())
            catalog.update(scenario.get('metadata', {}))
            if not scenario.get('historical'):
                input_file = run / 'input.json'
                input_file.write_text(json.dumps(catalog))
                record = subprocess.run(['node', '--input-type=module', '-e', CAPTURE,
                                         str(input_file), str(case)], cwd=TOOL,
                                        capture_output=True, text=True, check=True)
                log['catalogProvenance'] = json.loads(record.stdout)
                input_file.unlink()  # The analyzer must use the immutable case copy.
                if 'recordHash' in scenario:
                    log['catalogProvenance']['sha256'] = scenario['recordHash']
                if mutation:
                    mutation(log, case, catalog)
            (case / 'case.json').write_text(json.dumps(log))
            analyzer = TOOL / 'analyze.py'
            if without_hook:
                # Run a separate analyzer with the provenance hook removed. It
                # uses the historical catalog directly, not the function under test.
                text = analyzer.read_text()
                hook = "        catalog=catalog_for_case(log,path,HERE.parent/'catalog-snapshots/2026-09-29/qa-targets.json',checks)"
                self.assertEqual(text.count(hook), 1)
                text = text.replace('from catalog_provenance import catalog_for_case\n', '')
                text = text.replace(hook, "        catalog=json.loads((HERE.parent/'catalog-snapshots/2026-09-29/qa-targets.json').read_bytes())")
                legacy = run / 'without-hook/checkout-check'
                legacy.mkdir(parents=True)
                (legacy.parent / 'catalog-snapshots').symlink_to(ROOT / 'catalog-snapshots', target_is_directory=True)
                for name in ('expectations.mjs', 'engine-pages.mjs', 'engine-pages.json'):
                    (legacy / name).symlink_to(TOOL / name)
                analyzer = legacy / 'analyze.py'
                analyzer.write_text(text)
            result = subprocess.run(['python3', str(analyzer), str(run)],
                                    cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.stderr, '')
            analysis_path = Path(result.stdout.rsplit('Analysis: ', 1)[1].strip())
            analysis = json.loads(analysis_path.read_text())
            return result, analysis['cases'][0], log

    def test_required_scenarios(self):
        historical = self.run_fixture(next(s for s in SCENARIOS if s['name'] == 'historical'), without_hook=True)
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario['name']):
                result, row, log = self.run_fixture(scenario)
                checks = row['checks']
                issues = [c['id'] for c in checks if c.get('id', '').startswith('catalog-')]
                self.assertEqual(issues, scenario['expectedIds'])
                self.assertEqual(result.returncode, 1 if scenario['name'] == 'hash-mismatch' else 0)
                for c in checks:
                    if c.get('id') in ('catalog-registry-drift', 'catalog-unbound-deploy'):
                        self.assertEqual(c['status'], 'WARN')
                        self.assertTrue(c['pass'])
                    elif c.get('id') == 'catalog-hash-mismatch':
                        self.assertEqual(c['status'], 'FAIL')
                        self.assertFalse(c['pass'])
                if scenario.get('historical'):
                    self.assertFalse(any(c['assertion'].startswith('catalog_') for c in checks))
                    # Normalize only the final temporary analysis path, then compare
                    # full stdout, exit code and every historical assertion.
                    self.assertEqual(result.stdout.split('Analysis:')[0], historical[0].stdout.split('Analysis:')[0])
                    self.assertEqual(row, historical[1])
                    self.assertEqual(result.returncode, historical[0].returncode)
                else:
                    p = log['catalogProvenance']
                    self.assertEqual(p['sourceUrl'], 'https://example.invalid/qa-targets.json')
                    self.assertEqual(p['fetchedAt'], '2026-10-01T00:00:00Z')
                    old_checks = [c for c in checks if not c['assertion'].startswith('catalog_')]
                    self.assertEqual(old_checks, historical[1]['checks'])
                    self.assertIsNone(p['deployBinding'])
                    self.assertTrue(p['deployBindingReason'])
                    self.assertEqual(set(p), {'catalogFile', 'sha256', 'generatedAt', 'intentsVersion',
                                             'sourceUrl', 'fetchedAt', 'deployBinding', 'deployBindingReason'})

    def test_missing_and_escaping_catalog_fail_without_fallback(self):
        for action in ('missing', 'escape', 'malformed'):
            with self.subTest(action=action):
                def mutate(log, case, catalog):
                    if action == 'missing':
                        (case / log['catalogProvenance']['catalogFile']).unlink()
                    elif action == 'escape':
                        log['catalogProvenance']['catalogFile'] = '../../input.json'
                    else:
                        log['catalogProvenance'] = None
                result, row, _ = self.run_fixture(SCENARIOS[0], mutate)
                self.assertEqual(result.returncode, 1)
                self.assertIn('catalog-unreadable', [c.get('id') for c in row['checks']])

    def test_numeric_expectations_use_captured_catalog(self):
        def mutate(log, case, catalog):
            for page in catalog['pages']:
                if page['slug'] == log['test']['slug']:
                    for offer in page['offers']:
                        for package in offer['packages']:
                            if package['servings'] == 2:
                                package['firstOrderPrice'] = 1
            saved = case / log['catalogProvenance']['catalogFile']
            saved.write_text(json.dumps(catalog))
            log['catalogProvenance']['sha256'] = hashlib.sha256(saved.read_bytes()).hexdigest()
        result, row, _ = self.run_fixture(SCENARIOS[0], mutate)
        checks = {c['assertion']: c for c in row['checks']}
        self.assertEqual(result.returncode, 1)
        self.assertEqual(checks['catalog_file_sha256_matches_record']['status'], 'PASS')
        self.assertEqual(checks['saved_expectations_match_recomputed']['status'], 'FAIL')
        self.assertEqual(checks['destinationCart:cart_subtotal']['status'], 'FAIL')

    def test_rapid_wrong_pack_uses_captured_catalog(self):
        variant = '90000000000002'
        def mutate(log, case, catalog):
            page = next(p for p in catalog['pages'] if p['slug'] == log['test']['slug'])
            package = next(p for o in page['offers'] if o['offerCode'] == 'EG41QGP'
                           for p in o['packages'] if p['servings'] == 2)
            self.assertNotEqual(package['variantId'], variant)
            package['variantId'] = variant
            saved = case / log['catalogProvenance']['catalogFile']
            saved.write_text(json.dumps(catalog))
            log['catalogProvenance']['sha256'] = hashlib.sha256(saved.read_bytes()).hexdigest()
            for stage in ('destinationCart', 'destinationCartLater'):
                log[stage]['data']['cart']['lines']['nodes'][0]['merchandise']['id'] = 'gid://shopify/ProductVariant/' + variant
        result, row, _ = self.run_fixture(SCENARIOS[0], mutate, rapid=True)
        _, legacy_row, _ = self.run_fixture(SCENARIOS[0], mutate, rapid=True, without_hook=True)
        checks = {c['assertion']: c for c in row['checks']}
        legacy_checks = {c['assertion']: c for c in legacy_row['checks']}
        self.assertEqual(checks['catalog_file_sha256_matches_record']['status'], 'PASS')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(row['outcome'], 'FAIL wrong-pack')
        for stage in ('destinationCart', 'destinationCartLater'):
            name = 'rapid:' + stage + ':no_wrong_pack'
            self.assertEqual(checks[name]['status'], 'FAIL')
            self.assertEqual(checks[name]['detail']['wrongVariant'], variant)
            self.assertEqual(legacy_checks[name]['status'], 'PASS')

    def test_runner_catalog_selection_without_browser(self):
        for selection in ('default', 'top-level', 'case-override'):
            with self.subTest(selection=selection), tempfile.TemporaryDirectory(prefix='checkout-catalog-runner-') as tmp:
                root = Path(tmp)
                tool = root / 'checkout-check'
                tool.mkdir()
                for name in ('expectations.mjs', 'catalog-provenance.mjs', 'engine-pages.mjs', 'engine-pages.json'):
                    (tool / name).symlink_to(TOOL / name)
                (root / 'purchase-evidence').symlink_to(ROOT / 'purchase-evidence', target_is_directory=True)
                (tool / 'run.mjs').write_bytes((TOOL / 'run.mjs').read_bytes())
                harness = (TOOL / 'harness.mjs').read_text().splitlines(keepends=True)
                self.assertTrue(harness[0].startswith('import {chromium}'))
                harness[0] = "const chromium={launch:async()=>{throw Error('offline-stop-before-browser')}};\n"
                (tool / 'harness.mjs').write_text(''.join(harness))
                catalog = json.loads(CATALOG.read_bytes())
                top = root / 'newer.json'
                top.write_text(json.dumps(catalog))
                for page in catalog['pages']:
                    if page['slug'] == 'eg41-bof':
                        for offer in page['offers']:
                            for package in offer['packages']:
                                if package['servings'] == 1:
                                    package['oneTimePrice'] = 1
                override = root / 'override.json'
                override.write_text(json.dumps(catalog))
                spec = {'id': 'fixture', 'slug': 'eg41-bof', 'target': '1o', 'box': 1,
                        'mobile': False, 'address': False}
                config = {'registryFile': str(MATRIX / 'source/live-intents.json'), 'cases': [spec]}
                if selection != 'default':
                    config['catalogFile'] = str(top)
                if selection == 'case-override':
                    spec['catalogFile'] = str(override)
                config_file = root / 'cases.json'
                config_file.write_text(json.dumps(config))
                run = root / 'run'
                result = subprocess.run(['node', str(tool / 'run.mjs'), str(config_file), str(run)],
                                        cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(result.returncode, 1)
                self.assertIn('offline-stop-before-browser', result.stderr)
                selected = CATALOG if selection == 'default' else override if selection == 'case-override' else top
                self.assertEqual((run / 'cases/fixture/source/qa-targets.json').read_bytes(), selected.read_bytes())
                expected = json.loads((run / 'cases/fixture/expected.json').read_text())
                self.assertEqual(expected['subtotal'], 1 if selection == 'case-override' else 29.99)

    def test_recorder_refuses_overwrite_and_default_origin_is_honest(self):
        with tempfile.TemporaryDirectory(prefix='checkout-catalog-recorder-') as tmp:
            (Path(tmp) / 'source').mkdir()
            script = """
import assert from 'node:assert/strict';
import {loadCatalog,captureCatalog} from './catalog-provenance.mjs';
const input=await loadCatalog();
const p=await captureCatalog(input,process.argv[1]);
assert.equal(p.catalogFile,'source/qa-targets.json');
assert.equal(p.sourceUrl,'https://cdn-wf.beautyco.example/offers-catalog/qa-targets.json');
assert.equal(p.fetchedAt,null);assert.equal(p.deployBinding,null);assert.ok(p.deployBindingReason);
assert.equal(p.sha256,'39545b4a47493e6127d1a5384aa40b5a8efecfea6db97a8c5f283f09e7dc5c4c');
await assert.rejects(captureCatalog(input,process.argv[1]),{code:'EEXIST'});
"""
            subprocess.run(['node', '--input-type=module', '-e', script, tmp], cwd=TOOL, check=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
