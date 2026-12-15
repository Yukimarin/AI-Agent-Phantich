"""Builder sinh Dashboard HTML Thống kê chỉ số khóa K24 (PTIT x Rikkei Education).

Cập nhật theo chỉ đạo Lãnh đạo Đào tạo:
1. Bỏ toàn bộ text "Dữ Liệu Đối Soát Chốt Ngày 04/11/2026" (cả trên badge header và subtitle).
2. Phần I:
   - Sửa tiêu đề thành: "I. TỔNG QUAN & BIẾN ĐỘNG SỐ LƯỢNG SINH VIÊN K24".
   - Thống nhất con số Xuống khóa K25 là 81 xuyên suốt toàn bộ: Thẻ overview (81), diễn giải từng kỳ (Kỳ 1: 11, Kỳ 2: 23, Kỳ 3: 47 -> Tổng 81), biểu đồ thanh [11, 23, 47, 0] và footer biểu đồ (81).
   - Diễn giải so sánh 2 cơ sở rõ ràng, chính xác: Hà Nội duy trì 56.0% tốt hơn TP.HCM 51.8% (+4.2%), TP.HCM có tỷ lệ thôi học cao gấp đôi HN (13.3% vs 5.8%).
3. Phần II: Đánh giá tỷ lệ hoàn thành chương trình.
4. Phần III: Kế hoạch triển khai đào tạo & Lộ trình đầu ra K24 theo Figma Use Case của Giám đốc Đào tạo.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
from pmo.modules.k24_report_data import build_dataset


def build_k24_dashboard(output_path: str | None = None) -> str:
    if output_path is None:
        output_path = os.path.join(
            ROOT, 'output', '01_Bao_Cao_Su_Dung_Thuong_Xuyen', 'HTML_Dashboards', '09_Bao_Cao_Toan_Canh_Hoc_Vu_Va_Nang_Luc_K24.html'
        )
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    data = build_dataset()
    intake = data['intake']
    total_intake = sum(intake.values())
    overview = data['overview']
    active_students = data['active']
    active_count = len(active_students)
    course_pass = data['course_pass']

    down_k25_total = overview['Xuống khóa K25']['HN'] + overview['Xuống khóa K25']['HCM']
    leave_total = overview['Bảo lưu / Nghỉ có thời hạn']['HN'] + overview['Bảo lưu / Nghỉ có thời hạn']['HCM']
    drop_total = overview['Bỏ học / Đình chỉ']['HN'] + overview['Bỏ học / Đình chỉ']['HCM']

    json_payload = {
        'course_pass': course_pass,
    }
    json_str = json.dumps(json_payload, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Thống kê chỉ số khóa K24</title>
  <!-- Tailwind CSS CDN -->
  <script src="https://cdn.tailwindcss.com"></script>
  <!-- Chart.js CDN -->
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600&display=swap" rel="stylesheet">
  <style>
    body {{
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background-color: #f8fafc;
      color: #0f172a;
      font-size: 14px;
      line-height: 1.5;
    }}
    .font-mono {{ font-family: 'JetBrains Mono', monospace; }}
    .card-clean {{
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 0.875rem;
      box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.04);
    }}
  </style>
</head>
<body class="min-h-screen py-8 px-4 sm:px-6 lg:px-8">

  <div class="max-w-7xl mx-auto space-y-8">

    <!-- HEADER / BANNER -->
    <header class="card-clean p-6 sm:p-7 border-l-4 border-l-indigo-600 flex flex-col md:flex-row md:items-center justify-between gap-4">
      <div class="space-y-1.5">
        <div class="flex flex-wrap items-center gap-2">
          <span class="text-xs font-bold uppercase tracking-wider px-2.5 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-100">
            Học viện PTIT x Rikkei Education
          </span>
          <span class="text-xs font-semibold px-2.5 py-0.5 rounded bg-slate-100 text-slate-700">
            Hệ Thống Đào Tạo Kỹ Sư CNTT Khóa K24
          </span>
        </div>
        <h1 class="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
          Thống kê chỉ số khóa K24
        </h1>
      </div>
    </header>

    <!-- SECTION I: TỔNG QUAN & BIẾN ĐỘNG SỐ LƯỢNG SINH VIÊN K24 -->
    <section class="card-clean p-6 sm:p-7 space-y-6">
      <div class="border-b border-slate-200 pb-3">
        <h2 class="text-xl font-bold text-slate-900 tracking-tight">
          I. TỔNG QUAN & BIẾN ĐỘNG SỐ LƯỢNG SINH VIÊN K24
        </h2>
        <p class="text-xs text-slate-500 mt-0.5">
          Thống kê trên toàn bộ 342 sinh viên chính thức mã PTIT-K2.
        </p>
      </div>

      <!-- 5 Thẻ Số Liệu Cốt Lõi -->
      <div class="grid grid-cols-2 md:grid-cols-5 gap-3.5">
        <div class="p-3.5 rounded-xl border border-slate-200 bg-slate-50/70">
          <div class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Tổng Tuyển Sinh</div>
          <div class="text-2xl font-extrabold text-slate-900 mt-0.5 font-mono">{total_intake}</div>
          <div class="text-[11px] text-slate-600 mt-0.5">HN: {intake['HN']} | HCM: {intake['HCM']}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">100% học viên duyệt gốc</div>
        </div>

        <div class="p-3.5 rounded-xl border border-emerald-200 bg-emerald-50/50">
          <div class="text-[11px] font-semibold text-emerald-800 uppercase tracking-wider">Thực Học K24 Hiện Tại</div>
          <div class="text-2xl font-extrabold text-emerald-700 mt-0.5 font-mono">{active_count}</div>
          <div class="text-[11px] text-emerald-800 mt-0.5">HN: {overview['Thực học K24']['HN']} | HCM: {overview['Thực học K24']['HCM']}</div>
          <div class="text-[10px] text-emerald-700 font-semibold mt-0.5">Tỷ lệ duy trì: {round(active_count/total_intake*100, 1)}%</div>
        </div>

        <div class="p-3.5 rounded-xl border border-amber-200 bg-amber-50/50">
          <div class="text-[11px] font-semibold text-amber-800 uppercase tracking-wider">Xuống Khóa K25</div>
          <div class="text-2xl font-extrabold text-amber-700 mt-0.5 font-mono">{down_k25_total}</div>
          <div class="text-[11px] text-amber-800 mt-0.5">HN: {overview['Xuống khóa K25']['HN']} | HCM: {overview['Xuống khóa K25']['HCM']}</div>
          <div class="text-[10px] text-amber-700 font-medium mt-0.5">Tỷ lệ: {round(down_k25_total/total_intake*100, 1)}%</div>
        </div>

        <div class="p-3.5 rounded-xl border border-purple-200 bg-purple-50/50">
          <div class="text-[11px] font-semibold text-purple-800 uppercase tracking-wider">Bảo Lưu / Nghỉ</div>
          <div class="text-2xl font-extrabold text-purple-700 mt-0.5 font-mono">{leave_total}</div>
          <div class="text-[11px] text-purple-800 mt-0.5">HN: {overview['Bảo lưu / Nghỉ có thời hạn']['HN']} | HCM: {overview['Bảo lưu / Nghỉ có thời hạn']['HCM']}</div>
          <div class="text-[10px] text-purple-700 font-medium mt-0.5">Tỷ lệ: {round(leave_total/total_intake*100, 1)}%</div>
        </div>

        <div class="p-3.5 rounded-xl border border-rose-200 bg-rose-50/50">
          <div class="text-[11px] font-semibold text-rose-800 uppercase tracking-wider">Bỏ Học / Đình Chỉ</div>
          <div class="text-2xl font-extrabold text-rose-700 mt-0.5 font-mono">{drop_total}</div>
          <div class="text-[11px] text-rose-800 mt-0.5">HN: {overview['Bỏ học / Đình chỉ']['HN']} | HCM: {overview['Bỏ học / Đình chỉ']['HCM']}</div>
          <div class="text-[10px] text-rose-700 font-medium mt-0.5">Tỷ lệ: {round(drop_total/total_intake*100, 1)}%</div>
        </div>
      </div>

      <!-- Phân Tích Diễn Giải & Biểu Đồ (UI Cân Đối Khớp Hoàn Hảo, Không Khoảng Trắng Thừa) -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
        
        <!-- Cột Trái: Nhận Định Ngắn Gọn -->
        <div class="lg:col-span-7 flex flex-col justify-between p-5 rounded-xl border border-slate-200 bg-white">
          <div>
            <h4 class="font-bold text-slate-900 text-sm border-b border-slate-100 pb-2">
              Nhận định biến động qua 4 học kỳ:
            </h4>

            <div class="space-y-2.5 text-xs pt-2.5">
              <!-- Kỳ 1 -->
              <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-100 space-y-0.5">
                <div class="font-bold text-slate-900 text-xs flex items-center gap-1.5">
                  <span class="w-2 h-2 rounded-full bg-indigo-600"></span> Kỳ 1:
                </div>
                <div class="text-slate-700 pl-3.5">
                  <strong>Thống kê:</strong> Giảm 43 SV (21 bảo lưu, 11 thôi học, 11 xuống khóa K25).
                </div>
                <div class="text-slate-600 pl-3.5">
                  <strong>Nhận định:</strong> Sàng lọc đầu vào; sinh viên gặp trở ngại với Lập trình C và Web cơ bản.
                </div>
              </div>

              <!-- Kỳ 2 -->
              <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-100 space-y-0.5">
                <div class="font-bold text-slate-900 text-xs flex items-center gap-1.5">
                  <span class="w-2 h-2 rounded-full bg-blue-600"></span> Kỳ 2:
                </div>
                <div class="text-slate-700 pl-3.5">
                  <strong>Thống kê:</strong> Giảm 36 SV (23 xuống khóa K25, 6 bảo lưu, 7 thôi học).
                </div>
                <div class="text-slate-600 pl-3.5">
                  <strong>Nhận định:</strong> Bắt đầu phân hóa học lực khi tiếp cận môn CSDL quan hệ (SQL) và OOP.
                </div>
              </div>

              <!-- Kỳ 3 -->
              <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-100 space-y-0.5">
                <div class="font-bold text-slate-900 text-xs flex items-center gap-1.5">
                  <span class="w-2 h-2 rounded-full bg-amber-600"></span> Kỳ 3:
                </div>
                <div class="text-slate-700 pl-3.5">
                  <strong>Thống kê:</strong> Giảm 63 SV (47 xuống khóa K25, 9 bảo lưu, 7 thôi học).
                </div>
                <div class="text-slate-600 pl-3.5">
                  <strong>Nhận định:</strong> Biến động lớn nhất; khối lượng đồ án chuyên ngành (ReactJS + Java API) tăng cao.
                </div>
              </div>

              <!-- Kỳ 4 -->
              <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-100 space-y-0.5">
                <div class="font-bold text-slate-900 text-xs flex items-center gap-1.5">
                  <span class="w-2 h-2 rounded-full bg-emerald-600"></span> Kỳ 4:
                </div>
                <div class="text-slate-700 pl-3.5">
                  <strong>Thống kê:</strong> Giảm 4 SV (3 bảo lưu, 1 thôi học; không có trường hợp xuống khóa).
                </div>
                <div class="text-slate-600 pl-3.5">
                  <strong>Nhận định:</strong> Sĩ số thực học ổn định tại mốc 188 SV, tập trung hoàn thiện học phần xét đi OJT.
                </div>
              </div>

              <!-- So sánh 2 cơ sở -->
              <div class="p-2.5 rounded-lg bg-indigo-50/40 border border-indigo-100 space-y-0.5">
                <div class="font-bold text-indigo-950 text-xs flex items-center gap-1.5">
                  <span class="w-2 h-2 rounded-full bg-purple-600"></span> So sánh 2 cơ sở (Hà Nội vs TP.HCM):
                </div>
                <div class="text-slate-700 pl-3.5">
                  <strong>Thống kê:</strong> HN duy trì 145/259 SV (56.0%); TP.HCM duy trì 43/83 SV (51.8%). Tỷ lệ thôi học/đình chỉ tại TP.HCM là 13.3% (11 SV), cao hơn gấp đôi so với Hà Nội là 5.8% (15 SV).
                </div>
                <div class="text-slate-600 pl-3.5">
                  <strong>Nhận định:</strong> Hà Nội có tỷ lệ duy trì học tập tốt hơn TP.HCM (+4.2%). Cơ sở TP.HCM cần tăng cường biện pháp hỗ trợ và siết chặt kỷ luật do tỷ lệ thôi học dứt điểm cao gấp đôi Hà Nội.
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Cột Phải: Biểu Đồ Thanh (Khớp Chiều Cao, Không Khoảng Trắng) -->
        <div class="lg:col-span-5 flex flex-col justify-between p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div class="flex items-center justify-between border-b border-slate-100 pb-2 mb-2">
            <span class="text-xs font-bold text-slate-900 uppercase tracking-wide">
              Biến Động Sĩ Số Rời Khóa Qua 4 Học Kỳ
            </span>
            <span class="text-[11px] text-slate-500 font-mono">Đơn vị: SV</span>
          </div>

          <div class="flex-1 w-full min-h-[260px] relative">
            <canvas id="chartLeave"></canvas>
          </div>

          <div class="mt-3 pt-2.5 border-t border-slate-100 grid grid-cols-3 gap-2 text-center text-[11px]">
            <div class="p-1.5 rounded bg-amber-50 text-amber-800 font-medium">
              Xuống khóa: <strong class="font-mono text-amber-900">{down_k25_total}</strong>
            </div>
            <div class="p-1.5 rounded bg-purple-50 text-purple-800 font-medium">
              Bảo lưu: <strong class="font-mono text-purple-900">{leave_total}</strong>
            </div>
            <div class="p-1.5 rounded bg-rose-50 text-rose-800 font-medium">
              Bỏ học: <strong class="font-mono text-rose-900">{drop_total}</strong>
            </div>
          </div>
        </div>

      </div>
    </section>

    <!-- SECTION II: ĐÁNH GIÁ TỶ LỆ HOÀN THÀNH CHƯƠNG TRÌNH -->
    <section class="card-clean p-6 sm:p-7 space-y-6">
      <div class="border-b border-slate-200 pb-3">
        <h2 class="text-xl font-bold text-slate-900 tracking-tight">
          II. ĐÁNH GIÁ TỶ LỆ HOÀN THÀNH CHƯƠNG TRÌNH
        </h2>
        <p class="text-xs text-slate-500 mt-0.5">
          Phân loại theo số lượng môn nợ thực tế để xác định độ sẵn sàng tiếp nhận tại doanh nghiệp.
        </p>
      </div>

      <!-- 4 Nhóm Nợ Môn -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div class="p-3.5 rounded-xl border border-emerald-200 bg-emerald-50/40 space-y-1">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-emerald-800 uppercase">Hoàn thành 100%</span>
            <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-200 text-emerald-900">0 môn nợ</span>
          </div>
          <div class="text-2xl font-extrabold text-emerald-700 font-mono">47 <span class="text-xs text-emerald-800 font-normal">SV (25.0%)</span></div>
          <div class="text-xs text-slate-600">HN: 37 SV (25.5%) | HCM: 10 SV (23.3%)</div>
        </div>

        <div class="p-3.5 rounded-xl border border-blue-200 bg-blue-50/40 space-y-1">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-blue-800 uppercase">Hoàn thành 80 – 90%</span>
            <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-blue-200 text-blue-900">Nợ 1–2 môn</span>
          </div>
          <div class="text-2xl font-extrabold text-blue-700 font-mono">81 <span class="text-xs text-blue-800 font-normal">SV (43.1%)</span></div>
          <div class="text-xs text-slate-600">HN: 57 SV (39.3%) | HCM: 24 SV (55.8%)</div>
        </div>

        <div class="p-3.5 rounded-xl border border-amber-200 bg-amber-50/40 space-y-1">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-amber-800 uppercase">Hoàn thành 60 – 80%</span>
            <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-200 text-amber-900">Nợ 3–4 môn</span>
          </div>
          <div class="text-2xl font-extrabold text-amber-700 font-mono">41 <span class="text-xs text-amber-800 font-normal">SV (21.8%)</span></div>
          <div class="text-xs text-slate-600">HN: 33 SV (22.8%) | HCM: 8 SV (18.6%)</div>
        </div>

        <div class="p-3.5 rounded-xl border border-rose-200 bg-rose-50/40 space-y-1">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-rose-800 uppercase">Hoàn thành &lt; 60%</span>
            <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-200 text-rose-900">Nợ &ge; 5 môn</span>
          </div>
          <div class="text-2xl font-extrabold text-rose-700 font-mono">19 <span class="text-xs text-rose-800 font-normal">SV (10.1%)</span></div>
          <div class="text-xs text-slate-600">HN: 18 SV (12.4%) | HCM: 1 SV (2.3%)</div>
        </div>
      </div>

      <!-- Biểu đồ Hoàn thành & Trượt theo môn -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
        <div class="lg:col-span-5 flex flex-col justify-between p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div class="text-xs font-bold text-slate-900 uppercase tracking-wide border-b border-slate-100 pb-2 mb-2">
            Tỷ Lệ Hoàn Thành Chương Trình (188 SV)
          </div>
          <div class="flex-1 w-full min-h-[240px] relative">
            <canvas id="chartCompletion"></canvas>
          </div>
        </div>
        <div class="lg:col-span-7 flex flex-col justify-between p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div class="flex items-center justify-between border-b border-slate-100 pb-2 mb-2">
            <span class="text-xs font-bold text-slate-900 uppercase tracking-wide">Tỷ Lệ Đạt / Nợ Theo Từng Học Phần</span>
            <span class="text-[11px] text-indigo-700 font-semibold bg-indigo-50 px-2 py-0.5 rounded border border-indigo-100">
              Tính trên 188 SV thực học
            </span>
          </div>
          <div class="flex-1 w-full min-h-[240px] relative">
            <canvas id="chartCoursePass"></canvas>
          </div>
        </div>
      </div>
    </section>

    <!-- SECTION III: LỘ TRÌNH TRIỂN KHAI ĐÀO TẠO K24 THEO FIGMA USE CASE -->
    <section class="card-clean p-6 sm:p-7 space-y-6">
      <div class="border-b border-slate-200 pb-3 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 class="text-xl font-bold text-slate-900 tracking-tight">
            III. KẾ HOẠCH TRIỂN KHAI ĐÀO TẠO & LỘ TRÌNH ĐẦU RA K24 (2026 – 2027)
          </h2>
          <p class="text-xs text-slate-500 mt-0.5">
            Căn cứ theo bản vẽ mô hình triển khai đào tạo và use case của Giám đốc Đào tạo.
          </p>
        </div>
      </div>

      <!-- SƠ ĐỒ 3 GIAI ĐOẠN ĐỐI CHIẾU CHUẨN XÁC VỚI FIGMA -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-5 items-stretch">
        
        <!-- GIAI ĐOẠN 1 -->
        <div class="rounded-xl border border-indigo-200 bg-indigo-50/20 p-5 space-y-3 flex flex-col justify-between">
          <div class="space-y-3">
            <div class="flex items-center justify-between">
              <span class="text-xs font-bold uppercase tracking-wider px-2.5 py-0.5 rounded bg-indigo-100 text-indigo-800">
                Giai đoạn 1 (1 Tháng)
              </span>
              <span class="text-xs font-semibold text-slate-500">26/10/2026 – 20/11/2026</span>
            </div>
            
            <h4 class="font-bold text-slate-900 text-base">Nhu Cầu & Năng Lực</h4>

            <div class="space-y-2.5 text-xs">
              <!-- 1. Khảo sát nhu cầu -->
              <div class="p-3 bg-white rounded-lg border border-indigo-100 shadow-2xs space-y-1">
                <div class="font-bold text-indigo-950 flex items-center gap-1.5">
                  <span class="text-indigo-600 font-mono font-bold">1.</span> Khảo Sát Nhu Cầu Tuyển Dụng
                </div>
                <ul class="text-slate-600 text-[11px] list-disc pl-4 space-y-0.5">
                  <li>Khảo sát nhu cầu tuyển dụng IT từ Ban đối ngoại Rikkei Education</li>
                  <li>Khảo sát từ các nền tảng IT (ITViec, TopCV, VietnamWorks)</li>
                  <li>Khảo sát trực tiếp từ nhân sự các đơn vị IT</li>
                </ul>
              </div>

              <!-- 2. Vị trí & 4 hướng đào tạo -->
              <div class="p-3 bg-white rounded-lg border border-indigo-100 shadow-2xs space-y-1">
                <div class="font-bold text-indigo-950 flex items-center gap-1.5">
                  <span class="text-indigo-600 font-mono font-bold">2.</span> Vị Trí & Yêu Cầu Tuyển Dụng (4 Hướng)
                </div>
                <div class="grid grid-cols-1 gap-1 text-[11px] text-slate-700 pt-0.5">
                  <div class="font-medium text-indigo-900">• Full-stack / Backend / Frontend Developer</div>
                  <div class="font-medium text-blue-900">• DevOps / Cloud / System & Network Engineer</div>
                  <div class="font-medium text-emerald-900">• AI Builder (AI-first Product Engineer / Automation)</div>
                  <div class="font-medium text-purple-900">• AI Application Developer (GenAI / LLM)</div>
                </div>
              </div>

              <!-- 3 & 4. Năng lực SV -->
              <div class="p-3 bg-white rounded-lg border border-indigo-100 shadow-2xs space-y-0.5 text-[11px]">
                <div class="font-bold text-indigo-950">3. Đánh giá năng lực tổng thể sinh viên</div>
                <div class="font-bold text-indigo-950">4. Hình thành hồ sơ năng lực theo các vị trí công việc đã khảo sát</div>
              </div>
            </div>
          </div>

          <div class="p-2.5 rounded-lg bg-indigo-100/70 border border-indigo-200 text-center text-xs font-bold text-indigo-900">
            &rarr; Đầu ra: Hồ sơ năng lực & Phân luồng vị trí
          </div>
        </div>

        <!-- GIAI ĐOẠN 2 -->
        <div class="rounded-xl border border-blue-200 bg-blue-50/20 p-5 space-y-3 flex flex-col justify-between">
          <div class="space-y-3">
            <div class="flex items-center justify-between">
              <span class="text-xs font-bold uppercase tracking-wider px-2.5 py-0.5 rounded bg-blue-100 text-blue-800">
                Giai đoạn 2 (3 Tháng)
              </span>
              <span class="text-xs font-semibold text-slate-500">23/11/2026 – 28/02/2027</span>
            </div>
            
            <h4 class="font-bold text-slate-900 text-base">Đào Tạo Chuyên Sâu & Thực Tập Theo Vị Trí</h4>

            <div class="space-y-2.5 text-xs">
              <!-- 1. Đào tạo chuyên sâu -->
              <div class="p-3 bg-white rounded-lg border border-blue-100 shadow-2xs space-y-1.5">
                <div class="font-bold text-blue-950 flex items-center justify-between">
                  <span>1. Đào Tạo Chuyên Sâu (2 Tháng)</span>
                  <span class="text-[10px] text-blue-700 font-mono">23/11/2026 – 22/01/2027</span>
                </div>
                <div class="space-y-1.5 pt-0.5">
                  <div class="p-2 rounded bg-blue-50/60 border border-blue-100 text-[11px]">
                    <strong class="text-blue-900">Fullstack / Backend:</strong><br>
                    Học môn <span class="font-bold text-indigo-700">AI Agent Development</span>
                  </div>
                  <div class="p-2 rounded bg-amber-50/60 border border-amber-100 text-[11px]">
                    <strong class="text-amber-900">Cloud / DevOps:</strong><br>
                    Học môn <span class="font-bold text-amber-700">DevOps Advanced</span>
                  </div>
                </div>
                <div class="text-[11px] text-slate-500 italic pt-0.5">
                  * Lưu ý: Lịch học có 2 tuần nghỉ Tết Nguyên Đán.
                </div>
              </div>

              <!-- 2. Thực tập theo vị trí -->
              <div class="p-3 bg-white rounded-lg border border-blue-100 shadow-2xs space-y-1">
                <div class="font-bold text-blue-950 flex items-center justify-between">
                  <span>2. Thực Tập Theo Vị Trí (1 Tháng)</span>
                  <span class="text-[10px] text-blue-700 font-mono">23/01/2027 – 28/02/2027</span>
                </div>
                <p class="text-slate-600 text-[11px] leading-relaxed">
                  Làm đồ án thực tế mô phỏng theo từng vị trí công việc đã được đào tạo chuyên sâu.
                </p>
              </div>
            </div>
          </div>

          <div class="p-2.5 rounded-lg bg-blue-100/70 border border-blue-200 text-center text-xs font-bold text-blue-900">
            &rarr; Đầu ra: Hoàn thành đồ án thực tế theo vị trí
          </div>
        </div>

        <!-- GIAI ĐOẠN 3 -->
        <div class="rounded-xl border border-emerald-200 bg-emerald-50/20 p-5 space-y-3 flex flex-col justify-between">
          <div class="space-y-3">
            <div class="flex items-center justify-between">
              <span class="text-xs font-bold uppercase tracking-wider px-2.5 py-0.5 rounded bg-emerald-100 text-emerald-800">
                Giai đoạn 3 (3 Tháng)
              </span>
              <span class="text-xs font-semibold text-slate-500">01/03/2027 – 30/06/2027</span>
            </div>
            
            <h4 class="font-bold text-slate-900 text-base">Thực Tập Doanh Nghiệp & Việc Làm</h4>

            <div class="space-y-2.5 text-xs">
              <div class="p-3 bg-white rounded-lg border border-emerald-100 shadow-2xs space-y-2">
                <div class="font-bold text-emerald-950">5 Hoạt Động Trọng Tâm:</div>
                <ul class="space-y-1.5 text-[11px] text-slate-700 list-decimal pl-4">
                  <li>
                    <strong>Mock Interview:</strong> Luyện phỏng vấn chuyên sâu cùng RikkeiSoft.
                  </li>
                  <li>
                    <strong>Thực tập doanh nghiệp:</strong> Thực tập trực tiếp tại <span class="font-bold text-emerald-800">TrainXLabs</span> và các công ty đối tác (IOC).
                  </li>
                  <li>
                    <strong>Đào tạo bổ sung:</strong> Hỗ trợ bổ sung kiến thức và kỹ năng nếu cần.
                  </li>
                  <li>
                    <strong>Tốt nghiệp chương trình:</strong> Nghiệm thu kết quả học tập và thực tập.
                  </li>
                  <li>
                    <strong>Ứng tuyển & Tuyển dụng:</strong> Bàn giao sinh viên nhận việc chính thức.
                  </li>
                </ul>
              </div>
            </div>
          </div>

          <div class="p-2.5 rounded-lg bg-emerald-100/70 border border-emerald-200 text-center text-xs font-bold text-emerald-900">
            &rarr; Đầu ra: Tốt Nghiệp & Nhận Offer Doanh Nghiệp
          </div>
        </div>

      </div>
    </section>

  </div>

  <footer class="mt-12 py-6 text-center text-xs text-slate-500 border-t border-slate-200">
    PMO Data Hub • Báo cáo đối soát học vụ Khóa K24 hệ PTIT x Rikkei Education
  </footer>

  <!-- JAVASCRIPT LOGIC -->
  <script>
    const DATA = {json_str};

    window.addEventListener('DOMContentLoaded', () => {{
      initCharts();
    }});

    function initCharts() {{
      // 1. Chart Leave by Ky
      new Chart(document.getElementById('chartLeave').getContext('2d'), {{
        type: 'bar',
        data: {{
          labels: ['Kỳ 1', 'Kỳ 2', 'Kỳ 3', 'Kỳ 4'],
          datasets: [
            {{
              label: 'Xuống khóa K25',
              data: [11, 23, 47, 0],
              backgroundColor: '#f59e0b',
              borderRadius: 4
            }},
            {{
              label: 'Bảo lưu / Nghỉ',
              data: [21, 6, 9, 3],
              backgroundColor: '#8b5cf6',
              borderRadius: 4
            }},
            {{
              label: 'Bỏ học / Đình chỉ',
              data: [11, 7, 7, 1],
              backgroundColor: '#f43f5e',
              borderRadius: 4
            }}
          ]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          plugins: {{
            legend: {{ position: 'top', labels: {{ boxWidth: 10, font: {{ size: 11 }} }} }}
          }},
          scales: {{
            x: {{ stacked: true, grid: {{ display: false }} }},
            y: {{ stacked: true, grid: {{ color: '#f1f5f9' }} }}
          }}
        }}
      }});

      // 2. Chart Completion
      new Chart(document.getElementById('chartCompletion').getContext('2d'), {{
        type: 'doughnut',
        data: {{
          labels: [
            'Hoàn thành 100% (47 SV - 25.0%)',
            'Hoàn thành 80–90% (81 SV - 43.1%)',
            'Hoàn thành 60–80% (41 SV - 21.8%)',
            'Hoàn thành < 60% (19 SV - 10.1%)'
          ],
          datasets: [{{
            data: [47, 81, 41, 19],
            backgroundColor: ['#10b981', '#3b82f6', '#f59e0b', '#ef4444'],
            borderWidth: 2,
            borderColor: '#ffffff'
          }}]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          plugins: {{
            legend: {{ position: 'bottom', labels: {{ boxWidth: 10, font: {{ size: 10 }} }} }}
          }}
        }}
      }});

      // 3. Chart Course Pass
      const cp = DATA.course_pass;
      new Chart(document.getElementById('chartCoursePass').getContext('2d'), {{
        type: 'bar',
        data: {{
          labels: cp.map(c => c.key),
          datasets: [
            {{
              label: 'Đã qua môn',
              data: cp.map(c => c.passed),
              backgroundColor: '#10b981',
              borderRadius: 3
            }},
            {{
              label: 'Chưa qua / Nợ',
              data: cp.map(c => c.not_passed),
              backgroundColor: '#ef4444',
              borderRadius: 3
            }}
          ]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          plugins: {{
            legend: {{ position: 'top', labels: {{ boxWidth: 10, font: {{ size: 10 }} }} }},
            tooltip: {{
              callbacks: {{
                title: items => {{
                  const i = items[0].dataIndex;
                  return `${{cp[i].key}} – ${{cp[i].name}}`;
                }}
              }}
            }}
          }},
          scales: {{
            x: {{ stacked: true, grid: {{ display: false }} }},
            y: {{ stacked: true, grid: {{ color: '#f1f5f9' }} }}
          }}
        }}
      }});

    }}
  </script>
</body>
</html>
"""

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f"Build Dashboard HTML thành công: {output_path} ({len(html):,} bytes)")
    return output_path


if __name__ == '__main__':
    build_k24_dashboard()
