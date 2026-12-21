"""Sinh 2 ảnh Infographic chuẩn Slide (Retina PNG) cho Báo cáo Tuần Hệ PTIT gửi nhóm Lark & nhúng Word.

Đầu ra:
  - output/01_rikkei_bi/slides/slide_1_overview_<week>.png
  - output/01_rikkei_bi/slides/slide_2_risk_competency_<week>.png
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
import numpy as np

from pmo.config import OUTPUT_DIR

SLIDES_DIR = OUTPUT_DIR / "01_rikkei_bi" / "slides"

# Palette chuẩn Rikkei Executive Light-Mode
BG = "#F4F6F9"
CARD = "#FFFFFF"
BORDER = "#E2E8F0"
TEXT = "#0F172A"
MUTED = "#475569"
SUBTLE = "#64748B"
HN = "#1B365D"
HCM = "#C8102E"
TOT = "#0F766E"
AMBER = "#D97706"
GRID = "#E2E8F0"

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Segoe UI", "DejaVu Sans", "Arial"]
plt.rcParams["axes.unicode_minus"] = False


def _pct(a: int, b: int) -> float:
    return round(a * 100.0 / b, 1) if b > 0 else 0.0


def _card_box(fig, x: float, y: float, w: float, h: float, fc: str = CARD, ec: str = BORDER, lw: float = 1.1, z: int = 0) -> None:
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.004,rounding_size=0.012",
        facecolor=fc, edgecolor=ec, linewidth=lw,
        transform=fig.transFigure, zorder=z,
    )
    fig.patches.append(patch)


def _accent_bar(fig, x: float, y: float, w: float, h: float, color: str) -> None:
    rect = Rectangle((x, y), w, h, facecolor=color, edgecolor="none", transform=fig.transFigure, zorder=2)
    fig.patches.append(rect)


def _style_ax(ax) -> None:
    ax.set_zorder(5)
    ax.set_facecolor(CARD)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(BORDER)
    ax.spines["bottom"].set_color(BORDER)
    ax.tick_params(colors=TEXT, labelsize=10.5)
    ax.grid(axis="y", color=GRID, linestyle="--", linewidth=0.8, alpha=0.8)
    ax.set_axisbelow(True)


def render_ptit_weekly_slides(data: dict[str, Any]) -> tuple[Path, Path]:
    SLIDES_DIR.mkdir(parents=True, exist_ok=True)
    week_code = data["weekCode"]
    gen_at = data["generatedAt"]
    snap_date = data["snapshotDate"]
    students = data["students"]
    classes = data["classes"]
    curves = data["curves"]

    def ret_s(co: str | None, ca: str | None) -> tuple[int, int, float]:
        sub = [s for s in students if (co is None or s["co"] == co) and (ca is None or s["ca"] == ca)]
        act = sum(1 for s in sub if s["st"] == "ĐANG HỌC")
        return act, len(sub), _pct(act, len(sub))

    def ops_s(ca: str | None) -> dict[str, Any]:
        sub = [c for c in classes if (ca is None or c["ca"] == ca)]
        tot = sum(c["n"] for c in sub)
        if not tot:
            return {"tot": 0, "cc": 0, "bt": 0, "elig": 0, "pass": 0, "g": 0, "a": 0, "r": 0, "rPct": 0}
        w = lambda k: round(sum(c[k] * c["n"] for c in sub) / tot, 1)
        g = sum(c["g"] for c in sub)
        a = sum(c["a"] for c in sub)
        r = sum(c["r"] for c in sub)
        return {"tot": tot, "cc": w("cc"), "bt": w("bt"), "elig": w("elig"), "pass": w("pass"), "g": g, "a": a, "r": r, "rPct": _pct(r, tot)}

    all_act, all_n, all_ret = ret_s(None, None)
    hn_act, hn_n, hn_ret = ret_s(None, "HN")
    hcm_act, hcm_n, hcm_ret = ret_s(None, "HCM")

    o_all = ops_s(None)
    o_hn, o_hcm = ops_s("HN"), ops_s("HCM")

    # =====================================================================
    # SLIDE 1: TOÀN CẢNH SỨC KHỎE HỆ PTIT (KPI STRIP + GIỮ CHÂN + CHỈ SỐ LMS)
    # =====================================================================
    fig1 = plt.figure(figsize=(14.4, 8.2), dpi=130, facecolor=BG)

    # Header bar
    _card_box(fig1, 0.02, 0.885, 0.96, 0.095, fc=HN, ec=HN, lw=0)
    fig1.text(0.038, 0.945, f"BÁO CÁO TUẦN HỆ DÀI HẠN PTIT ({week_code}) — SLIDE 1/2: TOÀN CẢNH SỨC KHỎE HỆ",
              fontsize=15.5, fontweight="bold", color="#FFFFFF", va="center")
    fig1.text(0.038, 0.908, f"So sánh Hà Nội vs TP.HCM kèm đường chuẩn Mức tổng toàn hệ  ·  Dữ liệu LMS: {snap_date}  ·  Xuất lúc: {gen_at}",
              fontsize=10.5, color="#CBD5E1", va="center")

    # 4 Executive KPI Cards
    kpis = [
        ("TỶ LỆ GIỮ CHÂN (ĐANG HỌC)", f"{all_ret:.1f}%", f"{all_act:,}/{all_n:,} SV toàn hệ", f"HN: {hn_ret:.1f}%   |   HCM: {hcm_ret:.1f}%", TOT),
        ("ĐỦ ĐK DỰ THI (KS25–KS26)", f"{o_all['elig']:.1f}%", f"20 lớp · {o_all['tot']} SV hiện hành", f"HN: {o_hn['elig']:.1f}%   |   HCM: {o_hcm['elig']:.1f}%", HN),
        ("DỰ BÁO QUA MÔN (v3.1)", f"{o_all['pass']:.1f}%", "Sai số kiểm chứng MAE 4.08%", f"HN: {o_hn['pass']:.1f}%   |   HCM: {o_hcm['pass']:.1f}%", HN),
        ("SV NGUY CƠ RẤT CAO (ĐỎ)", f"{o_all['rPct']:.1f}%", f"{o_all['r']} SV toàn hệ", f"HN: {o_hn['rPct']:.1f}% ({o_hn['r']})  |  HCM: {o_hcm['rPct']:.1f}% ({o_hcm['r']})", HCM),
    ]
    cw = 0.228
    gap = 0.016
    for i, (lbl, big, sub1, sub2, accent) in enumerate(kpis):
        x0 = 0.02 + i * (cw + gap)
        _card_box(fig1, x0, 0.695, cw, 0.168)
        _accent_bar(fig1, x0 + 0.010, 0.858, cw - 0.020, 0.007, accent)
        fig1.text(x0 + 0.012, 0.830, lbl, fontsize=9.2, fontweight="bold", color=SUBTLE, va="center")
        fig1.text(x0 + 0.012, 0.778, big, fontsize=25, fontweight="bold", color=accent, va="center")
        fig1.text(x0 + 0.012, 0.735, sub1, fontsize=9.5, color=MUTED, va="center")
        fig1.text(x0 + 0.012, 0.710, sub2, fontsize=9.5, fontweight="bold", color=TEXT, va="center")

    # Chart 1A (Left): Retention by 4 Cohorts + System Benchmark Line
    _card_box(fig1, 0.02, 0.035, 0.47, 0.635)
    fig1.text(0.036, 0.642, "1. Tỷ lệ giữ chân (% Đang học) theo 4 Khóa KS23 – KS26",
              fontsize=12.5, fontweight="bold", color=TEXT, va="center")
    fig1.text(0.036, 0.614, "Đường nét đứt xanh lá = Mức bình quân toàn hệ theo từng khóa",
              fontsize=9.5, color=SUBTLE, va="center")

    ax1 = fig1.add_axes([0.062, 0.105, 0.41, 0.465])
    _style_ax(ax1)
    cohorts = ["KS23", "KS24", "KS25", "KS26"]
    r_hn = [ret_s(c, "HN")[2] for c in cohorts]
    r_hcm = [ret_s(c, "HCM")[2] for c in cohorts]
    r_tot = [ret_s(c, None)[2] for c in cohorts]
    x = np.arange(len(cohorts))
    w = 0.34
    b1 = ax1.bar(x - w / 2, r_hn, w, label="Hà Nội", color=HN, zorder=3)
    b2 = ax1.bar(x + w / 2, r_hcm, w, label="TP.HCM", color=HCM, zorder=3)
    ax1.plot(x, r_tot, color=TOT, linestyle="--", linewidth=2.3, marker="o", markersize=6,
             markerfacecolor="#FFFFFF", markeredgewidth=2, label="Mức tổng toàn hệ", zorder=4)
    ax1.set_xticks(x)
    ax1.set_xticklabels(cohorts, fontsize=11, fontweight="bold")
    ax1.set_ylim(0, 118)
    ax1.set_yticks([0, 20, 40, 60, 80, 100])
    ax1.set_yticklabels(["0%", "20%", "40%", "60%", "80%", "100%"])
    for bar, col in ((b1, HN), (b2, HCM)):
        for rect in bar:
            v = rect.get_height()
            ax1.text(rect.get_x() + rect.get_width() / 2, v + 2.4, f"{v:.1f}%",
                     ha="center", va="bottom", fontsize=9.2, fontweight="bold", color=col,
                     bbox=dict(facecolor=CARD, edgecolor="none", pad=0.8), zorder=6)
    ax1.legend(loc="upper left", frameon=False, ncol=3, fontsize=9.8, bbox_to_anchor=(0, 1.09))

    # Chart 1B (Right): Operational Metrics (KS25-KS26) + System Benchmark Line
    _card_box(fig1, 0.51, 0.035, 0.47, 0.635)
    fig1.text(0.526, 0.642, "2. Chỉ số môn hiện tại (20 lớp KS25–KS26 trên LMS)",
              fontsize=12.5, fontweight="bold", color=TEXT, va="center")
    fig1.text(0.526, 0.614, "Vắng CC & Thiếu BTVN càng thấp càng tốt · Đủ ĐK thi & Dự báo càng cao càng tốt",
              fontsize=9.5, color=SUBTLE, va="center")

    ax2 = fig1.add_axes([0.552, 0.105, 0.41, 0.465])
    _style_ax(ax2)
    m_labels = ["Vắng CC", "Thiếu BTVN", "Đủ ĐK thi", "Dự báo pass"]
    m_hn = [o_hn["cc"], o_hn["bt"], o_hn["elig"], o_hn["pass"]]
    m_hcm = [o_hcm["cc"], o_hcm["bt"], o_hcm["elig"], o_hcm["pass"]]
    m_tot = [o_all["cc"], o_all["bt"], o_all["elig"], o_all["pass"]]
    x2 = np.arange(len(m_labels))
    b3 = ax2.bar(x2 - w / 2, m_hn, w, label="Hà Nội", color=HN, zorder=3)
    b4 = ax2.bar(x2 + w / 2, m_hcm, w, label="TP.HCM", color=HCM, zorder=3)
    ax2.plot(x2, m_tot, color=TOT, linestyle="--", linewidth=2.3, marker="o", markersize=6,
             markerfacecolor="#FFFFFF", markeredgewidth=2, label="Mức tổng toàn hệ", zorder=4)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(m_labels, fontsize=10.5, fontweight="bold")
    ax2.set_ylim(0, 114)
    ax2.set_yticks([0, 20, 40, 60, 80, 100])
    ax2.set_yticklabels(["0%", "20%", "40%", "60%", "80%", "100%"])
    for bar, col in ((b3, HN), (b4, HCM)):
        for rect in bar:
            v = rect.get_height()
            ax2.text(rect.get_x() + rect.get_width() / 2, v + 2.4, f"{v:.1f}%",
                     ha="center", va="bottom", fontsize=9.2, fontweight="bold", color=col,
                     bbox=dict(facecolor=CARD, edgecolor="none", pad=0.8), zorder=6)
    ax2.legend(loc="upper left", frameon=False, ncol=3, fontsize=9.8, bbox_to_anchor=(0, 1.09))

    slide1_path = SLIDES_DIR / f"slide_1_overview_{week_code}.png"
    fig1.savefig(slide1_path, dpi=130, facecolor=BG)
    plt.close(fig1)

    # =====================================================================
    # SLIDE 2: ĐIỂM NÓNG LỚP BÁO ĐỘNG & ĐƯỜNG CONG NĂNG LỰC KS25-CNTT
    # =====================================================================
    fig2 = plt.figure(figsize=(14.4, 8.2), dpi=130, facecolor=BG)

    _card_box(fig2, 0.02, 0.885, 0.96, 0.095, fc=HCM, ec=HCM, lw=0)
    fig2.text(0.038, 0.945, f"BÁO CÁO TUẦN HỆ DÀI HẠN PTIT ({week_code}) — SLIDE 2/2: ĐIỂM NÓNG RỦI RO & NĂNG LỰC",
              fontsize=15.5, fontweight="bold", color="#FFFFFF", va="center")
    fig2.text(0.038, 0.908, "Nhận diện Top lớp cần cứu điểm ngay (tách rõ CNTT / QTKD) & Điểm gãy năng lực Backend khóa KS25",
              fontsize=10.5, color="#FFE4E6", va="center")

    # Left Card: Top 6 lowest pass-forecast classes
    _card_box(fig2, 0.02, 0.035, 0.47, 0.825)
    fig2.text(0.036, 0.828, "3. Top 6 lớp dự báo qua môn thấp nhất (kèm chuẩn 80.3%)",
              fontsize=12.5, fontweight="bold", color=TEXT, va="center")
    fig2.text(0.036, 0.800, "Màu Đỏ = TP.HCM · Màu Xanh Navy = Hà Nội · Ghi rõ khối ngành CNTT / QTKD",
              fontsize=9.5, color=SUBTLE, va="center")

    ax3 = fig2.add_axes([0.185, 0.105, 0.285, 0.655])
    _style_ax(ax3)
    ax3.grid(axis="y", visible=False)
    ax3.grid(axis="x", color=GRID, linestyle="--", linewidth=0.8, alpha=0.8)

    hot6 = sorted(classes, key=lambda c: c["pass"])[:6]
    hot6_rev = list(reversed(hot6))
    y3 = np.arange(len(hot6_rev))
    lbls3 = [f"{c['cls']}\n({c['ma']} · {c['course']})" for c in hot6_rev]
    vals3 = [c["pass"] for c in hot6_rev]
    cols3 = [HCM if c["ca"] == "HCM" else HN for c in hot6_rev]
    bars3 = ax3.barh(y3, vals3, height=0.58, color=cols3, zorder=3)
    ax3.axvline(o_all["pass"], color=TOT, linestyle="--", linewidth=2.0, zorder=2)
    ax3.text(o_all["pass"], len(hot6_rev) - 0.35, f"TB toàn hệ: {o_all['pass']:.1f}%",
             fontsize=9.2, fontweight="bold", color=TOT, ha="center", va="center",
             bbox=dict(facecolor="#ECFDF5", edgecolor=TOT, boxstyle="round,pad=0.25", lw=0.8), zorder=6)
    ax3.set_yticks(y3)
    ax3.set_yticklabels(lbls3, fontsize=9.8, fontweight="bold")
    ax3.set_xlim(0, 112)
    ax3.set_xticks([0, 20, 40, 60, 80, 100])
    ax3.set_xticklabels(["0%", "20%", "40%", "60%", "80%", "100%"])
    for rect, c in zip(bars3, hot6_rev):
        v = rect.get_width()
        ax3.text(v + 1.5, rect.get_y() + rect.get_height() / 2,
                 f"{v:.1f}% (ĐK: {c['elig']:.0f}%)",
                 ha="left", va="center", fontsize=9.2, fontweight="bold",
                 color=HCM if c["ca"] == "HCM" else HN,
                 bbox=dict(facecolor=CARD, edgecolor="none", pad=1.0), zorder=6)

    # Right Card: KS25-CNTT Subject Progression Curve (HN vs HCM)
    _card_box(fig2, 0.51, 0.035, 0.47, 0.825)
    fig2.text(0.526, 0.828, "4. Đường cong qua môn KS25-CNTT (Kỳ I → Kỳ II)",
              fontsize=12.5, fontweight="bold", color=TEXT, va="center")
    fig2.text(0.526, 0.800, "HCM dẫn đầu 5 môn nền tảng nhưng gãy mạnh ở Backend (Python 55.6% → FastAPI 44.3%)",
              fontsize=9.5, color=HCM, fontweight="bold", va="center")

    ax4 = fig2.add_axes([0.552, 0.135, 0.41, 0.615])
    _style_ax(ax4)
    ks25c = curves["KS25"]
    s_labels = ["Nhập môn\nCNTT", "Lập trình\nC", "HTML &\nCSS", "Java\nScript", "Cơ sở\ndữ liệu", "Python", "FastAPI"]
    x4 = np.arange(len(s_labels))
    y_hn = ks25c["hn"]
    y_hcm = ks25c["hcm"]
    y_avg = [round((a + b) / 2, 1) for a, b in zip(y_hn, y_hcm)]

    ax4.plot(x4, y_hn, color=HN, linewidth=3.0, marker="o", markersize=7, label="Hà Nội (%)", zorder=4)
    ax4.plot(x4, y_hcm, color=HCM, linewidth=3.0, marker="s", markersize=7, label="TP.HCM (%)", zorder=4)
    ax4.plot(x4, y_avg, color=TOT, linestyle="--", linewidth=2.0, label="Trung bình chung", zorder=3)
    # Highlight Backend drop zone
    ax4.axvspan(4.65, 6.35, color="#FEF2F2", alpha=0.75, zorder=1)
    ax4.text(5.5, 102, "Vùng gãy Backend", ha="center", va="center",
             fontsize=9.5, fontweight="bold", color=HCM,
             bbox=dict(boxstyle="round,pad=0.3", facecolor="#FFE4E6", edgecolor=HCM, lw=0.8))

    for i in range(len(x4)):
        vh, vc = y_hn[i], y_hcm[i]
        # Smart non-overlapping label placement: higher goes above, lower goes below
        off_h = 4.2 if vh >= vc else -5.8
        off_c = 4.2 if vc > vh else -5.8
        if abs(vh - vc) < 5:
            off_h = 5.0 if vh >= vc else -6.5
            off_c = -6.5 if vh >= vc else 5.0
        ax4.text(x4[i], vh + off_h, f"{vh:.1f}%", ha="center", va="center", fontsize=9.0, fontweight="bold", color=HN,
                 bbox=dict(facecolor=CARD, edgecolor="none", pad=0.8), zorder=6)
        ax4.text(x4[i], vc + off_c, f"{vc:.1f}%", ha="center", va="center", fontsize=9.0, fontweight="bold", color=HCM,
                 bbox=dict(facecolor=CARD, edgecolor="none", pad=0.8), zorder=6)

    ax4.set_xticks(x4)
    ax4.set_xticklabels(s_labels, fontsize=9.8, fontweight="bold")
    ax4.set_ylim(18, 114)
    ax4.set_yticks([20, 40, 60, 80, 100])
    ax4.set_yticklabels(["20%", "40%", "60%", "80%", "100%"])
    ax4.legend(loc="upper left", frameon=False, ncol=3, fontsize=9.8, bbox_to_anchor=(0, 1.09))

    slide2_path = SLIDES_DIR / f"slide_2_risk_competency_{week_code}.png"
    fig2.savefig(slide2_path, dpi=130, facecolor=BG)
    plt.close(fig2)

    return slide1_path, slide2_path


if __name__ == "__main__":
    from pmo.exporters.build_ptit_dashboard_v2 import OUT_PAYLOAD, build_ptit_dashboard_v2
    if not OUT_PAYLOAD.exists():
        build_ptit_dashboard_v2()
    payload = json.loads(OUT_PAYLOAD.read_text(encoding="utf-8"))
    s1, s2 = render_ptit_weekly_slides(payload)
    print(f"OK SLIDE 1: {s1} ({s1.stat().st_size:,} bytes)")
    print(f"OK SLIDE 2: {s2} ({s2.stat().st_size:,} bytes)")
