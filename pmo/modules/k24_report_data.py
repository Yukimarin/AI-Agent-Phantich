"""Dữ liệu Báo cáo toàn cảnh K24 (bản chuẩn hóa 10/11/2026).

Nguồn:
  1. Danh sách chính thức PTIT (mã PTIT-K2-*) đã đối soát 04/11/2026:
     Doi_Soat_Hoc_Vien_PTIT_Va_Ty_Le_Truot_Mon_20261104.xlsx / 01_Doi_Soat_SV_Chinh_Thuc
  2. CCCD + SĐT: Bao_Cao_Tu_Van_Hoc_Vien_PTIT_CCCD_Va_Nguy_Co_20261105.xlsx
  3. Điểm từng môn: MySQL qldt_el (final_results), ghép theo CCCD -> SĐT -> họ tên duy nhất.
  4. Thị trường: omarTBakr/Tech-job-market-analysis-using-PostgreSQL (query_results, 2023).

Script chỉ tính số; phần nhận định viết trong dashboard builder.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent.parent
XLSX_DIR = ROOT / 'output' / '02_Thong_Ke_Dot_Xuat_Theo_Task' / 'Excel_Xlsx'


def _resolve_xlsx(filename: str) -> Path:
    direct = XLSX_DIR / filename
    if direct.exists():
        return direct
    grouped = XLSX_DIR / '02_Hoc_Vu_K25_Va_Doi_Soat_PTIT' / filename
    if grouped.exists():
        return grouped
    found = next(XLSX_DIR.rglob(filename), None)
    return found if found is not None else direct


OFFICIAL = _resolve_xlsx('Doi_Soat_Hoc_Vien_PTIT_Va_Ty_Le_Truot_Mon_20261104.xlsx')
CONTACT = _resolve_xlsx('Bao_Cao_Tu_Van_Hoc_Vien_PTIT_CCCD_Va_Nguy_Co_20261105.xlsx')
MARKET_DIR = ROOT / 'data' / 'inputs' / 'tech_job_market'

# Khung chương trình K24 (Kỳ 1-4) — nhóm môn chuẩn hóa từ course_code LMS
COURSE_MAP = [
    (r'^IT101', 'IT101'), (r'^IT102', 'IT102'), (r'^\[?IT103B', 'IT103'), (r'^IT103A', 'IT103A'),
    (r'^IT103-K24', 'IT103'), (r'^IT201', 'IT201'), (r'^IT104', 'IT104'), (r'^IT105', 'IT105'),
    (r'^IT-?106', 'IT106'), (r'^IT202', 'IT202'), (r'^IT203A', 'IT203A'), (r'^IT203B', 'IT203B'),
    (r'^IT210', 'IT210'), (r'^IT211', 'IT211'), (r'^IT-212', 'IT212'), (r'^IT213', 'IT213'),
    (r'^IT214', 'IT214'), (r'^IT-209', 'IT209'), (r'^SKL01', 'SKL01'),
    (r'^ITTTRK301', 'TT1'), (r'^\[?ITTTRK302', 'TT2'),
]
COURSE_NAME = {
    'IT101': 'Nhập môn CNTT', 'IT102': 'Lập trình C', 'IT103': 'Web HTML/CSS/JS', 'IT201': 'CTDL & Giải thuật',
    'IT104': 'ReactJS', 'IT105': 'Phân tích thiết kế HT', 'IT106': 'Agile/Scrum', 'IT202': 'Cơ sở dữ liệu',
    'IT203A': 'Java Fundamental', 'IT203B': 'Java Advanced', 'IT210': 'Java Web Application',
    'IT211': 'Java Web Service', 'IT212': 'AI Application', 'IT213': 'AI Integration',
    'IT214': 'Microservices', 'IT209': 'DevOps Fundamentals', 'SKL01': 'Kỹ năng làm việc nhóm',
    'TT1': 'Thực tập kỳ I', 'TT2': 'Thực tập kỳ II',
}
FE = ['IT103', 'IT104']
BE = ['IT202', 'IT203A', 'IT203B', 'IT210', 'IT211']
CORE = ['IT102', 'IT201']
STRONG = 70.0  # ngưỡng điểm đồ án để xếp "vững"


def _norm(s) -> str:
    s = unicodedata.normalize('NFC', str(s or '')).strip().lower()
    return re.sub(r'\s+\d+$', '', re.sub(r'\s+', ' ', s))


def _digits(s) -> str:
    d = re.sub(r'\D', '', str(s or ''))
    return d[-9:] if len(d) >= 9 else ''


def course_key(code: str | None):
    c = (code or '').strip()
    for pat, key in COURSE_MAP:
        if re.match(pat, c, re.I):
            return key
    return None


def load_official() -> list[dict]:
    rows = openpyxl.load_workbook(OFFICIAL, read_only=True)['01_Doi_Soat_SV_Chinh_Thuc'].iter_rows(min_row=5, values_only=True)
    contact = {}
    for r in openpyxl.load_workbook(CONTACT, read_only=True)['02_DS_Chi_Tiet_Kem_MaSV_LienHe'].iter_rows(min_row=5, values_only=True):
        if r and r[1]:
            contact[str(r[1]).strip()] = (r[3], r[4])
    out = []
    for r in rows:
        if not (r and isinstance(r[1], str) and r[1].startswith('PTIT-K2')):
            continue
        code = r[1].strip()
        cccd, phone = contact.get(code, (None, None))
        cohort = r[3]
        file_st = r[5]
        if cohort in ('KS25', 'KS26'):
            group = 'Xuống khóa ' + cohort.replace('KS', 'K')
        elif file_st == 'Đang theo học':
            group = 'Thực học K24'
        elif file_st in ('Bảo lưu', 'Nghỉ học có thời hạn'):
            group = 'Bảo lưu / Nghỉ có thời hạn'
        elif file_st == 'Chuyển học lại khóa sau':
            group = 'Chờ chuyển khóa'
        else:
            group = 'Bỏ học / Đình chỉ'
        detail = str(r[14] or '')
        per_ky = {int(k): (int(a), int(b)) for k, a, b in re.findall(r'Kỳ (\d): (\d+)/(\d+) nợ', detail)}
        out.append({
            'code': code, 'name': r[2], 'cohort': cohort, 'class': r[4],
            'campus': 'HCM' if str(r[4]).startswith('HCM') else 'HN',
            'file_status': file_st, 'sys_status': r[6], 'group': group,
            'ky': str(r[9] or ''), 'total': int(r[10] or 0), 'passed': int(r[11] or 0), 'failed': int(r[12] or 0),
            'per_ky': per_ky, 'cccd': cccd, 'phone': phone,
        })
    return out


def attach_lms(students: list[dict], host='127.0.0.1', port=3307, user='root', password='', database='qldt_el') -> dict:
    import mysql.connector
    conn = mysql.connector.connect(host=host, port=port, user=user, password=password, database=database)
    cur = conn.cursor(dictionary=True)
    cur.execute('SELECT id, full_name, phone, identity_card FROM students')
    by_cccd, by_phone, by_name = {}, {}, defaultdict(list)
    for s in cur.fetchall():
        if s['identity_card'] and len(str(s['identity_card']).strip()) >= 9:
            by_cccd[str(s['identity_card']).strip()] = s['id']
        if _digits(s['phone']):
            by_phone.setdefault(_digits(s['phone']), s['id'])
        by_name[_norm(s['full_name'])].append(s['id'])
    how = Counter()
    for st in students:
        sid, m = None, None
        if st['cccd'] and str(st['cccd']).strip() in by_cccd:
            sid, m = by_cccd[str(st['cccd']).strip()], 'cccd'
        elif _digits(st['phone']) in by_phone:
            sid, m = by_phone[_digits(st['phone'])], 'sdt'
        elif len(by_name.get(_norm(st['name']), [])) == 1:
            sid, m = by_name[_norm(st['name'])][0], 'ten'
        st['lms_id'] = sid
        how[m or 'khong_khop'] += 1
    ids = [s['lms_id'] for s in students if s['lms_id']]
    cur.execute(f"""SELECT fr.student_id, co.course_code, fr.pass, fr.project FROM final_results fr
                    JOIN courses co ON co.id = fr.course_id WHERE fr.student_id IN ({','.join(map(str, ids)) or '0'})""")
    res = defaultdict(lambda: defaultdict(list))
    for r in cur.fetchall():
        k = course_key(r['course_code'])
        if k:
            res[r['student_id']][k].append((1 if r['pass'] == 1 else 0, float(r['project'] or 0)))
    conn.close()
    for st in students:
        rec = res.get(st['lms_id'], {}) if st['lms_id'] else {}
        # IT103 của K24 tương đương IT103A + IT103B (K25) khi học lại
        if 'IT103' not in rec and 'IT103A' in rec:
            rec['IT103'] = rec['IT103A']
        st['courses'] = {}
        for k, v in rec.items():
            if k == 'IT103A':
                continue
            flags = [p for p, _ in v]
            st['courses'][k] = {'passed': any(flags), 'retake': (0 in flags) and any(flags), 'attempts': len(v),
                                'project': max((pr for p, pr in v if p), default=0.0)}
        p = lambda ks: all(st['courses'].get(k, {}).get('passed') for k in ks)
        pj = lambda k: st['courses'].get(k, {}).get('project', 0.0)
        st['fe_ok'], st['be_ok'], st['core_ok'] = p(FE), p(BE), p(CORE)
        st['fullstack_ok'] = st['fe_ok'] and st['be_ok'] and st['core_ok']
        # "Vững": điểm đồ án cuối môn ≥ 70 ở ReactJS (FE) và Java Web Service (BE)
        st['fe_strong'] = st['fe_ok'] and pj('IT104') >= STRONG
        st['be_strong'] = st['be_ok'] and pj('IT211') >= STRONG
        st['fullstack_strong'] = st['fullstack_ok'] and st['fe_strong'] and st['be_strong']
        st['p_it104'], st['p_it211'] = pj('IT104'), pj('IT211')
        st['has_lms'] = bool(rec)
    return dict(how)


def classify(st: dict) -> None:
    """Xếp vị trí phù hợp — chỉ dựa trên môn đã qua trong LMS."""
    c = lambda k: st['courses'].get(k, {}).get('passed', False)
    if st['group'] != 'Thực học K24':
        st['track'], st['plan'] = '—', '—'
        st['debt_courses'] = ''
        return
    if not st['has_lms']:
        st['track'], st['plan'] = 'Chưa đủ dữ liệu LMS', 'Đối chiếu điểm thủ công'
    elif st['fullstack_strong']:
        st['track'], st['plan'] = '1. Fullstack – vững', 'Lộ trình A (3 tuần): dự án tích hợp, Git, Docker, AWS cơ bản, phỏng vấn thử'
    elif st['fullstack_ok']:
        st['track'], st['plan'] = '2. Fullstack – đạt, cần củng cố', 'Lộ trình A (4 tuần) + làm lại đồ án React/Java Web Service'
    elif st['be_ok']:
        st['track'], st['plan'] = '3. Backend Java', 'Lộ trình A nhánh Backend (4 tuần) + trả nợ môn FE/nền tảng'
    elif st['fe_ok'] and st['core_ok']:
        st['track'], st['plan'] = '4. Frontend React', 'Lộ trình A nhánh Frontend (4 tuần) + trả nợ môn Java'
    elif c('IT202') and c('IT105') and c('IT106'):
        st['track'], st['plan'] = '5. Tester / QA, BA', 'Lộ trình B (4 tuần): kiểm thử, SQL, Jira, Postman'
    elif c('IT209'):
        st['track'], st['plan'] = '6. IT Support / Vận hành', 'Lộ trình C (3 tuần): Linux, mạng, triển khai ứng dụng'
    else:
        st['track'], st['plan'] = '7. Chưa đủ chuẩn – học lại nền tảng', 'Lộ trình D: trả nợ IT102/IT202/IT203A trước khi thực tập'
    st['debt_courses'] = ', '.join(COURSE_NAME[k] for k, v in st['courses'].items() if not v['passed'] and k in COURSE_NAME)


def completion_bin(st: dict) -> str:
    if st['total'] == 0:
        return 'Chưa có điểm'
    pct = st['passed'] / st['total'] * 100
    if pct >= 100:
        return '100%'
    if pct >= 90:
        return '90 – <100%'
    if pct >= 80:
        return '80 – <90%'
    if pct >= 60:
        return '60 – <80%'
    return '< 60%'


def debt_bin(n: int) -> str:
    return '0 môn' if n == 0 else '1–2 môn' if n <= 2 else '3–4 môn' if n <= 4 else '≥ 5 môn'


def load_market() -> dict:
    jobs = {r['job_title']: r for r in csv.DictReader(open(MARKET_DIR / 'job_analysis.csv', encoding='utf-8'))}
    skills = {r['job_title']: r for r in csv.DictReader(open(MARKET_DIR / 'skill.csv', encoding='utf-8'))}
    year = {r['year']: int(r['job_count']) for r in csv.DictReader(open(MARKET_DIR / 'jobs_per_year.csv', encoding='utf-8'))}
    def top(title, n=12, only=None):
        tot = int(jobs[title]['total_jobs'])
        items = [(k[:-6], int(v or 0)) for k, v in skills[title].items() if k.endswith('_count')]
        if only:
            items = [i for i in items if i[0] in only]
        items.sort(key=lambda x: -x[1])
        return [{'skill': k, 'count': v, 'pct': round(v / tot * 100, 1)} for k, v in items[:n]]
    roles = [{'title': t, 'jobs': int(r['total_jobs']), 'salary': int(r['average_salary']),
              'no_degree_pct': round(int(r['no_degree']) / int(r['total_jobs']) * 100, 1),
              'remote_pct': round(int(r['remote']) / int(r['total_jobs']) * 100, 1)} for t, r in jobs.items()]
    return {
        'total': sum(year.values()), 'years': year, 'roles': sorted(roles, key=lambda x: -x['jobs']),
        'se_top': top('Software Engineer'), 'ba_top': top('Business Analyst', 8), 'cloud_top': top('Cloud Engineer', 8),
    }


def build_dataset() -> dict:
    students = load_official()
    match = attach_lms(students)
    for s in students:
        classify(s)
        s['completion_bin'] = completion_bin(s)
        s['debt_bin'] = debt_bin(s['failed'])
    active = [s for s in students if s['group'] == 'Thực học K24']
    camps = ('HN', 'HCM')

    groups = ['Thực học K24', 'Xuống khóa K25', 'Xuống khóa K26', 'Bảo lưu / Nghỉ có thời hạn', 'Bỏ học / Đình chỉ', 'Chờ chuyển khóa']
    overview = {g: {c: sum(1 for s in students if s['group'] == g and s['campus'] == c) for c in camps} for g in groups}
    intake = {c: sum(1 for s in students if s['campus'] == c) for c in camps}

    # Rời K24 theo kỳ dừng (từ cột "Kỳ học hiện tại")
    leave_by_ky = defaultdict(Counter)
    for s in students:
        if s['group'] != 'Thực học K24':
            ky = s['ky'][:4] if s['ky'].startswith('Kỳ') else 'Khác'
            leave_by_ky[ky][s['group']] += 1
    # Trượt môn theo từng kỳ (toàn bộ 342 SV, từ "Chi tiết nợ môn theo từng kỳ học")
    fail_by_ky = {}
    for k in (1, 2, 3, 4):
        studied = [s for s in students if k in s['per_ky']]
        fail_by_ky[k] = {
            'students': len(studied),
            'with_fail': sum(1 for s in studied if s['per_ky'][k][0] > 0),
            'fail_courses': sum(s['per_ky'][k][0] for s in studied),
            'courses': sum(s['per_ky'][k][1] for s in studied),
        }

    comp_bins = ['100%', '90 – <100%', '80 – <90%', '60 – <80%', '< 60%', 'Chưa có điểm']
    debt_bins = ['0 môn', '1–2 môn', '3–4 môn', '≥ 5 môn']
    completion = {b: {c: sum(1 for s in active if s['completion_bin'] == b and s['campus'] == c) for c in camps} for b in comp_bins}
    debt = {b: {c: sum(1 for s in active if s['debt_bin'] == b and s['campus'] == c) for c in camps} for b in debt_bins}

    # Tỷ lệ qua từng môn trong nhóm thực học (theo LMS)
    course_pass = []
    for k in ['IT101', 'IT102', 'IT103', 'IT201', 'IT104', 'IT105', 'IT106', 'IT202', 'IT203A', 'IT203B',
              'IT210', 'IT211', 'SKL01', 'IT212', 'IT213', 'IT214', 'IT209']:
        took = [s for s in active if k in s['courses']]
        if took:
            course_pass.append({'key': k, 'name': COURSE_NAME[k], 'took': len(took),
                                'passed': sum(1 for s in took if s['courses'][k]['passed']),
                                'not_passed': sum(1 for s in took if not s['courses'][k]['passed'])})

    with_lms = [s for s in active if s['has_lms']]
    comp = {
        'with_lms': len(with_lms),
        'fe_ok': sum(s['fe_ok'] for s in with_lms), 'be_ok': sum(s['be_ok'] for s in with_lms),
        'core_ok': sum(s['core_ok'] for s in with_lms),
        'fullstack_ok': sum(s['fullstack_ok'] for s in with_lms),
        'fullstack_strong': sum(s['fullstack_strong'] for s in with_lms),
        'fe_strong': sum(s['fe_strong'] for s in with_lms), 'be_strong': sum(s['be_strong'] for s in with_lms),
        # Đối chiếu nhóm vị trí trong dữ liệu thị trường
        'role_se': sum(s['be_ok'] and s['core_ok'] for s in with_lms),
        'role_ba': sum(all(s['courses'].get(k, {}).get('passed') for k in ('IT202', 'IT105', 'IT106')) for s in with_lms),
        'role_cloud': sum(all(s['courses'].get(k, {}).get('passed') for k in ('IT209', 'IT214')) for s in with_lms),
        'role_fe': sum(s['fe_ok'] for s in with_lms),
        'weak_both': sum((not s['fe_ok']) and (not s['be_ok']) for s in with_lms),
        'tracks': Counter(s['track'] for s in active),
        'tracks_campus': {c: Counter(s['track'] for s in active if s['campus'] == c) for c in camps},
    }
    return {
        'students': students, 'active': active, 'intake': intake, 'overview': overview, 'groups': groups,
        'leave_by_ky': {k: dict(v) for k, v in sorted(leave_by_ky.items())}, 'fail_by_ky': fail_by_ky,
        'completion': completion, 'comp_bins': comp_bins, 'debt': debt, 'debt_bins': debt_bins,
        'course_pass': course_pass, 'comp': comp, 'match': match, 'market': load_market(),
    }


if __name__ == '__main__':
    d = build_dataset()
    print('Intake', d['intake'], 'Tổng', sum(d['intake'].values()))
    for g, v in d['overview'].items():
        print(f'  {g:30} HN {v["HN"]:4}  HCM {v["HCM"]:4}  Tổng {v["HN"] + v["HCM"]:4}')
    print('Ghép LMS', d['match'])
    print('Rời K24 theo kỳ', d['leave_by_ky'])
    print('Trượt theo kỳ', d['fail_by_ky'])
    print('Hoàn thành', d['completion'])
    print('Nợ', d['debt'])
    print('Năng lực', {k: v for k, v in d['comp'].items() if k not in ('tracks_campus',)})
    for c in d['course_pass']:
        print('  ', c)
