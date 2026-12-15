/**
 * scripts/fetch_ks26_live.js
 * ==========================
 * SCRIPT DUY NHẤT để lấy dữ liệu KS26 từ LMS API và chuyển đổi sang chuẩn FE.
 * 
 * INPUT:  scratch/ks26_course_material_audit.json (danh sách courseClassId)
 * OUTPUT: data/processed/ks26_live_metrics.json   (Single Source of Truth cho dashboard)
 * 
 * Luồng:
 *   1. Đọc danh sách courseClassId từ audit config
 *   2. Gọi lms_course_class_statistics cho TỪNG courseClass
 *   3. Áp công thức FE chuẩn (lib/lms_fe_formulas.js) → tính CC%, BT%, EL%
 *   4. Xuất JSON chuẩn hóa → data/processed/ks26_live_metrics.json
 *   5. Dashboard đọc JSON này, KHÔNG tự gọi API hay tự tính
 * 
 * CÁCH CHẠY: node scripts/fetch_ks26_live.js
 * 
 * CẬP NHẬT: 02/10/2026 — v1.0
 */

'use strict';

const fs = require('fs');
const path = require('path');
const { calcAllMetrics, assignBadge } = require('../lib/lms_fe_formulas');

// ============================================
// CẤU HÌNH
// ============================================
const API_URL = 'https://lmsapi.rikkeiedu.com/v1/mcp/analytics';
const TOKEN = 'Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2YTU4NDBkZmNiODZhMGVkY2I5NTIyNTgiLCJjbGllbnRJZCI6ImxtcyIsImtpbmQiOiJwYXQiLCJ0dGwiOjc3NzYwMDAsImp0aSI6ImZjYjE0NzM0LTQ1NjYtNDBjMy04MWZlLWQyMWU5MWFkOGZiMCIsImlhdCI6MTc5MDI0NTI0MiwiZXhwIjoxNzk4MDIxMjQyfQ.VBs6NOEWPZuJzLwbXlJOwef88caOz_E4RRjZsz5hdZ8';

const AUDIT_FILE = path.resolve(__dirname, '../config/registry_seed.json');
const OUTPUT_FILE = path.resolve(__dirname, '../data/processed/ks26_live_metrics.json');

// Các môn cần theo dõi (Orientation, SSK101, SKL01, SSK102, SSK103 đã kết thúc)
const TRACKED_COURSES = ['IT108-K26', 'MAN101', 'ENG105-K26', 'JPN105-K26'];

// ============================================
// LMS API CALLER
// ============================================
async function callLmsApi(toolName, args = {}) {
    const res = await fetch(API_URL, {
        method: 'POST',
        headers: {
            'Authorization': TOKEN,
            'Content-Type': 'application/json',
            'Accept': 'application/json, text/event-stream'
        },
        body: JSON.stringify({
            jsonrpc: '2.0',
            id: Date.now(),
            method: 'tools/call',
            params: { name: toolName, arguments: args }
        })
    });

    const text = await res.text();
    const json = JSON.parse(text);
    if (json.result?.content?.[0]) {
        try {
            return JSON.parse(json.result.content[0].text);
        } catch {
            return json.result.content[0].text;
        }
    }
    return json;
}

// ============================================
// MAIN: FETCH & TRANSFORM
// ============================================
async function fetchAllKs26Metrics() {
    console.log('╔══════════════════════════════════════════════════════════╗');
    console.log('║  FETCH KS26 LIVE DATA → LMS FE FORMULAS → JSON CACHE  ║');
    console.log('╚══════════════════════════════════════════════════════════╝');
    console.log(`⏱  Thời gian bắt đầu: ${new Date().toISOString()}\n`);

    // 1. Đọc danh sách courseClassId
    if (!fs.existsSync(AUDIT_FILE)) {
        console.error(`❌ Không tìm thấy file: ${AUDIT_FILE}`);
        console.error('   Chạy scripts audit trước hoặc kiểm tra đường dẫn.');
        process.exit(1);
    }

    const audit = JSON.parse(fs.readFileSync(AUDIT_FILE, 'utf8'));
    const classes = audit.classes || [];
    console.log(`📋 Tổng số lớp: ${classes.length}`);

    // 2. Gọi API đồng thời cho tất cả courseClass
    const results = {
        generatedAt: new Date().toISOString(),
        totalClasses: classes.length,
        trackedCourses: TRACKED_COURSES,
        classes: {},       // { className: { courseCode: { metrics... } } }
        summary: [],       // flat array cho dễ render
        bySubject: {},     // { courseCode: [{ className, metrics... }] }
        errors: []
    };

    // Tạo danh sách tất cả API calls cần thực hiện
    const apiCalls = [];
    for (const cls of classes) {
        for (const c of cls.assignedCourses) {
            if (!TRACKED_COURSES.includes(c.courseCode)) continue;
            if (!c.courseClassId || c.courseClassId.length < 10) {
                results.errors.push({
                    class: cls.className,
                    course: c.courseCode,
                    error: `Invalid courseClassId: ${c.courseClassId}`
                });
                continue;
            }
            apiCalls.push({
                className: cls.className,
                classId: cls.classId,
                courseCode: c.courseCode,
                courseName: c.courseName,
                courseClassId: c.courseClassId,
                teacherName: c.teacherName || 'Chưa phân'
            });
        }
    }

    console.log(`🔗 Tổng API calls cần thực hiện: ${apiCalls.length}`);

    // 3. Batch fetch (5 đồng thời để tránh rate limit)
    const BATCH_SIZE = 5;
    const startTime = Date.now();

    for (let i = 0; i < apiCalls.length; i += BATCH_SIZE) {
        const batch = apiCalls.slice(i, i + BATCH_SIZE);
        const batchResults = await Promise.all(
            batch.map(async (call) => {
                try {
                    const stats = await callLmsApi('lms_course_class_statistics', {
                        courseClassId: call.courseClassId
                    });
                    return { call, stats, error: null };
                } catch (err) {
                    return { call, stats: null, error: err.message };
                }
            })
        );

        // 4. Áp công thức FE chuẩn cho từng kết quả
        for (const { call, stats, error } of batchResults) {
            if (error || !stats) {
                results.errors.push({
                    class: call.className,
                    course: call.courseCode,
                    error: error || 'Empty stats response'
                });
                continue;
            }

            const students = stats.students || [];
            const totalStudents = students.length;

            // ÁP CÔNG THỨC FE CHUẨN từ lib/lms_fe_formulas.js
            const metrics = calcAllMetrics(students);
            const badge = assignBadge(metrics);

            const entry = {
                className: call.className,
                courseCode: call.courseCode,
                courseName: call.courseName,
                courseClassId: call.courseClassId,
                teacherName: call.teacherName,
                totalStudents,
                // Chỉ số FE chuẩn hóa
                cc_percent: metrics.cc.percent,
                cc_count: metrics.cc.count,
                bt_percent: metrics.bt.percent,
                bt_count: metrics.bt.count,
                el_percent: metrics.el.percent,
                el_count: metrics.el.count,
                // Badge
                badge: badge.badge,
                badgeEmoji: badge.emoji,
                badgeClass: badge.className,
                // Trạng thái
                status: totalStudents === 0 ? 'Chưa vào môn' : 'Đang học'
            };

            // Ghi vào classes map
            if (!results.classes[call.className]) {
                results.classes[call.className] = {};
            }
            results.classes[call.className][call.courseCode] = entry;

            // Ghi vào summary flat
            results.summary.push(entry);

            // Ghi vào bySubject
            if (!results.bySubject[call.courseCode]) {
                results.bySubject[call.courseCode] = [];
            }
            results.bySubject[call.courseCode].push(entry);

            // Log
            const statusIcon = totalStudents === 0 ? '⏳' : badge.emoji;
            console.log(
                `  ${statusIcon} ${call.className} / ${call.courseCode} (${call.teacherName}): ` +
                `${totalStudents} SV | CC≥10%: ${metrics.cc.percent}% (${metrics.cc.count}) | ` +
                `BT: ${metrics.bt.percent}% (${metrics.bt.count}) | EL: ${metrics.el.percent}% (${metrics.el.count})`
            );
        }
    }

    const elapsed = ((Date.now() - startTime) / 1000).toFixed(2);

    // 5. Tính thống kê tổng hợp theo môn
    results.subjectSummary = {};
    for (const [courseCode, entries] of Object.entries(results.bySubject)) {
        const activeEntries = entries.filter(e => e.totalStudents > 0);
        if (activeEntries.length === 0) {
            results.subjectSummary[courseCode] = {
                courseName: entries[0]?.courseName || courseCode,
                totalClasses: entries.length,
                activeClasses: 0,
                avgCC: 0, avgBT: 0, avgEL: 0,
                hotspot: null
            };
            continue;
        }

        const avgCC = parseFloat((activeEntries.reduce((s, e) => s + e.cc_percent, 0) / activeEntries.length).toFixed(2));
        const avgBT = parseFloat((activeEntries.reduce((s, e) => s + e.bt_percent, 0) / activeEntries.length).toFixed(2));
        const avgEL = parseFloat((activeEntries.reduce((s, e) => s + e.el_percent, 0) / activeEntries.length).toFixed(2));

        // Tìm lớp điểm nóng (CC cao nhất)
        const hotspot = activeEntries.reduce((max, e) =>
            (e.cc_percent + e.el_percent) > (max.cc_percent + max.el_percent) ? e : max
        );

        results.subjectSummary[courseCode] = {
            courseName: activeEntries[0]?.courseName || courseCode,
            totalClasses: entries.length,
            activeClasses: activeEntries.length,
            avgCC, avgBT, avgEL,
            hotspot: {
                className: hotspot.className,
                cc: hotspot.cc_percent,
                bt: hotspot.bt_percent,
                el: hotspot.el_percent
            }
        };
    }

    // 6. Lưu file
    fs.mkdirSync(path.dirname(OUTPUT_FILE), { recursive: true });
    fs.writeFileSync(OUTPUT_FILE, JSON.stringify(results, null, 2), 'utf8');

    // 7. In tổng kết
    console.log('\n' + '═'.repeat(60));
    console.log('📊 TỔNG KẾT FETCH KS26 LIVE');
    console.log('═'.repeat(60));
    console.log(`⏱  Thời gian xử lý: ${elapsed}s`);
    console.log(`📦 Tổng courseClass đã quét: ${results.summary.length}`);
    console.log(`❌ Lỗi: ${results.errors.length}`);
    console.log(`💾 Đã lưu: ${OUTPUT_FILE}`);
    console.log('\n📈 Thống kê theo môn:');
    for (const [code, summary] of Object.entries(results.subjectSummary)) {
        const hs = summary.hotspot;
        console.log(
            `  • ${code} (${summary.courseName}): ${summary.activeClasses}/${summary.totalClasses} lớp | ` +
            `CC TB: ${summary.avgCC}% | BT TB: ${summary.avgBT}% | EL TB: ${summary.avgEL}%` +
            (hs ? ` | Điểm nóng: ${hs.className} (CC ${hs.cc}%)` : '')
        );
    }

    if (results.errors.length > 0) {
        console.log('\n⚠️  CÁC LỖI:');
        for (const err of results.errors) {
            console.log(`  ❌ ${err.class} / ${err.course}: ${err.error}`);
        }
    }

    console.log('\n✅ HOÀN THÀNH. Dashboard có thể đọc file JSON này để render động.');
    return results;
}

// ============================================
// RUN
// ============================================
fetchAllKs26Metrics().catch(err => {
    console.error('❌ FATAL ERROR:', err);
    process.exit(1);
});
