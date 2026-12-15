"""Modular report builders split from monolithic build_4_ai_qldt_reports.py for token efficiency."""
from pmo.reports.bc02_hoc_vu import build_report1_data, write_report1_html
from pmo.reports.bc03_du_bao import build_report2_data, write_report2_excel, write_report2_html
from pmo.reports.bc05_kpi_worklane import build_report3_data, write_report3_html
from pmo.reports.bc06_mentor_ngan_han import build_report4_data, write_report4_html


def run_all() -> None:
    d1 = build_report1_data()
    write_report1_html(d1)
    d2 = build_report2_data()
    write_report2_html(d2)
    write_report2_excel(d2)
    d3 = build_report3_data()
    write_report3_html(d3)
    d4 = build_report4_data()
    write_report4_html(d4)
