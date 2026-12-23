const LMS_API_URL = 'https://lmsapi.rikkeiedu.com/v1/mcp/analytics';
const COURSE_START_DATE = '2026-12-14';
const COURSE_START_WEEK_END = '2026-12-20';
const CACHE_TTL_MS = 60_000;

function compareStudentsStable(a, b) {
  const ca = String(a?.studentCode || '').trim().toUpperCase();
  const cb = String(b?.studentCode || '').trim().toUpperCase();
  if (ca && cb && ca !== cb) {
    return ca.localeCompare(cb, 'en', { numeric: true, sensitivity: 'base' });
  }
  const na = String(a?.fullName || '').trim();
  const nb = String(b?.fullName || '').trim();
  if (na !== nb) return na.localeCompare(nb, 'vi');
  return String(a?.studentId || '').localeCompare(String(b?.studentId || ''));
}

const DOW_VN_LIST = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];
const DOW_ORDER = { T2: 0, T3: 1, T4: 2, T5: 3, T6: 4, T7: 5, CN: 6 };

const cache = new Map();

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

function getVnNow() {
  const now = new Date();
  const vn = new Date(now.getTime() + 7 * 3600 * 1000);
  const yyyy = vn.getUTCFullYear();
  const mm = String(vn.getUTCMonth() + 1).padStart(2, '0');
  const dd = String(vn.getUTCDate()).padStart(2, '0');
  const hh = String(vn.getUTCHours()).padStart(2, '0');
  const mi = String(vn.getUTCMinutes()).padStart(2, '0');
  return {
    isoDate: `${yyyy}-${mm}-${dd}`,
    fetchedAt: `${yyyy}-${mm}-${dd} ${hh}:${mi}`,
  };
}

function formatDateVn(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  const dow = DOW_VN_LIST[dt.getUTCDay()];
  return {
    dow,
    label: `${dow}, ${String(d).padStart(2, '0')}/${String(m).padStart(2, '0')}/${y}`,
    short: `${String(d).padStart(2, '0')}/${String(m).padStart(2, '0')}`,
    dmy: `${String(d).padStart(2, '0')}/${String(m).padStart(2, '0')}/${y}`,
  };
}

function extractLevel(className) {
  const m = String(className || '').match(/LV\s*([0-9]+(?:\.[0-9]+)?)/i);
  return m ? `LV${m[1]}` : 'ENG';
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
    if (!resp.ok) {
      throw new Error(`LMS ${name} HTTP ${resp.status}`);
    }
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

async function fetchClassData(token, cls, targetIso, targetDow) {
  const classId = cls.id;
  const className = cls.name;
  const region = className.startsWith('HCM-') ? 'TP.HCM' : 'Hà Nội';

  const ccRes = await callLms(token, 'lms_list_course_classes', { classId });
  const ccList = Array.isArray(ccRes) ? ccRes : (ccRes.items || []);
  if (!ccList.length) return null;
  const cc = ccList[0];
  const courseClassId = cc.courseClassId;
  const courseCode = cc.courseCode || '';
  let teacherName = cc.teacherName || '';

  const [ttRes, stRes, attRes] = await Promise.all([
    callLms(token, 'lms_timetable_sessions', {
      classId,
      from: COURSE_START_DATE,
      to: COURSE_START_WEEK_END,
      limit: 30,
    }),
    callLms(token, 'lms_course_class_statistics', { courseClassId }),
    callLms(token, 'lms_attendance_by_student', {
      classId,
      from: targetIso,
      to: targetIso,
      limit: 50,
    }),
  ]);

  const weeklySlots = [];
  const seen = new Set();
  for (const it of (ttRes.items || [])) {
    const key = `${it.dayOfWeek || ''}|${it.startTime || ''}`;
    if (seen.has(key)) continue;
    seen.add(key);
    if (!teacherName && it.assignedTeacher && it.assignedTeacher.fullName) {
      teacherName = it.assignedTeacher.fullName;
    }
    weeklySlots.push({
      dayOfWeek: it.dayOfWeek || '',
      startTime: it.startTime || '',
      endTime: it.endTime || '',
      room: it.room || '',
      campus: it.campus || '',
    });
  }
  weeklySlots.sort((a, b) => (DOW_ORDER[a.dayOfWeek] ?? 9) - (DOW_ORDER[b.dayOfWeek] ?? 9) || a.startTime.localeCompare(b.startTime));

  const timing = weeklySlots.map((s) => `${s.dayOfWeek} (${s.startTime}–${s.endTime})`).join(', ');
  const rooms = [...new Set(weeklySlots.map((s) => s.room).filter(Boolean))].join(', ');
  const campus = [...new Set(weeklySlots.map((s) => s.campus).filter(Boolean))].join(', ');
  const todaySlotObj = weeklySlots.find((s) => s.dayOfWeek === targetDow) || null;
  const hasSchedule = Boolean(todaySlotObj);
  const slot = todaySlotObj ? `${todaySlotObj.startTime}–${todaySlotObj.endTime}` : '';
  const todayRoom = todaySlotObj?.room || rooms;

  const rawStudents = stRes.students || [];
  const studentById = new Map();
  for (const s of rawStudents) {
    studentById.set(s.studentId, {
      studentId: s.studentId || '',
      studentCode: String(s.studentCode || '').trim(),
      fullName: String(s.fullName || '').trim(),
      status: '-',
    });
  }

  let present = 0;
  let late = 0;
  let excused = 0;
  let absentUnexcused = 0;
  const absentStudents = [];

  for (const a of (attRes.items || [])) {
    const sid = a.studentId;
    if (!sid || !a.records) continue;
    let code = 'P';
    if ((a.absentUnexcused || 0) > 0) {
      code = 'A';
      absentUnexcused += 1;
    } else if ((a.absentExcused || 0) > 0) {
      code = 'E';
      excused += 1;
    } else if ((a.late || 0) > 0) {
      code = 'L';
      late += 1;
    } else {
      code = 'P';
      present += 1;
    }
    const existing = studentById.get(sid);
    if (existing) existing.status = code;
    if (code === 'A' || code === 'E') {
      const info = existing || { studentCode: a.studentCode || '', fullName: a.fullName || '' };
      absentStudents.push({
        className,
        region,
        teacher: teacherName,
        studentCode: info.studentCode,
        fullName: info.fullName,
        code,
        status: code === 'A' ? 'Vắng không phép (A)' : 'Vắng có phép (E)',
      });
    }
  }

  const totalStudents = rawStudents.length;
  const marked = present + late + excused + absentUnexcused;
  const unmarked = Math.max(0, totalStudents - marked);
  const absentTotal = excused + absentUnexcused;
  const attendanceRate = marked > 0 ? Number((((present + late) / marked) * 100).toFixed(1)) : null;
  const absenceRate = marked > 0 ? Number(((absentTotal / marked) * 100).toFixed(1)) : null;
  const absRates = rawStudents
    .map((s) => (typeof s?.absence?.rate === 'number' ? Number(s.absence.rate) : null))
    .filter((v) => v !== null && !Number.isNaN(v));
  const overallAttendanceRate = absRates.length > 0
    ? Number((100.0 - absRates.reduce((acc, v) => acc + v, 0) / absRates.length).toFixed(1))
    : attendanceRate;
  const excelFile = `Report_Diem_Danh_${className.replace(/[^A-Za-z0-9.]+/g, '_')}.xlsx`;
  const students = [...studentById.values()]
    .sort(compareStudentsStable)
    .map(({ studentCode, fullName, status }) => ({ studentCode, fullName, status }));

  return {
    className,
    courseCode,
    level: extractLevel(className),
    region,
    campus,
    rooms,
    timing,
    teacherName,
    totalStudents,
    overallAttendanceRate,
    excelFile,
    students,
    daySummary: {
      hasSchedule,
      slot,
      room: todayRoom,
      marked,
      unmarked,
      present,
      late,
      excused,
      absentUnexcused,
      absentTotal,
      attendanceRate,
      absenceRate,
    },
    absentStudents,
  };
}

export default async function handler(req, res) {
  setCors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (req.method !== 'GET') return res.status(405).json({ ok: false, error: 'Method not allowed' });

  const rawToken = (process.env.LMS_TOKEN || '').trim().replace(/^["']|["']$/g, '');
  const token = rawToken.replace(/^LMS_TOKEN=/, '').replace(/^Bearer\s+/i, '').trim();
  if (!token) {
    return res.status(500).json({ ok: false, error: 'Thiếu cấu hình LMS_TOKEN trên server' });
  }

  const vnNow = getVnNow();
  const qDate = typeof req.query?.date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(req.query.date)
    ? req.query.date
    : vnNow.isoDate;

  const force = req.query?.force === '1';
  const cached = cache.get(qDate);
  if (!force && cached && Date.now() - cached.ts < CACHE_TTL_MS) {
    return res.status(200).json(cached.payload);
  }

  try {
    const dtInfo = formatDateVn(qDate);
    const found = await callLms(token, 'lms_find_classes', { search: 'Jaxtina', limit: 50 });
    const clsItems = (found.items || [])
      .filter((c) => String(c.name || '').toLowerCase().includes('jaxtina'))
      .sort((a, b) => String(a.name || '').localeCompare(String(b.name || '')));

    // Chạy theo đợt 2 lớp song song (giãn nhịp 250ms) để tránh rate limit 429 của LMS
    const classes = [];
    for (let i = 0; i < clsItems.length; i += 2) {
      const batch = clsItems.slice(i, i + 2);
      const resBatch = await Promise.all(batch.map((c) => fetchClassData(token, c, qDate, dtInfo.dow)));
      for (const item of resBatch) {
        if (item) classes.push(item);
      }
      if (i + 2 < clsItems.length) {
        await new Promise((r) => setTimeout(r, 250));
      }
    }

    const totalClasses = classes.length;
    const totalStudents = classes.reduce((s, c) => s + c.totalStudents, 0);
    const hnClasses = classes.filter((c) => c.region === 'Hà Nội');
    const hcmClasses = classes.filter((c) => c.region === 'TP.HCM');
    const schedToday = classes.filter((c) => c.daySummary.hasSchedule);
    const markedToday = schedToday.filter((c) => c.daySummary.marked > 0);
    const unmarkedClasses = schedToday.filter((c) => c.daySummary.marked === 0);

    const presentToday = markedToday.reduce((s, c) => s + c.daySummary.present + c.daySummary.late, 0);
    const absentUnexcToday = markedToday.reduce((s, c) => s + c.daySummary.absentUnexcused, 0);
    const excusedToday = markedToday.reduce((s, c) => s + c.daySummary.excused, 0);
    const absentTotalToday = absentUnexcToday + excusedToday;
    const schedStudentsMarked = markedToday.reduce((s, c) => s + c.daySummary.marked, 0);
    const attendanceRate = schedStudentsMarked > 0
      ? Number(((presentToday / schedStudentsMarked) * 100).toFixed(1))
      : 0.0;

    // Build issues list matching Python report logic
    const issues = [];
    for (const c of unmarkedClasses) {
      issues.push({
        severity: 'critical',
        tag: 'CHƯA ĐIỂM DANH',
        title: `${c.className} (${c.courseCode}): chưa chốt điểm danh LMS ngày ${dtInfo.short}`,
        detail: `Ca học ${c.daySummary.slot} · Phòng ${c.daySummary.room} · GV ${c.teacherName} · Sĩ số ${c.totalStudents} SV. Cần giảng viên cập nhật ngay lên LMS để chốt sĩ số ngày.`,
        owner: `Giảng viên & Điều phối Jaxtina (${c.region})`,
      });
    }

    const highAbsClasses = markedToday
      .filter((c) => (c.daySummary.absenceRate || 0) >= 20.0)
      .sort((a, b) => (b.daySummary.absenceRate || 0) - (a.daySummary.absenceRate || 0));

    for (const c of highAbsClasses) {
      const ds = c.daySummary;
      issues.push({
        severity: ds.absenceRate >= 35.0 ? 'critical' : 'warning',
        tag: `VẮNG CAO ${ds.absenceRate.toFixed(1)}%`,
        title: `${c.className} (${c.courseCode}): vắng ${ds.absentTotal}/${c.totalStudents} SV (${ds.absentUnexcused} KP, ${ds.excused} CP)`,
        detail: `Ca ${ds.slot} · Phòng ${ds.room} · GV ${c.teacherName}. Tỷ lệ đi học đạt ${ds.attendanceRate.toFixed(1)}%; cần CVHT rà soát ngay nhóm SV vắng không phép.`,
        owner: `CVHT & QLĐT ${c.region}`,
      });
    }

    for (const c of markedToday) {
      const ds = c.daySummary;
      if (ds.unmarked > 0) {
        issues.push({
          severity: 'warning',
          tag: `THIẾU ${ds.unmarked} BẢN GHI`,
          title: `${c.className}: mới điểm danh ${ds.marked}/${c.totalStudents} SV trên LMS`,
          detail: `Còn ${ds.unmarked} sinh viên chưa có trạng thái điểm danh ngày ${dtInfo.short}. Cần giảng viên ${c.teacherName} bổ sung đầy đủ để khớp sĩ số.`,
          owner: 'Giảng viên & Điều phối Jaxtina',
        });
      }
    }

    const absentStudents = markedToday
      .flatMap((c) => c.absentStudents)
      .sort((a, b) => (a.code === 'A' ? 0 : 1) - (b.code === 'A' ? 0 : 1) || a.className.localeCompare(b.className) || a.fullName.localeCompare(b.fullName));

    const payload = {
      ok: true,
      reportDate: qDate,
      reportDateVn: dtInfo.label,
      reportDateDmy: dtInfo.dmy,
      reportDow: dtInfo.dow,
      fetchedAt: vnNow.fetchedAt,
      summary: {
        totalClasses,
        totalStudents,
        hnClassCount: hnClasses.length,
        hnStudentCount: hnClasses.reduce((s, c) => s + c.totalStudents, 0),
        hnSchedCount: hnClasses.filter((c) => c.daySummary.hasSchedule).length,
        hnUnmarkedCount: unmarkedClasses.filter((c) => c.region === 'Hà Nội').length,
        hcmClassCount: hcmClasses.length,
        hcmStudentCount: hcmClasses.reduce((s, c) => s + c.totalStudents, 0),
        hcmSchedCount: hcmClasses.filter((c) => c.daySummary.hasSchedule).length,
        hcmMarkedCount: markedToday.filter((c) => c.region === 'TP.HCM').length,
        scheduledToday: schedToday.length,
        markedToday: markedToday.length,
        unmarkedCount: unmarkedClasses.length,
        highAbsCount: highAbsClasses.length,
        presentToday,
        schedStudentsMarked,
        absentTotal: absentTotalToday,
        absentUnexcused: absentUnexcToday,
        excused: excusedToday,
        attendanceRate,
        issuesCount: issues.length,
        markedClassNames: markedToday.map((c) => c.className),
      },
      issues,
      classes: classes.map(({ absentStudents: _omit, ...rest }) => rest),
      absentStudents,
    };

    cache.set(qDate, { ts: Date.now(), payload });
    return res.status(200).json(payload);
  } catch (err) {
    return res.status(502).json({ ok: false, error: err.message });
  }
}
