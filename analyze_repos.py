import json
from collections import defaultdict

raw = open(r'I:\技能赛\gh_repos_all.json', encoding='utf-8-sig').read()
if 'DONE' in raw:
    raw = raw.split('DONE')[0]
data = json.loads(raw)

rows = []
for r in data:
    rows.append({
        'name': r['name'],
        'private': r.get('private'),
        'size_kb': r.get('size', 0),
        'lang': r.get('language') or '-',
        'stars': r.get('stargazers_count', 0),
        'pushed': (r.get('pushed_at') or '')[:10],
        'created': (r.get('created_at') or '')[:10],
    })

# group by created day to spot bulk batches
by_day = defaultdict(list)
for r in rows:
    by_day[r['created']].append(r['name'])

print(f"总仓库数: {len(rows)}  (私: {sum(1 for r in rows if r['private'])}  公: {sum(1 for r in rows if not r['private'])})")
print("=" * 72)

# 1) suspicious: name is just punctuation / very odd
print("### A. 命名异常 / 疑似误建")
for r in sorted(rows, key=lambda x: x['name']):
    if r['name'] in ('-', '') or not any(c.isalnum() for c in r['name']):
        print(f"  {r['size_kb']:>6}KB [{'私' if r['private'] else '公'}] {r['pushed']} {r['name']}")
print()

# 2) bulk-generated batches: >=3 repos same created day, uniform-ish size, never updated
print("### B. 同日批量生成 (>=3 个同天创建, 疑模板 filler)")
for day in sorted(by_day):
    names = by_day[day]
    if len(names) >= 3:
        detail = [r for r in rows if r['created'] == day]
        print(f"  {day}: {len(names)} 个 -> {', '.join(names)}")
print()

# 3) stale & large (old, untouched, bigger = more clutter)
print("### C. 久未更新 (push < 2026-08-01) 按大小")
stale = [r for r in rows if r['pushed'] and r['pushed'] < '2026-08-01']
stale.sort(key=lambda x: -x['size_kb'])
for r in stale:
    print(f"  {r['size_kb']:>6}KB [{'私' if r['private'] else '公'}] {r['pushed']} {r['name']}")
print()

print("### D. 近期活跃 (push >= 2026-08-20) 大概率有价值")
active = [r for r in rows if r['pushed'] and r['pushed'] >= '2026-08-20']
active.sort(key=lambda x: x['pushed'])
for r in active:
    print(f"  {r['size_kb']:>6}KB [{'私' if r['private'] else '公'}] {r['pushed']} {r['name']}")
