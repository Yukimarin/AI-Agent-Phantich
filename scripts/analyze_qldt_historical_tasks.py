import json
from collections import Counter

with open('data/processed/daily_reports_raw_cache.json', encoding='utf-8') as f:
    cache = json.load(f)

names = {
    'chinh': 'Mai Xuân Chinh',
    'phước': 'Trần Thị Mỹ Phước',
    'huyền trang': 'Huyền Trang',
    'bách': 'Nguyễn Xuân Bách',
    'tươi': 'Nguyễn Thị Tươi'
}

extracted = {k: [] for k in names}

for date, reports in cache.items():
    for r in reports:
        user = r.get('user', '')
        user_lower = user.lower()
        for k, full_name in names.items():
            # Match
            if k == 'huyền trang' and 'huyền trang' in user_lower:
                for t in r.get('tasks', []):
                    extracted[k].append({'date': date, 'user': user, 'title': t.get('title', ''), 'hours': t.get('hours', 0)})
            elif k != 'huyền trang' and k in user_lower:
                for t in r.get('tasks', []):
                    extracted[k].append({'date': date, 'user': user, 'title': t.get('title', ''), 'hours': t.get('hours', 0)})

# Check if there is any 'trang' that is QLĐT
for date, reports in cache.items():
    for r in reports:
        u = r.get('user', '')
        if 'trang' in u.lower() and 'đặng' not in u.lower():
            if not any(t['user'] == u for t in extracted['huyền trang']):
                for t in r.get('tasks', []):
                    extracted['huyền trang'].append({'date': date, 'user': u, 'title': t.get('title', ''), 'hours': t.get('hours', 0)})

for k, task_list in extracted.items():
    users = set(t['user'] for t in task_list)
    print(f"=== {names[k].upper()} ({', '.join(users)}): {len(task_list)} tasks ===")
    tot_h = sum(t['hours'] for t in task_list if isinstance(t['hours'], (int, float)))
    print(f"    Tổng giờ ghi nhận: {tot_h:.1f}h")
    # Show sample task categories
    for t in task_list[:8]:
        print(f"    [{t['date']}] ({t['hours']}h): {t['title']}")
    print()

