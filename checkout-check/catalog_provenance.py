"""Offline catalog provenance checks. No network and no evidence writes."""
import hashlib
import json
from pathlib import Path

def catalog_for_case(log, case_path, historical_catalog, checks):
    # Presence, rather than truthiness, keeps malformed new records from opting out.
    if 'catalogProvenance' not in log:
        return json.loads(Path(historical_catalog).read_bytes())

    def assertion(name, status, detail, issue=None):
        checks.append({'assertion': name, 'pass': status != 'FAIL', 'status': status,
                       **({'id': issue} if issue else {}), 'detail': detail})

    provenance = log['catalogProvenance']
    try:
        if not isinstance(provenance, dict):
            raise ValueError('catalogProvenance must be an object')
        recorded = provenance['catalogFile']
        if not isinstance(recorded, str) or not recorded:
            raise ValueError('catalogFile must be a nonempty case-relative path')
        relative = Path(recorded)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('catalogFile must stay within the case directory')
        catalog_path = case_path.parent / relative
        if not catalog_path.resolve().is_relative_to(case_path.parent.resolve()):
            raise ValueError('catalogFile resolves outside the case directory')
        raw = catalog_path.read_bytes()
        actual_hash = hashlib.sha256(raw).hexdigest()
        matches = actual_hash == provenance.get('sha256')
        assertion('catalog_file_sha256_matches_record', 'PASS' if matches else 'FAIL',
                  {'file': recorded, 'recorded': provenance.get('sha256'), 'actual': actual_hash},
                  None if matches else 'catalog-hash-mismatch')
        catalog = json.loads(raw)
        if not isinstance(catalog, dict):
            raise ValueError('catalog must be an object')
    except (OSError, ValueError, KeyError, TypeError) as error:
        assertion('catalog_file_readable', 'FAIL', str(error), 'catalog-unreadable')
        raise ValueError('Cannot recompute expectations from the recorded catalog') from error

    registry_version = (log.get('registry') or {}).get('version')
    if catalog.get('intentsVersion') != registry_version:
        assertion('catalog_registry_version_matches_case', 'WARN',
                  {'catalog': catalog.get('intentsVersion'), 'registry': registry_version},
                  'catalog-registry-drift')
    # No binding is published or supported yet; never accept operator-supplied
    # metadata as proof of tested-deploy parity.
    assertion('catalog_deploy_or_bundle_binding_available', 'WARN',
              'Catalog does not publish a deploy/bundle binding', 'catalog-unbound-deploy')
    return catalog
