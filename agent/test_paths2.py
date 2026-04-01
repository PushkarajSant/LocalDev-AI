import re
tests = [
    'delete AutoCAD 2013 64-BIT folder',
    'delete "F:\\all fils are in this folder\\AutoCAD 2013 64-BIT"'
]

pattern = re.compile(r'(?:delete|remove|rm(?:\s+-r)?)\s+(?:folder\s+)?(.*?)(?:\s+(?:folder|directory|dir))?$', re.IGNORECASE)

for t in tests:
    m = pattern.search(t)
    if m:
        val = m.group(1)
        # Strip quotes if present
        val = re.sub(r'''^['"](.*)['"]$''', r'\1', val)
        print(f"[{t}] -> [{val}]")
    else:
        print(f"FAIL: {t}")
