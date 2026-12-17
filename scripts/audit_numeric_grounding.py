import json, re, sys

sys.stdout.reconfigure(encoding='utf-8')

schemes = [
    'AFW-001', 'SSP-003', 'WCD-011', 'HW-016', 'WCD-026',
    'SSP-004', 'WCD-012', 'FII-001', 'BE-001', 'HW-001',
    'WCD-027', 'ESD-008', 'HW-017', 'SSP-005'
]

WORD_TO_NUM = {
    'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
    'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
    'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14,
    'fifteen': 15, 'sixteen': 16, 'seventeen': 17, 'eighteen': 18,
    'nineteen': 19, 'twenty': 20, 'thirty': 30, 'forty': 40,
    'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80,
    'ninety': 90, 'hundred': 100,
}

def parse_all_numbers_from_text(text: str):
    found = set()
    t = text.lower()
    
    # 1. Digits with currency / unit conversions
    for m in re.finditer(r'(?:₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?)\s*(lakhs|lakh|lahks|lahk|lacs|lac|crores|crore|cr|thousand|thousands|k)?\b', t):
        num_str = m.group(1).replace(',', '')
        try:
            val = float(num_str)
        except ValueError:
            continue
        unit = (m.group(2) or '').lower()
        if 'crore' in unit or unit == 'cr':
            val *= 10000000
        elif any(u in unit for u in ['lakh', 'lahk', 'lac']):
            val *= 100000
        elif 'thousand' in unit or unit == 'k':
            val *= 1000
        ival = int(val) if val.is_integer() else val
        found.add(ival)
        raw_val = float(num_str)
        raw_ival = int(raw_val) if raw_val.is_integer() else raw_val
        found.add(raw_ival)

    # 2. Standalone digits
    for m in re.finditer(r'\b\d+\b', t):
        found.add(int(m.group(0)))

    # 3. Word numbers
    for word, num in WORD_TO_NUM.items():
        if re.search(r'\b' + re.escape(word) + r'\b', t):
            found.add(num)
            
    return found

def verify_value_grounded(val, text: str):
    all_numbers = parse_all_numbers_from_text(text)
    if isinstance(val, (int, float)):
        ival = int(val) if isinstance(val, float) and val.is_integer() else val
        if ival in all_numbers or val in all_numbers:
            return True, f'Found {val} in text'
        return False, f'Value {val} NOT in text numbers'
    elif isinstance(val, list):
        missing = []
        for x in val:
            if isinstance(x, (int, float)):
                ix = int(x) if isinstance(x, float) and x.is_integer() else x
                if ix not in all_numbers and x not in all_numbers:
                    missing.append(x)
        if not missing:
            return True, f'All elements of {val} found in text'
        return False, f'Elements {missing} NOT in text'
    return True, 'Non-numeric'

print('=' * 80)
print('AUDIT OF NUMERIC VALUES IN ELIGIBILITY RULES ACROSS 14 SCHEMES')
print('=' * 80)

ungrounded_total = 0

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

    print(f"\nScheme: {sid} ({data.get('scheme_name')}) — {len(numeric_rules)} numeric rule(s)")
    if not numeric_rules:
        print('  (no numeric rules)')
        continue

    for r in numeric_rules:
        ok, explanation = verify_value_grounded(r['value'], notes)
        tag = '[GROUNDED]  ' if ok else '[UNGROUNDED]'
        if not ok:
            ungrounded_total += 1
        print(f"  {tag} field='{r.get('field')}' op='{r.get('operator')}' val={r.get('value')}")
        print(f"               -> {explanation}")

print('\n' + '=' * 80)
print(f'AUDIT SUMMARY: {ungrounded_total} ungrounded numeric rule(s) found across 14 schemes.')
print('=' * 80)
