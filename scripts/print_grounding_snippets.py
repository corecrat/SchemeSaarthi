import json, re, sys

sys.stdout.reconfigure(encoding='utf-8')

schemes = [
    'AFW-001', 'SSP-003', 'WCD-011', 'HW-016', 'WCD-026',
    'SSP-004', 'WCD-012', 'FII-001', 'BE-001', 'HW-001',
    'WCD-027', 'ESD-008', 'HW-017', 'SSP-005'
]

def find_context_snippet(val, text):
    t = text.lower()
    snippets = []
    if isinstance(val, (int, float)):
        patterns = [str(int(val)), f'{int(val):,}']
        if val == 1000000:
            patterns.extend(['10 lakh', '10,00,000', '1000000'])
        elif val == 120000:
            patterns.extend(['1,20,000', '120000', '1.2 lakh'])
        elif val == 72000:
            patterns.extend(['72,000', '72000'])
        words = {1: 'one', 2: 'two', 10: 'ten', 18: 'eighteen', 80: 'eighty'}
        if int(val) in words:
            patterns.append(words[int(val)])
        for p in patterns:
            for m in re.finditer(re.escape(p), t):
                start = max(0, m.start() - 30)
                end = min(len(text), m.end() + 30)
                snip = text[start:end].replace('\n', ' ')
                snippets.append(snip.strip())
        return snippets
    return []

for sid in schemes:
    path = f'data/structured/{sid}.json'
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    notes = data.get('eligibility_notes', '') or ''
    rules = data.get('eligibility_rules', [])

    def extract_rules(r_list):
        flat = []
        for r in r_list:
            if 'branches' in r:
                for b_rules in r['branches'].values():
                    flat.extend(extract_rules(b_rules))
            else:
                flat.append(r)
        return flat

    flat_rules = extract_rules(rules)
    numeric_rules = [
        r for r in flat_rules
        if (isinstance(r.get('value'), (int, float)) and not isinstance(r.get('value'), bool)) or (
            isinstance(r.get('value'), list) and any(isinstance(x, (int, float)) and not isinstance(x, bool) for x in r.get('value'))
        )
    ]

    print(f"\n=== {sid} ({data.get('scheme_name')}) ===")
    if not numeric_rules:
        print("  (no numeric rules)")
    for r in numeric_rules:
        val = r.get('value')
        print(f"  RULE: field='{r.get('field')}', op='{r.get('operator')}', val={val}")
        if isinstance(val, (int, float)):
            snips = find_context_snippet(val, notes)
            print(f"    FOUND IN NOTES: {snips[:2]}")
        elif isinstance(val, list):
            for x in val:
                snips = find_context_snippet(x, notes)
                print(f"    VAL {x} IN NOTES: {snips[:1]}")
