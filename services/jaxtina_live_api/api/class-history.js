const LMS_API_URL = 'https://lmsapi.rikkeiedu.com/v1/mcp/analytics';
const COURSE_START_DATE = '2026-12-14';
const COURSE_START_WEEK_END = '2026-12-20';
const DOW_VN_LIST = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];
const DOW_ORDER = { T2: 0, T3: 1, T4: 2, T5: 3, T6: 4, T7: 5, CN: 6 };

function setCors(req, res) {
  const origin = req.headers.origin || '';
  if (
    origin === 'https://yukimarin.github.io' ||
    origin.startsWith('http://localhost:') ||
    origin.startsWith('http://127.0.0.1:')
  ) {
    res.setHeader('Access-Control-Allow-Origin', origin);
  } else {
    res.setHeader('Access-Control-Allow-Origin', 'https://yukimarin.github.io');
  }
  res.setHeader('Access-Control-Allow-Methods', 'GET, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('Vary', 'Origin');
}

function getVnTodayIso() {
  const vn = new Date(Date.now() + 7 * 3600 * 1000);
  const y = vn.getUTCFullYear();
  const m = String(vn.getUTCMonth() + 1).padStart(2, '0');
  const d = String(vn.getUTCDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function fmtTime12h(hhmm) {
  if (!hhmm || !hhmm.includes(':')) return hhmm || '';
  const [hs, ms] = hhmm.split(':');
  const h = Number(hs);
  const ampm = h < 12 ? 'am' : 'pm';
  const h12 = h >= 1 && h <= 12 ? h : (h === 0 ? 12 : h - 12);
  return `${String(h12).padStart(2, '0')}:${ms}${ampm}`;
}

function extractLevel(className) {
  const m = String(className || '').match(/LV\s*([0-9]+(?:\.[0-9]+)?)/i);
  return m ? `LV${m[1]}` : 'ENG';
}

function generatePlannedSessions(weeklySlots, plannedCount, startIso) {
  if (!weeklySlots.length) return [];
  const slots = [...weeklySlots].sort(
    (a, b) => (DOW_ORDER[a.dayOfWeek] ?? 9) - (DOW_ORDER[b.dayOfWeek] ?? 9) || a.startTime.localeCompare(b.startTime)
  );
  const [sy, sm, sd] = startIso.split('-').map(Number);
  const startDt = new Date(Date.UTC(sy, sm - 1, sd));
  const cur = new Date(startDt.getTime());
  const sessions = [];
  for (let day = 0; day < 220 && sessions.length < plannedCount; day++) {
    const dow = DOW_VN_LIST[cur.getUTCDay()];
    for (const sl of slots) {
      if (sl.dayOfWeek === dow && sessions.length < plannedCount) {
        const y = cur.getUTCFullYear();
        const m = String(cur.getUTCMonth() + 1).padStart(2, '0');
        const d = String(cur.getUTCDate()).padStart(2, '0');
        const weekIdx = Math.floor((cur.getTime() - startDt.getTime()) / (7 * 86400 * 1000)) + 1;
        sessions.push({
          index: sessions.length + 1,
          date: `${y}-${m}-${d}`,
          dayOfWeek: dow,
          weekLabel: `W${weekIdx} (${dow})`,
          dateTimeLabel: `${d}/${m} ${fmtTime12h(sl.startTime)}`,
          slot: `${sl.startTime}-${sl.endTime}`,
        });
      }
    }
    cur.setUTCDate(cur.getUTCDate() + 1);
  }
  return sessions;
}

async function callLms(token, name, args = {}) {
  const body = JSON.stringify({
    jsonrpc: '2.0',
    id: Date.now() + Math.floor(Math.random() * 1000),
    method: 'tools/call',
    params: { name, arguments: args },
  });
  let lastStatus = 0;
  for (let attempt = 0; attempt < 5; attempt++) {
    const resp = await fetch(LMS_API_URL, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
        Accept: 'application/json, text/event-stream',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
      },
      body,
    });
    lastStatus = resp.status;
    if (resp.status === 429 || resp.status >= 500) {
      await new Promise((r) => setTimeout(r, 800 * (attempt + 1) + Math.floor(Math.random() * 400)));
      continue;
    }
    if (!resp.ok) throw new Error(`LMS ${name} HTTP ${resp.status}`);
    let raw = await resp.text();
    for (const line of raw.split('\n')) {
      if (line.startsWith('data:')) {
        raw = line.slice(5).trim();
        break;
      }
    }
    const payload = JSON.parse(raw);
    if (payload.error) throw new Error(`LMS ${name}: ${JSON.stringify(payload.error)}`);
    const text = payload?.result?.content?.[0]?.text || '{}';
    return JSON.parse(text);
  }
  throw new Error(`LMS ${name} failed after retries (HTTP ${lastStatus})`);
}

export default async function handler(req, res) {
  setCors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (req.method !== 'GET') return res.status(405).json({ ok: false, error: 'Method not allowed' });

  const rawToken = (process.env.LMS_TOKEN || '').trim().replace(/^["']|["']$/g, '');
  const token = rawToken.replace(/^LMS_TOKEN=/, '').replace(/^Bearer\s+/i, '').trim();
  if (!token) return res.status(500).json({ ok: false, error: 'Thiếu LMS_TOKEN trên server' });

  const className = String(req.query?.className || '').trim();
  if (!className) return res.status(400).json({ ok: false, error: 'Thiếu tham số className' });
  if (!className.toLowerCase().includes('jaxtina')) {
    return res.status(403).json({ ok: false, error: 'Chỉ hỗ trợ tra cứu các lớp thuộc chương trình Jaxtina' });
  }

  const todayIso = getVnTodayIso();
  const toIso = typeof req.query?.to === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(req.query.to)
    ? (req.query.to > todayIso ? req.query.to : todayIso)
    : todayIso;

  try {
    const found = await callLms(token, 'lms_find_classes', { search: className, limit: 15 });
    const cls = (found.items || []).find((c) => String(c.name || '').trim().toLowerCase() === className.toLowerCase());
    if (!cls) return res.status(404).json({ ok: false, error: `Không tìm thấy lớp ${className}` });

    const ccRes = await callLms(token, 'lms_list_course_classes', { classId: cls.id });
    const ccList = Array.isArray(ccRes) ? ccRes : (ccRes.items || []);
    if (!ccList.length) return res.status(404).json({ ok: false, error: `Lớp ${className} chưa có lớp học phần` });
    const cc = ccList[0];

    const [ttRes, stRes] = await Promise.all([
      callLms(token, 'lms_timetable_sessions', {
        classId: cls.id,
        from: COURSE_START_DATE,
        to: COURSE_START_WEEK_END,
        limit: 30,
      }),
      callLms(token, 'lms_course_class_statistics', { courseClassId: cc.courseClassId }),
    ]);

    let teacherName = cc.teacherName || '';
    const weeklySlots = [];
    const seen = new Set();
    for (const it of (ttRes.items || [])) {
      const key = `${it.dayOfWeek || ''}|${it.startTime || ''}`;
      if (seen.has(key)) continue;
      seen.add(key);
      if (!teacherName && it.assignedTeacher?.fullName) teacherName = it.assignedTeacher.fullName;
      weeklySlots.push({
        dayOfWeek: it.dayOfWeek || '',
        startTime: it.startTime || '',
        endTime: it.endTime || '',
        room: it.room || '',
        campus: it.campus || '',
      });
    }
    weeklySlots.sort((a, b) => (DOW_ORDER[a.dayOfWeek] ?? 9) - (DOW_ORDER[b.dayOfWeek] ?? 9) || a.startTime.localeCompare(b.startTime));

    const rawStudents = stRes.students || [];
    let plannedSessions = String(cc.courseCode || '').includes('105') ? 32 : 24;
    if (rawStudents.length && Number(rawStudents[0]?.absence?.plannedSessions) > 0) {
      plannedSessions = Number(rawStudents[0].absence.plannedSessions);
    }

    const sessions = generatePlannedSessions(weeklySlots, plannedSessions, COURSE_START_DATE);
    const pastSessions = sessions.filter((s) => s.date <= toIso);

    const attResults = [];
    for (let i = 0; i < pastSessions.length; i += 4) {
      const batch = pastSessions.slice(i, i + 4);
      const resBatch = await Promise.all(
        batch.map((s) =>
          callLms(token, 'lms_attendance_by_student', {
            classId: cls.id,
            from: s.date,
            to: s.date,
            limit: 50,
          }).then((r) => ({ date: s.date, items: r.items || [] }))
        )
      );
      attResults.push(...resBatch);
    }

    const attByDate = new Map();
    for (const r of attResults) {
      const m = new Map();
      for (const a of r.items) {
        if (!a.studentId || !a.records) continue;
        let code = 'P';
        if ((a.absentUnexcused || 0) > 0) code = 'A';
        else if ((a.absentExcused || 0) > 0) code = 'E';
        else if ((a.late || 0) > 0) code = 'L';
        m.set(a.studentId, code);
      }
      attByDate.set(r.date, m);
    }

    const students = rawStudents
      .map((s) => {
        const sid = s.studentId;
        const att = {};
        let p = 0, l = 0, e = 0, a = 0;
        for (const sess of pastSessions) {
          const code = attByDate.get(sess.date)?.get(sid) || '-';
          att[sess.date] = code;
          if (code === 'P') p++;
          else if (code === 'L') l++;
          else if (code === 'E') e++;
          else if (code === 'A') a++;
        }
        const rec = p + l + e + a;
        return {
          studentCode: String(s.studentCode || '').trim(),
          fullName: String(s.fullName || '').trim(),
          attendance: att,
          present: p + l,
          late: l,
          excused: e,
          absentUnexcused: a,
          recorded: rec,
          ratePct: rec > 0 ? Number((((p + l) / rec) * 100).toFixed(1)) : null,
        };
      })
      .sort((x, y) => {
        const cx = String(x.studentCode || '').trim().toUpperCase();
        const cy = String(y.studentCode || '').trim().toUpperCase();
        if (cx && cy && cx !== cy) {
          return cx.localeCompare(cy, 'en', { numeric: true, sensitivity: 'base' });
        }
        return x.fullName.localeCompare(y.fullName, 'vi');
      });

    const courseStart = sessions.length ? sessions[0].date : COURSE_START_DATE;
    const courseEnd = sessions.length ? sessions[sessions.length - 1].date : toIso;

    return res.status(200).json({
      ok: true,
      className: cls.name,
      courseCode: cc.courseCode || '',
      courseName: cc.courseName || '',
      level: extractLevel(cls.name),
      region: cls.name.startsWith('HCM-') ? 'TP.HCM' : 'Hà Nội',
      campus: [...new Set(weeklySlots.map((s) => s.campus).filter(Boolean))].join(', '),
      teacherName,
      rooms: [...new Set(weeklySlots.map((s) => s.room).filter(Boolean))].join(', '),
      timing: weeklySlots.map((s) => `${s.dayOfWeek} (${s.startTime}–${s.endTime})`).join(', '),
      plannedSessions,
      courseStart,
      courseEnd,
      fromDate: COURSE_START_DATE,
      toDate: toIso,
      sessions,
      students,
    });
  } catch (err) {
    return res.status(502).json({ ok: false, error: err.message });
  }
}
