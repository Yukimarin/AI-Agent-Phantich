import json

with open(r'C:\Users\DELL\.gemini\antigravity\brain\839f8e5f-14aa-4b47-aa69-0a545e08fa81\.system_generated\steps\5798\output.txt', encoding='utf-8') as f:
    d09 = json.load(f)
with open(r'C:\Users\DELL\.gemini\antigravity\brain\839f8e5f-14aa-4b47-aa69-0a545e08fa81\.system_generated\steps\5847\output.txt', encoding='utf-8') as f:
    d10 = json.load(f)
with open('config/worklane_roster.json', encoding='utf-8') as f:
    roster = json.load(f)['staffRoster']

for day, d in [('2026-11-09 (Thứ 2)', d09), ('2026-11-10 (Thứ 3)', d10)]:
    reports = d.get('reports', [])
    reporters = {r.get('user'): r for r in reports}
    tot_hours = sum(r.get('stats', {}).get('hours', 0) for r in reports)
    tot_tasks = sum(r.get('stats', {}).get('total', 0) for r in reports)
    tot_done = sum(r.get('stats', {}).get('done', 0) for r in reports)
    
    missing = []
    for k, v in roster.items():
        name = v.get('name')
        if name not in reporters and not v.get('end_date'):
            missing.append(f"{name} ({v.get('group')})")
            
    print(f"=== NGÀY {day} ===")
    print(f"Tổng báo cáo: {len(reports)} nhân sự | Tổng giờ: {tot_hours:.1f}h | Tasks: {tot_done}/{tot_tasks} ({tot_done/tot_tasks*100:.1f}%)")
    print(f"Chưa báo cáo ({len(missing)} người):")
    for m in missing:
        print(f"  - {m}")
    print()

# Group breakdown
print("=== CHI TIẾT THEO KHỐI (CẢ 2 NGÀY) ===")
all_names = set(list(roster.keys()))
for day, d in [('2026-11-09', d09), ('2026-11-10', d10)]:
    by_group = {}
    for r in d.get('reports', []):
        u = r.get('user')
        info = roster.get(u.lower(), {})
        grp = info.get('group', 'Khác')
        hrs = r.get('stats', {}).get('hours', 0)
        by_group.setdefault(grp, []).append((u, hrs))
    print(f"--- Ngày {day} ---")
    for grp, members in sorted(by_group.items()):
        tot_grp_h = sum(m[1] for m in members)
        print(f"  [{grp}] ({len(members)} người - {tot_grp_h:.1f}h):")
        for u, h in members:
            print(f"    * {u}: {h:.1f}h")

