import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(r'''\bGetService\s*\(\s*["']DataStoreService["']\s*\)''')

def violations(path, source, owners):
    if path not in owners and PATTERN.search(source):
        return [f"ARCH001 {path}: use the approved persistence service instead of direct DataStoreService access."]
    return []

def main():
    config = json.loads((ROOT / 'guardrails.json').read_text())
    errors = []
    for directory in config['source_roots']:
        root = ROOT / directory
        if not root.is_dir():
            errors.append(f'CONFIG001: missing source root {directory}; configure guardrails.json')
            continue
        for path in sorted(root.rglob('*')):
            if path.is_file() and path.suffix in ('.lua', '.luau'):
                errors.extend(violations(path.relative_to(ROOT).as_posix(), path.read_text(encoding='utf-8'), config['datastore_owners']))
    print('\n'.join(errors) if errors else 'Guardrail checks passed.')
    return int(bool(errors))

if __name__ == '__main__':
    raise SystemExit(main())
