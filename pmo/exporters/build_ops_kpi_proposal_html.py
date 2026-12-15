"""Xuất Đề án HTML trực quan trình TGĐ Nguyễn Viết Lâm & Phòng Nhân sự (áp dụng 01/01/2027).

Output:
  output/02_Thong_Ke_Dot_Xuat_Theo_Task/De_An_KPI_Va_Co_Cau_Luong_Phong_Van_Hanh_2027.html
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_HTML = (
    ROOT
    / "output"
    / "02_Thong_Ke_Dot_Xuat_Theo_Task"
    / "De_An_KPI_Va_Co_Cau_Luong_Phong_Van_Hanh_2027.html"
)

HTML_CONTENT = r"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Đề án KPI & Cơ cấu Lương Phòng Vận hành – QLĐT (2027) | Rikkei Education</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
  :root {
    --red-dark: #991B1B;
    --red-main: #B91C1C;
    --red-soft: #FEF2F2;
    --red-border: #FECACA;
    --ink: #0F172A;
    --ink-2: #334155;
    --muted: #64748B;
    --bg: #F8FAFC;
    --card: #FFFFFF;
    --line: #E2E8F0;
    --green: #15803D;
    --green-soft: #DCFCE7;
    --amber: #B45309;
    --amber-soft: #FEF3C7;
    --blue: #1D4ED8;
    --blue-soft: #DBEAFE;
  }
  * { box-sizing: border-box; }
  html, body {
    margin: 0; padding: 0;
    font-family: 'Be Vietnam Pro', -apple-system, BlinkMacSystemFont, sans-serif;
    background: var(--bg); color: var(--ink);
    line-height: 1.55; overflow-x: hidden;
  }
  .topbar {
    background: linear-gradient(135deg, #7F1D1D 0%, #B91C1C 100%);
    color: #fff; padding: 24px 28px 20px;
    border-bottom: 4px solid #450A0A;
  }
  .topbar-inner { max-width: 1240px; margin: 0 auto; }
  .brand-row {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    margin-bottom: 10px;
  }
  .brand-badge {
    display: inline-flex; align-items: center; gap: 8px;
    background: rgba(255,255,255,0.14); padding: 5px 12px; border-radius: 999px;
    font-size: 12px; font-weight: 600; letter-spacing: 0.3px;
  }
  .topbar h1 { margin: 0 0 6px; font-size: 24px; font-weight: 800; letter-spacing: -0.3px; }
  .topbar p { margin: 0; font-size: 13.5px; color: rgba(255,255,255,0.9); }

  .tabs-wrap {
    background: #fff; border-bottom: 1px solid var(--line);
    position: sticky; top: 0; z-index: 30;
  }
  .tabs {
    max-width: 1240px; margin: 0 auto; padding: 0 28px;
    display: flex; flex-wrap: wrap; gap: 4px;
  }
  .tab-btn {
    border: none; background: transparent; cursor: pointer;
    padding: 13px 16px; font-family: inherit; font-size: 13.5px; font-weight: 600;
    color: var(--muted); border-bottom: 3px solid transparent;
    transition: all 0.15s ease;
  }
  .tab-btn:hover { color: var(--red-main); }
  .tab-btn.active { color: var(--red-dark); border-bottom-color: var(--red-main); }

  .container { max-width: 1240px; margin: 24px auto 48px; padding: 0 28px; }
  .panel { display: none; }
  .panel.active { display: block; }

  .kpi-grid {
    display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px;
    margin-bottom: 20px;
  }
  @media (max-width: 960px) { .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @media (max-width: 560px) { .kpi-grid { grid-template-columns: 1fr; } }
  .kpi-card {
    background: var(--card); border: 1px solid var(--line); border-radius: 12px;
    padding: 16px 18px; box-shadow: 0 1px 2px rgba(15,23,42,0.04);
  }
  .kpi-label { font-size: 12px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.4px; }
  .kpi-val { font-size: 26px; font-weight: 800; color: var(--ink); margin: 4px 0; }
  .kpi-val.red { color: var(--red-main); }
  .kpi-val.green { color: var(--green); }
  .kpi-sub { font-size: 12.5px; color: var(--ink-2); }

  .card {
    background: var(--card); border: 1px solid var(--line); border-radius: 12px;
    padding: 20px 22px; margin-bottom: 18px;
    box-shadow: 0 1px 3px rgba(15,23,42,0.04);
  }
  .card h2 {
    margin: 0 0 12px; font-size: 16.5px; font-weight: 700; color: var(--red-dark);
    display: flex; align-items: center; gap: 8px;
  }
  .card h3 { margin: 16px 0 8px; font-size: 14.5px; font-weight: 700; color: var(--ink); }
  .two-col { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
  @media (max-width: 900px) { .two-col { grid-template-columns: 1fr; } }

  .pillar {
    border: 1px solid var(--line); border-left: 4px solid var(--red-main);
    border-radius: 10px; padding: 14px 16px; background: #FFFDFD;
  }
  .pillar.blue { border-left-color: var(--blue); background: #F8FAFF; }
  .pillar-title { font-size: 14.5px; font-weight: 700; color: var(--ink); margin-bottom: 6px; }
  .pillar p { margin: 0; font-size: 13px; color: var(--ink-2); }

  table { width: 100%; border-collapse: collapse; font-size: 12.8px; table-layout: fixed; }
  th, td {
    border: 1px solid var(--line); padding: 8px 10px; vertical-align: middle;
    word-wrap: break-word; overflow-wrap: break-word;
  }
  th { background: #1E293B; color: #fff; font-weight: 600; text-align: left; }
  th.red-th { background: var(--red-main); }
  th.num, td.num { text-align: right; font-variant-numeric: tabular-nums; }
  th.ctr, td.ctr { text-align: center; }
  tbody tr:nth-child(even) { background: #F8FAFC; }
  tr.tot-row td { background: var(--red-soft) !important; font-weight: 700; color: var(--red-dark); }
  tr.hl-row td { background: var(--amber-soft) !important; }

  .pill {
    display: inline-block; padding: 2px 8px; border-radius: 999px;
    font-size: 11.5px; font-weight: 600;
  }
  .pill.green { background: var(--green-soft); color: var(--green); }
  .pill.amber { background: var(--amber-soft); color: var(--amber); }
  .pill.red { background: var(--red-soft); color: var(--red-dark); }
  .pill.blue { background: var(--blue-soft); color: var(--blue); }

  .formula-box {
    background: #FFF7F7; border: 1px dashed var(--red-main); border-radius: 10px;
    padding: 14px 18px; font-size: 14px; font-weight: 600; color: var(--ink);
    margin: 10px 0 14px; text-align: center;
  }
  .chart-box { position: relative; height: 320px; width: 100%; }

  .staff-filter {
    display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px;
  }
  .sf-btn {
    border: 1px solid var(--line); background: #fff; color: var(--ink-2);
    padding: 7px 12px; border-radius: 8px; cursor: pointer;
    font-family: inherit; font-size: 12.5px; font-weight: 600;
  }
  .sf-btn.active { background: var(--red-main); color: #fff; border-color: var(--red-main); }

  .callout {
    background: var(--green-soft); border: 1px solid #86EFAC; border-radius: 10px;
    padding: 12px 16px; font-size: 13px; color: #14532D; margin-top: 12px;
  }
  .callout.warn { background: var(--amber-soft); border-color: #FCD34D; color: #78350F; }
  .footer-note {
    text-align: center; font-size: 12px; color: var(--muted);
    margin-top: 28px; padding-top: 14px; border-top: 1px solid var(--line);
  }
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-inner">
    <div class="brand-row">
      <span class="brand-badge">RIKKEI EDUCATION · PHÒNG VẬN HÀNH &amp; QUẢN LÝ ĐÀO TẠO</span>
      <span class="brand-badge">Trình TGĐ Nguyễn Viết Lâm &amp; Phòng Nhân sự · Áp dụng 01/01/2027</span>
    </div>
    <h1>Đề án Tiêu chí Đánh giá KPI &amp; Cơ cấu Lương Phòng Vận hành – QLĐT</h1>
    <p>Người đề xuất: Nguyễn Xuân Bách · Phối hợp: Thầy Nguyễn Duy Quang &amp; Chị Nguyễn Hương Trà · Phạm vi: 07 nhân sự (Hệ Dài hạn PTIT &amp; Hệ Ngắn hạn)</p>
  </div>
</header>

<nav class="tabs-wrap">
  <div class="tabs">
    <button class="tab-btn active" data-tab="t1">01 · Tổng quan &amp; 02 Định vị</button>
    <button class="tab-btn" data-tab="t2">02 · Cơ cấu Lương &amp; So sánh 2 Hướng</button>
    <button class="tab-btn" data-tab="t3">03 · Bộ Tiêu chí KPI 07 Nhân sự</button>
    <button class="tab-btn" data-tab="t4">04 · 06 Van An toàn &amp; Khóa mới</button>
    <button class="tab-btn" data-tab="t5">05 · Lộ trình 2027 &amp; Báo cáo Tuần</button>
  </div>
</nav>

<main class="container">

  <!-- TAB 1 -->
  <section id="t1" class="panel active">
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Quy mô nhân sự</div>
        <div class="kpi-val">07 nhân sự</div>
        <div class="kpi-sub">02 Quản trị/Khảo thí · 05 Vận hành trực tiếp</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Quỹ lương hiện tại</div>
        <div class="kpi-val">74,00 tr</div>
        <div class="kpi-sub">Cố định 100% · Bình quân 6 chuyên viên 9,67 tr</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Quỹ đề xuất (100% KPI)</div>
        <div class="kpi-val green">74,55 tr</div>
        <div class="kpi-sub">Chênh chỉ +0,7% · Tự giảm khi thiếu tải/dưới chuẩn</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Mốc áp dụng chính thức</div>
        <div class="kpi-val red">01/01/2027</div>
        <div class="kpi-sub">Chạy thử song song trong tháng 12/2026</div>
      </div>
    </div>

    <div class="card">
      <h2>02 Định vị Cốt lõi của Phòng Vận hành sau Tuyển sinh</h2>
      <div class="two-col">
        <div class="pillar">
          <div class="pillar-title">Định vị 1 · Quản trị vận hành tinh gọn &amp; Ứng dụng công nghệ / AI</div>
          <p>Chuyển dịch khỏi các tác vụ số liệu và hành chính thủ công. Ứng dụng công cụ AI để rà soát lịch học, cảnh báo sớm học viên yếu và tổng hợp báo cáo nhanh gọn; mọi khóa học mới mở ra đều có ngay khung vận hành và đơn giá lương mềm giao việc.</p>
        </div>
        <div class="pillar blue">
          <div class="pillar-title">Định vị 2 · Cố vấn học tập, CSKH &amp; Kết quả đầu ra Doanh nghiệp</div>
          <p>Mở rộng mạnh các hoạt động CSKH chủ động (đặc biệt cho hệ ngắn hạn), duy trì tỷ lệ học tập và điểm hài lòng, xử lý dứt điểm các vấn đề phát sinh về thực tập (OJT) và kết nối giới thiệu việc làm tới doanh nghiệp.</p>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>Hiện trạng Cơ cấu Nhân sự &amp; Quỹ lương Phòng (07 Nhân sự)</h2>
      <table>
        <thead>
          <tr>
            <th class="ctr" style="width:6%">STT</th>
            <th style="width:22%">Họ và tên</th>
            <th style="width:30%">Vai trò phụ trách</th>
            <th style="width:16%">Phân nhóm</th>
            <th class="num" style="width:14%">Lương hiện tại</th>
            <th class="ctr" style="width:12%">Trạng thái</th>
          </tr>
        </thead>
        <tbody>
          <tr class="hl-row">
            <td class="ctr">1</td><td><strong>Nguyễn Xuân Bách</strong></td><td>Quản lý chung, QLCL các khóa đào tạo</td><td>Tách từ Đào tạo</td><td class="num">16.000.000 đ</td><td class="ctr"><span class="pill blue">Chính thức</span></td>
          </tr>
          <tr class="hl-row">
            <td class="ctr">2</td><td><strong>Mai Xuân Chinh</strong></td><td>Khảo thí và Lịch học</td><td>Tách từ Đào tạo</td><td class="num">9.000.000 đ</td><td class="ctr"><span class="pill blue">Chính thức</span></td>
          </tr>
          <tr>
            <td class="ctr">3</td><td><strong>Nguyễn Thị Ngọc Ánh</strong></td><td>Vận hành &amp; QL các khóa ngắn hạn</td><td>Vận hành Ngắn hạn</td><td class="num">11.000.000 đ</td><td class="ctr"><span class="pill green">Chính thức</span></td>
          </tr>
          <tr>
            <td class="ctr">4</td><td><strong>Nguyễn Thị Ngọc Ánh 1</strong></td><td>Vận hành &amp; QL các khóa ngắn hạn</td><td>Vận hành Ngắn hạn</td><td class="num">11.000.000 đ</td><td class="ctr"><span class="pill amber">Thử việc</span></td>
          </tr>
          <tr>
            <td class="ctr">5</td><td><strong>Trần Thị Mỹ Phước</strong></td><td>QLĐT &amp; Vận hành HCM (PTIT)</td><td>Vận hành PTIT</td><td class="num">9.000.000 đ</td><td class="ctr"><span class="pill green">Chính thức</span></td>
          </tr>
          <tr>
            <td class="ctr">6</td><td><strong>Hoàng Phương Thúy</strong></td><td>Quản lý &amp; Vận hành Thực tập (OJT)</td><td>Thực tập / OJT</td><td class="num">9.000.000 đ</td><td class="ctr"><span class="pill green">Chính thức</span></td>
          </tr>
          <tr>
            <td class="ctr">7</td><td><strong>Doãn Thị Yên Nhi</strong></td><td>QLĐT &amp; Vận hành HN (PTIT)</td><td>Vận hành PTIT</td><td class="num">9.000.000 đ</td><td class="ctr"><span class="pill amber">Thử việc</span></td>
          </tr>
          <tr class="tot-row">
            <td colspan="4">TỔNG QUỸ LƯƠNG HIỆN TẠI (07 NHÂN SỰ)</td>
            <td class="num">74.000.000 đ</td>
            <td class="ctr">100% cố định</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- TAB 2 -->
  <section id="t2" class="panel">
    <div class="card">
      <h2>Công thức Lương Đề xuất &amp; Thang Quy đổi Tuyến tính (100% KPI = Hệ số 1,00)</h2>
      <div class="formula-box">
        Tổng thu nhập = Lương cứng (5–7 triệu) + (Đơn giá/Lớp × Số lớp active + Đơn giá/HV × Số HV đang học) × Hệ số K + Thưởng AI / Mở rộng
      </div>
      <div class="two-col">
        <div>
          <h3>Thang quy đổi % KPI → Hệ số chất lượng K</h3>
          <table>
            <thead>
              <tr>
                <th style="width:32%">Mức hoàn thành KPI</th>
                <th class="ctr" style="width:24%">Hệ số K</th>
                <th style="width:44%">Cơ chế áp dụng</th>
              </tr>
            </thead>
            <tbody>
              <tr><td><strong>Vượt mục tiêu (101–120%)</strong></td><td class="ctr"><span class="pill green">1,01 – 1,20</span></td><td>Thưởng tuyến tính theo % vượt chuẩn (trần 120%)</td></tr>
              <tr><td><strong>Hoàn thành chuẩn (100%)</strong></td><td class="ctr"><span class="pill blue">1,00</span></td><td>Nhận đủ 100% lương mềm sản lượng</td></tr>
              <tr><td><strong>Chưa đạt chuẩn (70–99%)</strong></td><td class="ctr"><span class="pill amber">0,70 – 0,99</span></td><td>Đạt bao nhiêu % nhận đúng bấy nhiêu %</td></tr>
              <tr><td><strong>Yếu (60–69%)</strong></td><td class="ctr"><span class="pill red">0,50</span></td><td>Giảm 50% lương mềm, quản lý kèm cặp trực tiếp</td></tr>
              <tr><td><strong>&lt; 60% hoặc Cổng chặn</strong></td><td class="ctr"><span class="pill red">0,00</span></td><td>Không hưởng lương mềm tháng, lập kế hoạch khắc phục</td></tr>
            </tbody>
          </table>
        </div>
        <div>
          <h3>Biểu đồ Quỹ lương 7 Nhân sự theo 3 Kịch bản KPI</h3>
          <div class="chart-box"><canvas id="chartFund"></canvas></div>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>So sánh Trực tiếp Hướng 1 (Gộp chung) vs Hướng 2 (Tách 2 tầng — Khuyến nghị)</h2>
      <div class="two-col" style="margin-bottom:14px;">
        <div class="pillar">
          <div class="pillar-title">Hướng 1 · Thống nhất 1 khung Vận hành (7/7 người)</div>
          <p><strong>Anh Bách:</strong> Cứng 7tr + Phụ cấp QL 3tr + Mềm toàn hệ thống 6tr × K.<br/>
          <strong>Thầy Chinh:</strong> Cứng 6tr + Mềm đơn giá (50k/lớp lịch + 100k/ca thi, chuẩn 3tr) × K.<br/>
          <em>Ưu điểm:</em> Đồng bộ tuyệt đối khung cứng 5–7tr. <em>Hạn chế:</em> Khảo thí &amp; QLCL dễ phát sinh xung đột lợi ích hoặc biến động theo mùa thi.</p>
        </div>
        <div class="pillar blue">
          <div class="pillar-title">Hướng 2 (Khuyến nghị) · Tách 2 tầng (Quản trị/Chuyên môn riêng)</div>
          <p><strong>Anh Bách:</strong> Cứng 11tr (69%) + Mềm KPI toàn phòng 5tr (31%) × K.<br/>
          <strong>Thầy Chinh:</strong> Cứng 6,5tr (72%) + Mềm KPI không lỗi lịch/thi 2,5tr (28%) × K + Phụ cấp cao điểm mùa thi.<br/>
          <em>Ưu điểm:</em> Giữ tính độc lập cho bộ phận QLCL &amp; Khảo thí tách từ Đào tạo, đồng thời vẫn áp triệt để khung 5–7tr + sản lượng × K cho 5 chuyên viên vận hành trực tiếp.</p>
        </div>
      </div>

      <table>
        <thead>
          <tr>
            <th style="width:19%">Họ và tên</th>
            <th class="num" style="width:11%">Hiện tại</th>
            <th class="num" style="width:11%">H1 · 75%</th>
            <th class="num" style="width:12%">H1 · 100%</th>
            <th class="num" style="width:11%">H1 · 120%</th>
            <th class="num red-th" style="width:12%">H2 · 75%</th>
            <th class="num red-th" style="width:12%">H2 · 100%</th>
            <th class="num red-th" style="width:12%">H2 · 120%</th>
          </tr>
        </thead>
        <tbody>
          <tr class="hl-row">
            <td><strong>Nguyễn Xuân Bách</strong></td><td class="num">16,00 tr</td><td class="num">14,50 tr</td><td class="num">16,00 tr</td><td class="num">17,20 tr</td><td class="num">14,75 tr</td><td class="num"><strong>16,00 tr</strong></td><td class="num">17,00 tr</td>
          </tr>
          <tr class="hl-row">
            <td><strong>Mai Xuân Chinh</strong></td><td class="num">9,00 tr</td><td class="num">8,25 tr</td><td class="num">9,00 tr</td><td class="num">9,60 tr</td><td class="num">8,38 tr</td><td class="num"><strong>9,00 tr</strong></td><td class="num">9,50 tr</td>
          </tr>
          <tr>
            <td><strong>Nguyễn Thị Ngọc Ánh</strong></td><td class="num">11,00 tr</td><td class="num">10,00 tr</td><td class="num">11,00 tr</td><td class="num">11,80 tr</td><td class="num">10,00 tr</td><td class="num"><strong>11,00 tr</strong></td><td class="num">11,80 tr</td>
          </tr>
          <tr>
            <td><strong>Nguyễn Thị Ngọc Ánh 1</strong></td><td class="num">11,00 tr</td><td class="num">10,00 tr</td><td class="num">11,00 tr</td><td class="num">11,80 tr</td><td class="num">10,00 tr</td><td class="num"><strong>11,00 tr</strong></td><td class="num">11,80 tr</td>
          </tr>
          <tr>
            <td><strong>Trần Thị Mỹ Phước</strong></td><td class="num">9,00 tr</td><td class="num">8,44 tr</td><td class="num">9,25 tr</td><td class="num">9,90 tr</td><td class="num">8,44 tr</td><td class="num"><strong>9,25 tr</strong></td><td class="num">9,90 tr</td>
          </tr>
          <tr>
            <td><strong>Hoàng Phương Thúy</strong></td><td class="num">9,00 tr</td><td class="num">8,29 tr</td><td class="num">9,05 tr</td><td class="num">9,66 tr</td><td class="num">8,29 tr</td><td class="num"><strong>9,05 tr</strong></td><td class="num">9,66 tr</td>
          </tr>
          <tr>
            <td><strong>Doãn Thị Yên Nhi</strong></td><td class="num">9,00 tr</td><td class="num">8,44 tr</td><td class="num">9,25 tr</td><td class="num">9,90 tr</td><td class="num">8,44 tr</td><td class="num"><strong>9,25 tr</strong></td><td class="num">9,90 tr</td>
          </tr>
          <tr class="tot-row">
            <td>TỔNG QUỸ (7 NS)</td><td class="num">74,00 tr</td><td class="num">67,91 tr</td><td class="num">74,55 tr</td><td class="num">79,86 tr</td><td class="num">68,29 tr</td><td class="num">74,55 tr</td><td class="num">79,56 tr</td>
          </tr>
        </tbody>
      </table>
      <div class="callout">
        <strong>Kết luận tài chính:</strong> Ở mức chuẩn 100% KPI, cả 2 hướng đều giữ nguyên kỷ luật quỹ lương (<strong>74,55 tr</strong> so với 74,00 tr hiện tại, chênh +0,7%). Khi nhân sự thiếu tải hoặc đạt 75% KPI, quỹ lương tự động giảm ~6 triệu/tháng; khi vượt chuẩn 120% KPI, nhân sự có động lực tăng thu nhập thêm ~5–5,5 triệu toàn phòng (chưa tính thưởng AI/vượt tải).
      </div>
    </div>

    <div class="card">
      <h2>So sánh Thu nhập từng Nhân sự ở 3 Mức KPI (Hướng 2 — Khuyến nghị)</h2>
      <div class="chart-box"><canvas id="chartStaff"></canvas></div>
    </div>
  </section>

  <!-- TAB 3 -->
  <section id="t3" class="panel">
    <div class="card">
      <h2>Bộ Tiêu chí Đánh giá KPI Định lượng theo Nhóm Vị trí (35 Tiêu chí)</h2>
      <div class="staff-filter" id="kpiFilters">
        <button class="sf-btn active" data-grp="ql">1. Nguyễn Xuân Bách (QL chung &amp; QLCL)</button>
        <button class="sf-btn" data-grp="kt">2. Mai Xuân Chinh (Khảo thí &amp; Lịch học)</button>
        <button class="sf-btn" data-grp="nh">3. Ngọc Ánh &amp; Ngọc Ánh 1 (Ngắn hạn)</button>
        <button class="sf-btn" data-grp="pt">4. Mỹ Phước &amp; Yên Nhi (PTIT)</button>
        <button class="sf-btn" data-grp="tt">5. Hoàng Phương Thúy (Thực tập OJT)</button>
      </div>
      <div id="kpiTableWrap"></div>
      <div class="callout warn">
        <strong>Cổng chặn chất lượng chung (áp dụng cả 7 nhân sự):</strong> Nếu để xảy ra 1 trong 3 lỗi nghiêm trọng — (1) Gian lận/báo cáo sai lệch số liệu học vụ hoặc điểm thi; (2) Bỏ mặc phản hồi học viên gây khiếu nại tập thể/khủng hoảng; (3) Vi phạm bảo mật đề thi/dữ liệu học viên → Hệ số K tháng đó tự động đưa về <strong>0,00</strong>.
      </div>
    </div>
  </section>

  <!-- TAB 4 -->
  <section id="t4" class="panel">
    <div class="card">
      <h2>Bảng Đơn giá 03 Hạng Sản phẩm (Áp dụng ngay cho mọi Khóa học mới mở)</h2>
      <table>
        <thead>
          <tr>
            <th class="ctr" style="width:12%">Hạng</th>
            <th style="width:32%">Phạm vi áp dụng</th>
            <th class="num" style="width:18%">Đơn giá / Lớp active</th>
            <th class="num" style="width:18%">Đơn giá / HV thực học</th>
            <th style="width:20%">Nguyên tắc kiểm soát</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td class="ctr"><span class="pill blue">Hạng A</span></td><td>Hệ Dài hạn PTIT (QLĐT HN &amp; HCM)</td><td class="num">150.000 đ / tháng</td><td class="num">5.000 đ / tháng</td><td>Chỉ tính SV đang học thực tế</td>
          </tr>
          <tr>
            <td class="ctr"><span class="pill red">Hạng B</span></td><td>Hệ Ngắn hạn có cam kết đầu ra / OJT / việc làm</td><td class="num">200.000 đ / tháng</td><td class="num">10.000 đ / tháng</td><td>Trọng tâm CSKH sâu &amp; đầu ra DN</td>
          </tr>
          <tr>
            <td class="ctr"><span class="pill green">Hạng C</span></td><td>Hệ Ngắn hạn kỹ năng / ngắn ngày (khóa mới mở)</td><td class="num">150.000 đ / tháng</td><td class="num">7.000 đ / tháng</td><td>Gán ngay khi khai giảng khóa mới</td>
          </tr>
          <tr>
            <td class="ctr"><span class="pill amber">OJT / DN</span></td><td>Quản lý Thực tập &amp; Kết nối Doanh nghiệp</td><td class="num">15.000 đ / SV OJT</td><td class="num">+ 100.000 đ / ca chốt DN</td><td>Gắn kết quả giữ lại / việc làm</td>
          </tr>
        </tbody>
      </table>
      <h3>Cơ chế Thưởng Mở rộng Kỹ năng &amp; Ứng dụng AI (Cộng ngoài lương mềm)</h3>
      <table>
        <thead>
          <tr>
            <th style="width:28%">Hạng mục thưởng</th>
            <th style="width:26%">Mức thưởng đề xuất</th>
            <th style="width:46%">Điều kiện nghiệm thu</th>
          </tr>
        </thead>
        <tbody>
          <tr><td><strong>Thưởng sáng kiến AI / Tự động hóa</strong></td><td>500.000 – 1.500.000 đ / sáng kiến</td><td>Được QL phòng nghiệm thu áp dụng thực tế, cắt giảm rõ rệt giờ làm hành chính/số liệu</td></tr>
          <tr><td><strong>Thưởng Vượt tải nhờ ứng dụng AI</strong></td><td>Nhân hệ số <strong>1,15</strong> đơn giá lớp vượt</td><td>Nhân sự ôm vượt định mức lớp chuẩn mà vẫn giữ hệ số chất lượng K ≥ 1,00</td></tr>
          <tr><td><strong>Thưởng CSKH mở rộng / Giới thiệu</strong></td><td>Theo chính sách giới thiệu công ty</td><td>Học viên đăng ký tiếp khóa nâng cao hoặc giới thiệu người quen nhờ CSKH tốt</td></tr>
        </tbody>
      </table>
    </div>

    <div class="card">
      <h2>06 Van An toàn xử lý các Trường hợp Đặc biệt</h2>
      <table>
        <thead>
          <tr>
            <th class="ctr" style="width:6%">#</th>
            <th style="width:28%">Trường hợp đặc biệt (Rủi ro)</th>
            <th style="width:66%">Cơ chế Van an toàn gắn cứng trong quy chế</th>
          </tr>
        </thead>
        <tbody>
          <tr><td class="ctr">1</td><td><strong>Mùa vụ ít lớp ngoài ý muốn</strong></td><td>Lương cứng sàn 5–7tr bảo vệ mức sống + Quỹ nhiệm vụ mở rộng (CSKH cựu HV, chuẩn hóa quy trình/AI, hỗ trợ chéo hệ) khi tải lớp &lt; 80%.</td></tr>
          <tr><td class="ctr">2</td><td><strong>Nhân sự thử việc (Ngọc Ánh 1, Yên Nhi)</strong></td><td>Đệm thử việc 2 tháng hưởng 85% thu nhập định mức vị trí, không áp sản lượng sàn tháng đầu; chấm KPI học việc và kỷ luật.</td></tr>
          <tr><td class="ctr">3</td><td><strong>Ôm nhiều lớp bỏ bê chất lượng</strong></td><td>Đặt trần tải lớp + Cổng chặn chất lượng (K &lt; 0,60 hoặc lỗi nghiêm trọng → cắt lương mềm và dừng giao lớp mới).</td></tr>
          <tr><td class="ctr">4</td><td><strong>Chênh lệch độ phức tạp giữa các lớp</strong></td><td>Phân 3 Hạng sản phẩm (A/B/C) + tính kép theo Lớp và HV đang học thực tế (loại HV bảo lưu/bỏ học).</td></tr>
          <tr><td class="ctr">5</td><td><strong>Biến động mùa vụ Khảo thí &amp; OJT</strong></td><td>Không ép đơn giá lớp như CVHT; tách Hướng 2 cho Khảo thí và tính theo SV OJT + thưởng chốt DN cho mảng Thực tập.</td></tr>
          <tr><td class="ctr">6</td><td><strong>Sốc tâm lý chuyển đổi đầu năm 2027</strong></td><td>Chạy thử song song tháng 12/2026 + Đệm bảo vệ tối thiểu 90% lương cũ trong Quý 1/2027 nếu đạt KPI ≥ 80%.</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- TAB 5 -->
  <section id="t5" class="panel">
    <div class="card">
      <h2>Lộ trình Triển khai (Tháng 12/2026 → Chính thức 01/01/2027)</h2>
      <table>
        <thead>
          <tr>
            <th style="width:18%">Mốc thời gian</th>
            <th style="width:32%">Nội dung thực hiện</th>
            <th style="width:24%">Người chủ trì</th>
            <th style="width:26%">Kết quả đầu ra</th>
          </tr>
        </thead>
        <tbody>
          <tr><td><strong>12–15/12/2026</strong></td><td>Họp trình TGĐ Nguyễn Viết Lâm chốt Hướng 2 (hoặc Hướng 1) &amp; khung đơn giá</td><td>Thầy Quang · Anh Bách · Chị Trà</td><td>Chủ trương chính thức &amp; khung đơn giá chốt</td></tr>
          <tr><td><strong>16–31/12/2026</strong></td><td>Chạy thử nghiệm song song (Shadow Run) trên File Excel cho cả 7 nhân sự</td><td>Nguyễn Xuân Bách · Chị Hương Trà</td><td>Bảng lương mô phỏng tháng 12 để từng bạn đối chiếu</td></tr>
          <tr><td><strong>01/01/2027</strong></td><td>Áp dụng chính thức cơ cấu lương &amp; KPI mới (kèm đệm Q1/2027)</td><td>Phòng Nhân sự · Phòng Vận hành</td><td>Xét duyệt lương hàng tháng theo hiệu suất thực tế</td></tr>
          <tr><td><strong>Cuối Q1/2027</strong></td><td>Rà soát 3 tháng vận hành, hiệu chỉnh định mức tải &amp; mở rộng cho khóa mới</td><td>Nguyễn Xuân Bách · TGĐ</td><td>Quy chế vận hành 2027 hoàn thiện dài hạn</td></tr>
        </tbody>
      </table>
    </div>

    <div class="card">
      <h2>Mẫu Báo cáo Tổng hợp Hàng tuần 02 Định vị (17h00 Thứ 6 hàng tuần)</h2>
      <p style="font-size:13px; color:var(--ink-2); margin-top:0;">Thầy Nguyễn Duy Quang &amp; Nguyễn Xuân Bách gửi gọn 01 trang trên Lark cho TGĐ Nguyễn Viết Lâm gồm đúng 4 khối:</p>
      <div class="two-col">
        <div class="pillar">
          <div class="pillar-title">1. Kết quả Định vị 1 (Vận hành tinh gọn &amp; AI)</div>
          <p>• Tổng số lớp &amp; HV đang học (PTIT / Ngắn hạn) và % tải thực tế của từng nhân sự.<br/>• Số lỗi lịch học / khảo thí / dữ liệu học vụ phát sinh trong tuần.<br/>• Công cụ/quy trình AI mới áp dụng và giờ công thủ công tiết kiệm được.</p>
        </div>
        <div class="pillar blue">
          <div class="pillar-title">2. Kết quả Định vị 2 (Cố vấn, CSKH &amp; Đầu ra)</div>
          <p>• Chỉ số học tập PTIT (Chuyên cần, BTVN, Đủ ĐK thi) &amp; Tỷ lệ duy trì, CSKH 24h hệ Ngắn hạn.<br/>• Điểm hài lòng học viên (CSAT) &amp; Top 3 vấn đề nổi cộm đã xử lý dứt điểm.<br/>• Tiến độ OJT &amp; số ca kết nối doanh nghiệp/việc làm mới trong tuần.</p>
        </div>
        <div class="pillar">
          <div class="pillar-title">3. Điểm sáng &amp; Cảnh báo Nhân sự</div>
          <p>• Ghi nhận nhân sự vượt tải tốt / có sáng kiến AI để xét thưởng.<br/>• Cảnh báo nhân sự đang thiếu tải (&lt; 80%) hoặc chậm SLA để giao thêm việc/hỗ trợ kịp thời.</p>
        </div>
        <div class="pillar blue">
          <div class="pillar-title">4. Đề xuất Bổ sung Nguồn lực</div>
          <p>• Chỉ rõ khâu đang quá tải (định lượng bằng số lớp/HV vượt trần chuẩn) để TGĐ duyệt bổ sung nhân sự hoặc công cụ kịp thời.</p>
        </div>
      </div>
    </div>
  </section>

  <div class="footer-note">
    Rikkei Education · Tài liệu nội bộ trình Ban Giám đốc · Đi kèm File Excel công thức động 5 sheet: De_Xuat_KPI_Va_Co_Cau_Luong_Phong_Van_Hanh_2027.xlsx
  </div>
</main>

<script>
const KPI_DATA = {
  ql: [
    ['QL-01', 'Tỷ lệ duy trì học tập & đạt chuẩn đầu ra bình quân 2 hệ (PTIT + Ngắn hạn)', '25%', 'PTIT ĐK thi ≥ 85%; Ngắn hạn duy trì ≥ 85%', '≥ 92% cả 2 hệ', 'Cổng báo cáo QLĐT / LMS'],
    ['QL-02', 'Điểm hài lòng học viên (CSAT) bình quân toàn phòng', '20%', '≥ 4,3 / 5,0', '≥ 4,7 / 5,0', 'Phiếu khảo sát định kỳ'],
    ['QL-03', 'Chuẩn hóa quy trình, khung khóa mới & ứng dụng AI toàn phòng', '25%', '≥ 80% nhân sự dùng AI; 100% khóa mới có khung', '≥ 2 quy trình tự động/quý, giảm ≥ 30% giờ thủ công', 'Nghiệm thu BGĐ'],
    ['QL-04', 'Xử lý sự cố leo thang (SLA 48h) & tối ưu tải nhân sự', '20%', '100% xử lý ≤ 48h; tải TB ≥ 85%', 'Xử lý ≤ 24h; tải TB 95–100%', 'Nhật ký sự cố & Bảng phân tải'],
    ['QL-05', 'Báo cáo tuần 02 định vị gửi TGĐ đúng hạn & đề xuất nguồn lực', '10%', '100% đúng hạn (17h Thứ 6)', 'Đúng hạn + cảnh báo sớm ngăn khủng hoảng', 'Báo cáo tuần gửi TGĐ']
  ],
  kt: [
    ['KT-01', 'Độ chính xác điều phối Lịch học & Giảng đường', '30%', '≥ 98% buổi học không trùng lịch/đổi gấp', '100% không lỗi xếp lịch trong tháng', 'Lịch học LMS & Nhật ký điều chỉnh'],
    ['KT-02', 'Chất lượng tổ chức Khảo thí (Đề, DS ĐK thi, Điểm)', '30%', '0 lỗi nghiêm trọng; chốt DS trước ≥ 48h', 'Chốt trước ≥ 72h; 0 khiếu nại', 'Biên bản thi & LMS'],
    ['KT-03', 'Thời gian trả điểm & xử lý bảo lãnh / thi lại (SLA)', '20%', '100% đúng quy định thời gian', 'Sớm hơn SLA ≥ 30%', 'Hệ thống điểm / Lark'],
    ['KT-04', 'Ứng dụng công cụ / AI kiểm tra trùng lịch & xét ĐK thi', '10%', '100% dùng công cụ tự động rà soát', 'Cải tiến giảm thao tác cho GV & CVHT', 'Nghiệm thu QL phòng'],
    ['KT-05', 'Đồng bộ dữ liệu lịch học & lịch thi trước tuần mới', '10%', '100% xong trước 17h Thứ 6', 'Xong trước Thứ 5 hàng tuần', 'Kiểm tra định kỳ LMS']
  ],
  nh: [
    ['NH-01', 'Tỷ lệ duy trì học tập & chuyên cần các lớp Ngắn hạn', '25%', 'Chuyên cần ≥ 85%; bỏ học ≤ 8%', 'Chuyên cần ≥ 92%; bỏ học ≤ 4%', 'Điểm danh LMS & DS HV'],
    ['NH-02', 'CSKH chủ động (hỗ trợ HV vắng 2 buổi trong 24h) & CSAT', '25%', 'CSAT ≥ 4,2/5; 100% liên hệ ≤ 24h', 'CSAT ≥ 4,6/5; cứu HV yếu quay lại', 'Khảo sát lớp & Nhật ký CSKH'],
    ['NH-03', 'Tỷ lệ hoàn thành khóa học & bàn giao/kết nối đầu ra', '20%', '≥ 85% hoàn thành dự án/đầu ra', '≥ 92% + có HV học tiếp/giới thiệu', 'DS tốt nghiệp & Đánh giá cuối khóa'],
    ['NH-04', 'Vận hành lớp chuẩn xác & ứng dụng AI trong CSKH/báo cáo', '20%', '100% khai giảng đúng hẹn; dùng AI soạn CSKH', 'Đạt chuẩn + ôm vượt định mức nhờ AI', 'Kiểm tra đầu lớp & QL đánh giá'],
    ['NH-05', 'Kỷ luật dữ liệu trạng thái HV & thời gian phản hồi (< 4h)', '10%', 'Phản hồi < 4h; 100% khớp trạng thái HV', 'Phản hồi < 2h; 0 lệch trạng thái', 'Lark Base / LMS / Group lớp']
  ],
  pt: [
    ['PT-01', 'Tỷ lệ sinh viên đủ điều kiện dự thi các môn trong tháng', '25%', '≥ 85% (trên SV đang học thực tế)', '≥ 92%', 'Báo cáo chốt ĐK thi LMS'],
    ['PT-02', 'Chỉ số học tập định kỳ (Chuyên cần & Nộp BTVN)', '20%', 'Chuyên cần ≥ 85%; BTVN ≥ 80%', 'Chuyên cần ≥ 92%; BTVN ≥ 90%', 'Cổng báo cáo QLĐT'],
    ['PT-03', 'Cố vấn học tập 1-1 nhóm Đỏ/Vàng & Điểm hài lòng CSAT', '25%', '100% nhóm Đỏ/Vàng được cố vấn; CSAT ≥ 4,2', 'Giảm ≥ 20% nhóm Đỏ; CSAT ≥ 4,6', 'Nhật ký cố vấn & Khảo sát SV'],
    ['PT-04', 'Phối hợp lớp học (GV bộ môn/TG) & cảnh báo sớm hàng ngày', '20%', '0 bỏ sót báo cáo buổi học; theo dõi hàng ngày', 'Đề xuất phương án cải thiện lớp yếu', 'Hệ thống theo dõi & QL đánh giá'],
    ['PT-05', 'Độ sạch dữ liệu học vụ (Bảo lưu/Chuyển khóa ≤ 48h)', '10%', '100% cập nhật trong 48h', '0 lệch trạng thái LMS vs DS tổng', 'Đối soát Master vs LMS']
  ],
  tt: [
    ['TT-01', 'Tỷ lệ sinh viên có vị trí thực tập (OJT) đúng hạn', '25%', '≥ 95% SV đủ điều kiện có nơi OJT', '100% đúng tiến độ trước hạn', 'Danh sách phân bổ OJT'],
    ['TT-02', 'Tỷ lệ hoàn thành OJT đạt chuẩn & xử lý phát sinh DN', '25%', '≥ 92% hoàn thành; 100% phát sinh ≤ 48h', '≥ 96% hoàn thành; xử lý ≤ 24h', 'Đánh giá DN & Nhật ký OJT'],
    ['TT-03', 'Kết nối giới thiệu việc làm / giữ lại DN (gồm cả Ngắn hạn)', '25%', 'Đạt 100% chỉ tiêu kết nối của đợt', 'Vượt ≥ 15% chỉ tiêu kết nối DN', 'Xác nhận nhận việc / Offer DN'],
    ['TT-04', 'Chuẩn hóa hồ sơ OJT & ứng dụng công cụ/AI theo dõi', '15%', '100% SV đủ hồ sơ, nhật ký, đánh giá DN', 'Tự động hóa nhắc nhật ký giảm ≥ 30% công', 'Hệ thống quản lý OJT'],
    ['TT-05', 'Báo cáo rủi ro OJT hàng tuần & phối hợp QLĐT/CSKH', '10%', '100% báo cáo tuần đúng hạn', 'Cảnh báo & cứu thành công ca nguy cơ bỏ OJT', 'Báo cáo tuần gửi QL phòng']
  ]
};

function renderKpi(grp) {
  const rows = KPI_DATA[grp] || [];
  let html = '<table><thead><tr>' +
    '<th class="ctr" style="width:9%">Mã</th>' +
    '<th style="width:31%">Nội dung tiêu chí đánh giá</th>' +
    '<th class="ctr" style="width:9%">Trọng số</th>' +
    '<th style="width:19%">Mục tiêu (100%)</th>' +
    '<th style="width:17%">Vượt mức (120%)</th>' +
    '<th style="width:15%">Nguồn đối soát</th>' +
    '</tr></thead><tbody>';
  rows.forEach(function(r) {
    html += '<tr>' +
      '<td class="ctr"><strong>' + r[0] + '</strong></td>' +
      '<td>' + r[1] + '</td>' +
      '<td class="ctr"><span class="pill blue">' + r[2] + '</span></td>' +
      '<td>' + r[3] + '</td>' +
      '<td>' + r[4] + '</td>' +
      '<td>' + r[5] + '</td>' +
      '</tr>';
  });
  html += '</tbody></table>';
  document.getElementById('kpiTableWrap').innerHTML = html;
}

const CHARTS = [];
function initCharts() {
  if (typeof Chart === 'undefined') return;
  const c1 = document.getElementById('chartFund');
  if (c1) {
    CHARTS.push(new Chart(c1, {
      type: 'bar',
      data: {
        labels: ['Hiện tại (Cố định)', 'KPI 75%', 'KPI 100% (Chuẩn)', 'KPI 120% (Vượt)'],
        datasets: [
          { label: 'Hướng 1 (Gộp chung)', data: [74.0, 67.91, 74.55, 79.86], backgroundColor: '#64748B', borderRadius: 6 },
          { label: 'Hướng 2 (Tách 2 tầng - Khuyến nghị)', data: [74.0, 68.29, 74.55, 79.56], backgroundColor: '#B91C1C', borderRadius: 6 }
        ]
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: 'bottom' } },
        scales: { y: { beginAtZero: false, min: 60, max: 85, title: { display: true, text: 'Triệu VNĐ / tháng' } } }
      }
    }));
  }

  const c2 = document.getElementById('chartStaff');
  if (c2) {
    CHARTS.push(new Chart(c2, {
      type: 'bar',
      data: {
        labels: ['Xuân Bách', 'Xuân Chinh', 'Ngọc Ánh', 'Ngọc Ánh 1', 'Mỹ Phước', 'Phương Thúy', 'Yên Nhi'],
        datasets: [
          { label: 'Hiện tại', data: [16.0, 9.0, 11.0, 11.0, 9.0, 9.0, 9.0], backgroundColor: '#94A3B8', borderRadius: 4 },
          { label: 'H2 · 75% KPI', data: [14.75, 8.38, 10.0, 10.0, 8.44, 8.29, 8.44], backgroundColor: '#F59E0B', borderRadius: 4 },
          { label: 'H2 · 100% KPI', data: [16.0, 9.0, 11.0, 11.0, 9.25, 9.05, 9.25], backgroundColor: '#15803D', borderRadius: 4 },
          { label: 'H2 · 120% KPI', data: [17.0, 9.5, 11.8, 11.8, 9.9, 9.66, 9.9], backgroundColor: '#B91C1C', borderRadius: 4 }
        ]
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: 'bottom' } },
        scales: { y: { beginAtZero: true, max: 20, title: { display: true, text: 'Triệu VNĐ / tháng' } } }
      }
    }));
  }
}

document.querySelectorAll('.tab-btn').forEach(function(btn) {
  btn.addEventListener('click', function() {
    document.querySelectorAll('.tab-btn').forEach(function(b) { b.classList.remove('active'); });
    document.querySelectorAll('.panel').forEach(function(p) { p.classList.remove('active'); });
    btn.classList.add('active');
    const target = document.getElementById(btn.getAttribute('data-tab'));
    if (target) target.classList.add('active');
    CHARTS.forEach(function(ch) { ch.resize(); });
  });
});

document.querySelectorAll('.sf-btn').forEach(function(btn) {
  btn.addEventListener('click', function() {
    document.querySelectorAll('.sf-btn').forEach(function(b) { b.classList.remove('active'); });
    btn.classList.add('active');
    renderKpi(btn.getAttribute('data-grp'));
  });
});

renderKpi('ql');
initCharts();
</script>
</body>
</html>
"""


def main():
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(HTML_CONTENT, encoding="utf-8-sig")
    print(f"OK: {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
