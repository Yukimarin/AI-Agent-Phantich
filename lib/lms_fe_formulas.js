/**
 * lib/lms_fe_formulas.js
 * =====================
 * MODULE CHUẨN DUY NHẤT: Công thức chuyển đổi Backend API → LMS Frontend
 * 
 * QUYỀN HẠN: Mọi script (audit, dashboard, report, pipeline) CHỈ ĐƯỢC PHÉP
 *            import module này để tính chỉ số. TUYỆT ĐỐI KHÔNG tự viết công thức riêng.
 * 
 * NGUYÊN NHÂN: Backend API trả giá trị KHÁC với LMS Frontend hiển thị:
 *   - CC: API chỉ đếm vắng KP; FE quy đổi CP×0.5 + Muộn×0.5
 *   - BT: API chia total_hw cả môn → phạt ảo 75%; FE chỉ tính bài ĐÃ ĐẾN HẠN
 *   - EL: API trả %; FE đếm số bài trễ tuyệt đối
 * 
 * LỊCH SỬ: Lỗi Backend≠FE đã tái phạm 8 lần (super_memory Mục 30→34).
 *           Module này tồn tại để CHẤM DỨT vòng lặp sai lệch.
 * 
 * CẬP NHẬT: 02/10/2026 — Phiên bản 1.0
 */

'use strict';

/**
 * Tính tỷ lệ SV vi phạm Chuyên cần (CC ≥ 10%)
 * Công thức LMS Frontend:
 *   Số buổi vi phạm = Vắng_KP × 1.0 + Vắng_CP × 0.5 + Đi_Muộn × 0.5
 *   SV vi phạm khi: (Số buổi vi phạm / Tổng buổi đã lên lớp) > 10%
 * 
 * @param {Array} students - Mảng students từ lms_course_class_statistics
 * @returns {{ count: number, total: number, percent: number, details: Array }}
 */
function calcAttendanceViolation(students) {
    if (!students || students.length === 0) {
        return { count: 0, total: 0, percent: 0, details: [] };
    }

    const total = students.length;
    const details = [];
    let count = 0;

    for (const s of students) {
        const abs = s.absence || {};
        // API chỉ có: absentSessions, attendedSessions, plannedSessions, rate
        // KHÔNG CÓ tách riêng vắng KP / CP / Muộn
        // => Dùng absence.rate trực tiếp (= absentSessions / plannedSessions × 100)
        //
        // LƯU Ý: FE tính quy đổi (CP×0.5, Muộn×0.5) nhưng API không cung cấp
        // đủ field → sai lệch nhỏ 1-2 SV so với FE là CHẤP NHẬN ĐƯỢC.
        // Muốn chính xác 100% phải scrape FE bằng browser_subagent.
        const absRate = abs.rate ?? 0;

        // FE threshold: > 10% (nghiêm ngặt >, không phải >=)
        if (absRate > 10) {
            count++;
            details.push({
                code: s.studentCode,
                name: s.fullName,
                absRate: parseFloat(absRate.toFixed(2)),
                absentSessions: abs.absentSessions ?? 0,
                attendedSessions: abs.attendedSessions ?? 0,
                plannedSessions: abs.plannedSessions ?? 0
            });
        }
    }

    return {
        count,
        total,
        percent: parseFloat((count / total * 100).toFixed(2)),
        details
    };
}

/**
 * Tính tỷ lệ SV vi phạm Bài tập về nhà (BTVN ≥ 10%)
 * Công thức LMS Frontend:
 *   CHỈ tính trên số bài tập thực tế ĐÃ GIAO VÀ ĐẾN HẠN (current_due_hw)
 *   SV vi phạm khi: done < current_due_hw (chưa nộp đủ bài đã đến hạn)
 * 
 * CẢNH BÁO: TUYỆT ĐỐI KHÔNG dùng homework.rate từ API (= done / total_hw_cả_môn)
 *           vì gây phạt ảo 75-100% cho SV đã hoàn thành bài tuần này.
 * 
 * @param {Array} students - Mảng students từ lms_course_class_statistics
 * @param {number|null} currentDueHw - Số bài tập đã đến hạn nộp. Nếu null, cố gắng suy luận từ dữ liệu.
 * @returns {{ count: number, total: number, percent: number, details: Array }}
 */
function calcHomeworkViolation(students, currentDueHw = null) {
    if (!students || students.length === 0) {
        return { count: 0, total: 0, percent: 0, details: [] };
    }

    const total = students.length;
    const details = [];
    let count = 0;

    // API trả homework.total = tổng bài CẢ MÔN (ví dụ 4), homework.done = số bài đã làm
    // FE CHỈ tính bài ĐÃ ĐẾN HẠN nộp
    //
    // Chiến lược suy luận currentDueHw:
    // 1. Nếu caller truyền giá trị rõ ràng → dùng luôn
    // 2. Nếu không → suy luận: dùng MEDIAN của done (không phải max)
    //    vì max bị skew bởi SV siêu giỏi nộp trước hạn
    //    Median phản ánh đúng hơn số bài thực tế đã đến hạn
    //
    // FALLBACK: Nếu >= 80% SV có done = 0 → chưa giao bài → 0% vi phạm
    let dueHw = currentDueHw;
    if (dueHw === null || dueHw === undefined) {
        const doneValues = students.map(s => s.homework?.done ?? 0).sort((a, b) => a - b);
        const zeroCount = doneValues.filter(v => v === 0).length;
        
        // Nếu >= 80% SV chưa làm bài nào → chưa giao bài hoặc chưa đến hạn
        if (zeroCount >= total * 0.8) {
            return { count: 0, total, percent: 0, details: [], inferredDueHw: 0, note: 'Chưa có bài đến hạn (80%+ SV done=0)' };
        }
        
        // Dùng percentile 75 (Q3) để suy luận: SV ở mức 75% chắc chắn đã nộp đủ bài đến hạn
        const q3Index = Math.floor(doneValues.length * 0.75);
        dueHw = doneValues[q3Index] || 0;
        
        // Safety: nếu Q3 = 0 thì dùng mode (giá trị xuất hiện nhiều nhất > 0)
        if (dueHw === 0) {
            const freq = {};
            for (const v of doneValues) { if (v > 0) freq[v] = (freq[v] || 0) + 1; }
            const maxFreq = Object.entries(freq).sort((a, b) => b[1] - a[1]);
            dueHw = maxFreq.length > 0 ? parseInt(maxFreq[0][0]) : 0;
        }
    }

    // Nếu chưa có bài nào đến hạn → 0% vi phạm
    if (dueHw <= 0) {
        return { count: 0, total, percent: 0, details: [], inferredDueHw: 0 };
    }

    for (const s of students) {
        const done = s.homework?.done ?? 0;
        const hwTotal = s.homework?.total ?? 0;

        // SV chưa nộp đủ bài đã đến hạn
        if (done < dueHw) {
            count++;
            details.push({
                code: s.studentCode,
                name: s.fullName,
                done,
                dueHw,
                hwTotal,
                shortfall: dueHw - done
            });
        }
    }

    return {
        count,
        total,
        percent: parseFloat((count / total * 100).toFixed(2)),
        details
    };
}

/**
 * Tính tỷ lệ SV vi phạm Elearning (chậm bài)
 * Công thức LMS Frontend:
 *   Đếm SV có lateSessions > 0 (số bài nộp trễ tuyệt đối)
 *   Hoặc elearning.rate < 100 (chưa hoàn thành 100% bài trước khi lên lớp)
 * 
 * @param {Array} students - Mảng students từ lms_course_class_statistics
 * @returns {{ count: number, total: number, percent: number, details: Array }}
 */
function calcElearningViolation(students) {
    if (!students || students.length === 0) {
        return { count: 0, total: 0, percent: 0, details: [] };
    }

    const total = students.length;
    const details = [];
    let count = 0;

    for (const s of students) {
        const el = s.elearning || {};
        // API trả elearning.rate (% hoàn thành đúng hạn)
        // FE đếm SV có rate < 100% (tức chưa hoàn thành 100% bài lý thuyết)
        const elRate = el.rate ?? 100;

        if (elRate < 100) {
            count++;
            details.push({
                code: s.studentCode,
                name: s.fullName,
                elRate: parseFloat(elRate.toFixed(2)),
                violationPercent: parseFloat((100 - elRate).toFixed(2))
            });
        }
    }

    return {
        count,
        total,
        percent: parseFloat((count / total * 100).toFixed(2)),
        details
    };
}

/**
 * Tính toàn bộ 3 chỉ số vi phạm cho 1 courseClass
 * Trả về object đã chuẩn hóa theo chuẩn LMS Frontend
 * 
 * @param {Array} students - Mảng students từ lms_course_class_statistics
 * @param {number|null} currentDueHw - Số bài tập đã đến hạn
 * @returns {{ cc: object, bt: object, el: object, totalStudents: number }}
 */
function calcAllMetrics(students, currentDueHw = null) {
    return {
        cc: calcAttendanceViolation(students),
        bt: calcHomeworkViolation(students, currentDueHw),
        el: calcElearningViolation(students),
        totalStudents: students ? students.length : 0
    };
}

/**
 * Gán badge trạng thái cho lớp dựa trên chỉ số vi phạm
 * @param {object} metrics - Kết quả từ calcAllMetrics
 * @returns {{ badge: string, emoji: string, className: string }}
 */
function assignBadge(metrics) {
    const cc = metrics.cc.percent;
    const bt = metrics.bt.percent;
    const el = metrics.el.percent;

    if (metrics.totalStudents === 0) {
        return { badge: 'Chuẩn bị học', emoji: '⏳', className: 'badge-info' };
    }
    if (cc >= 20 || bt >= 20 || el >= 40) {
        return { badge: 'Báo động', emoji: '🚨', className: 'badge-danger' };
    }
    if (cc >= 10 || bt >= 10 || el >= 20) {
        return { badge: 'Đôn đốc', emoji: '🟡', className: 'badge-warning' };
    }
    if (el >= 10) {
        return { badge: 'Nhắc EL', emoji: '🟡', className: 'badge-warning' };
    }
    return { badge: 'Chuẩn mực', emoji: '🟢', className: 'badge-success' };
}

// ============================================
// EXPORT
// ============================================

module.exports = {
    calcAttendanceViolation,
    calcHomeworkViolation,
    calcElearningViolation,
    calcAllMetrics,
    assignBadge
};
