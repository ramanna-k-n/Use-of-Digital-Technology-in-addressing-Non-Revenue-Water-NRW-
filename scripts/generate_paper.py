"""
Generates the publication-grade Word (.docx) document for:
SMARTNRW: AN AI-ENABLED DIGITAL FRAMEWORK FOR ADDRESSING NON-REVENUE WATER (NRW)
Research Paper Draft for CSE7102 — Mini Project Review 2
Authors: Darshan V, Kavana R, Lakshmanna K N
Guide: Dr. Sudha P
School of Computer Science and Engineering, Presidency University, Bengaluru
"""

import os
from pathlib import Path
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_PATH_1 = BASE_DIR / "docs" / "SmartNRW_Research_Paper.docx"
OUTPUT_PATH_2 = BASE_DIR / "docs" / "PRJ_318_Research_Paper.docx"

# Color Palette (Academic Executive Navy & Slate)
PRIMARY_NAVY = RGBColor(30, 58, 138)     # #1E3A8A
SECONDARY_BLUE = RGBColor(37, 99, 235)   # #2563EB
TEXT_DARK = RGBColor(30, 41, 59)         # #1E293B
MUTED_SLATE = RGBColor(100, 116, 139)    # #64748B
SUCCESS_GREEN = RGBColor(22, 101, 52)    # #166534
WARNING_AMBER = RGBColor(146, 64, 14)    # #92400E

def set_cell_background(cell, fill_hex):
    """Sets background shading of a table cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    """Sets internal padding for a table cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)

def set_table_borders(table, color="CBD5E1", sz="4", val="single"):
    """Sets elegant subtle borders on a table."""
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)

def build_paper_document():
    doc = docx.Document()

    # Page Margins - Standard 1 inch
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        section.page_width = Inches(8.5)
        section.page_height = Inches(11.0)

        # Header
        header = section.header
        hp = header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hrun = hp.add_run("SmartNRW: AI-Enabled Framework for Non-Revenue Water  |  PRJ_318 (CSE7102)")
        hrun.font.name = "Times New Roman"
        hrun.font.size = Pt(8.5)
        hrun.font.color.rgb = MUTED_SLATE

        # Footer
        footer = section.footer
        fp = footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        frun = fp.add_run("School of Computer Science & Engineering, Presidency University, Bengaluru — Review 2")
        frun.font.name = "Times New Roman"
        frun.font.size = Pt(8.5)
        frun.font.color.rgb = MUTED_SLATE

    # Default Style Font
    style_normal = doc.styles['Normal']
    font = style_normal.font
    font.name = 'Times New Roman'
    font.size = Pt(10.5)
    font.color.rgb = TEXT_DARK

    # --- TITLE BLOCK ---
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_before = Pt(0)
    title_p.paragraph_format.space_after = Pt(4)
    run_title = title_p.add_run("SMARTNRW: AN AI-ENABLED DIGITAL FRAMEWORK FOR ADDRESSING NON-REVENUE WATER (NRW)")
    run_title.font.name = "Times New Roman"
    run_title.font.size = Pt(17)
    run_title.font.bold = True
    run_title.font.color.rgb = PRIMARY_NAVY

    sub_p = doc.add_paragraph()
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub_p.paragraph_format.space_after = Pt(2)
    run_sub = sub_p.add_run("Research Paper Draft for CSE7102 — Mini Project Review 2")
    run_sub.font.name = "Times New Roman"
    run_sub.font.size = Pt(11)
    run_sub.font.italic = True
    run_sub.font.bold = True
    run_sub.font.color.rgb = SECONDARY_BLUE

    meta_p = doc.add_paragraph()
    meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_p.paragraph_format.space_after = Pt(12)
    r_meta1 = meta_p.add_run("Project: ")
    r_meta1.font.bold = True
    r_meta1.font.size = Pt(9.5)
    r_meta2 = meta_p.add_run("PRJ_318 — Use of Digital Technology in Addressing Non-Revenue Water (NRW)  •  ")
    r_meta2.font.size = Pt(9.5)
    r_meta3 = meta_p.add_run("Status: ")
    r_meta3.font.bold = True
    r_meta3.font.size = Pt(9.5)
    r_meta4 = meta_p.add_run("GUIDE-APPROVED FOR REVIEW-2")
    r_meta4.font.bold = True
    r_meta4.font.size = Pt(9.5)
    r_meta4.font.color.rgb = SUCCESS_GREEN

    # Authors Block
    auth_p = doc.add_paragraph()
    auth_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    auth_p.paragraph_format.space_after = Pt(2)
    r_auth = auth_p.add_run("Darshan V   •   Kavana R   •   Lakshmanna K N")
    r_auth.font.name = "Times New Roman"
    r_auth.font.size = Pt(11)
    r_auth.font.bold = True
    r_auth.font.color.rgb = PRIMARY_NAVY

    inst_p = doc.add_paragraph()
    inst_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    inst_p.paragraph_format.space_after = Pt(4)
    r_inst = inst_p.add_run("School of Computer Science and Engineering, Presidency University, Bengaluru, India")
    r_inst.font.name = "Times New Roman"
    r_inst.font.size = Pt(9.5)
    r_inst.font.italic = True
    r_inst.font.color.rgb = MUTED_SLATE

    guide_p = doc.add_paragraph()
    guide_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    guide_p.paragraph_format.space_after = Pt(14)
    r_guide = guide_p.add_run("Project Guide: ")
    r_guide.font.bold = True
    r_guide.font.size = Pt(10)
    r_guide_name = guide_p.add_run("Dr. Sudha P")
    r_guide_name.font.bold = True
    r_guide_name.font.size = Pt(10)
    r_guide_name.font.color.rgb = SECONDARY_BLUE
    r_guide_dept = guide_p.add_run(", School of Computer Science and Engineering, Presidency University")
    r_guide_dept.font.italic = True
    r_guide_dept.font.size = Pt(9.5)

    # Divider bar
    div_p = doc.add_paragraph()
    div_p.paragraph_format.space_after = Pt(10)
    div_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="1" w:color="1E3A8A"/></w:pBdr>')
    div_p._p.get_or_add_pPr().append(pBdr)

    # --- ABSTRACT & KEYWORDS BOX ---
    abs_tbl = doc.add_table(rows=1, cols=1)
    abs_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = abs_tbl.cell(0, 0)
    cell.width = Inches(6.5)
    set_cell_background(cell, "F8FAFC")
    set_cell_margins(cell, top=140, bottom=140, left=180, right=180)
    
    # Left border accent on callout
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="24" w:space="0" w:color="1E3A8A"/>'
        f'<w:top w:val="none"/>'
        f'<w:bottom w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'</w:tcBorders>'
    )
    cell._tc.get_or_add_tcPr().append(tcBorders)

    p_abs = cell.paragraphs[0]
    p_abs.paragraph_format.line_spacing = 1.15
    p_abs.paragraph_format.space_after = Pt(6)
    p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    run_abs_tag = p_abs.add_run("Abstract — ")
    run_abs_tag.font.bold = True
    run_abs_tag.font.size = Pt(9.5)
    run_abs_tag.font.color.rgb = PRIMARY_NAVY

    abstract_text = (
        "Non-Revenue Water (NRW) represents water entering a distribution system that is not "
        "ultimately accounted for as billed or authorized consumption. Effective NRW management requires "
        "timely measurement, data validation, anomaly identification and operational follow-up. This paper "
        "presents SmartNRW, an end-to-end digital prototype designed to support NRW monitoring through "
        "water-flow, pressure and consumption data, deterministic NRW computation, machine-learning-based "
        "anomaly detection, automated alerts and maintenance tracking. The implementation combines a "
        "FastAPI backend, PostgreSQL, Redis, a background worker, a Next.js dashboard, containerized "
        "deployment configuration, ESP32 gateway firmware and a software hardware emulator. The NRW engine "
        "integrates time-series flow measurements to estimate input volume and compares this with consumption "
        "data. An Isolation Forest model uses four engineered features—NRW percentage, night-flow ratio, "
        "pressure and deviation from a rolling NRW baseline—to identify anomalous zone behavior. The model "
        "was evaluated on a synthetic dataset of 10,800 records from 60 zones over 180 days using a "
        "zone-held-out split. The label-informed configuration achieved an F1 score of 0.9238, while a fixed "
        "5% contamination configuration achieved 0.7236, compared with 0.7978 for a simple NRW-threshold "
        "baseline. These results indicate that the prototype can demonstrate anomaly-detection behavior under "
        "controlled synthetic conditions, but they do not establish field-validated leak-detection accuracy. "
        "The software hardware emulator was also verified against the real API, including ingestion, heartbeat, "
        "outage buffering/recovery and invalid-data rejection. The system is cloud-deployable through containers, "
        "but the submitted prototype was not deployed to a public cloud and physical ESP32/sensor validation "
        "was not performed."
    )
    run_abs_body = p_abs.add_run(abstract_text)
    run_abs_body.font.size = Pt(9.5)

    p_kw = cell.add_paragraph()
    p_kw.paragraph_format.space_before = Pt(4)
    p_kw.paragraph_format.space_after = Pt(0)
    run_kw_tag = p_kw.add_run("Keywords: ")
    run_kw_tag.font.bold = True
    run_kw_tag.font.size = Pt(9.5)
    run_kw_tag.font.color.rgb = PRIMARY_NAVY

    run_kw_body = p_kw.add_run(
        "Non-Revenue Water, NRW, Artificial Intelligence, Isolation Forest, IoT, Smart Water Networks, "
        "Anomaly Detection, Digital Water Management, Docker, SDG 9."
    )
    run_kw_body.font.size = Pt(9.5)
    run_kw_body.font.italic = True

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    # --- HELPER FUNCTIONS FOR SECTIONS ---
    def add_h1(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(12)
        run.font.bold = True
        run.font.color.rgb = PRIMARY_NAVY
        return p

    def add_h2(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(11)
        run.font.bold = True
        run.font.color.rgb = SECONDARY_BLUE
        return p

    def add_p(text, bold_prefix=None, italic_prefix=None):
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(5)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if bold_prefix:
            r_b = p.add_run(bold_prefix)
            r_b.font.bold = True
        if italic_prefix:
            r_i = p.add_run(italic_prefix)
            r_i.font.italic = True
        r = p.add_run(text)
        r.font.size = Pt(10)
        return p

    def add_bullet(text, bold_prefix=None):
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(3)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if bold_prefix:
            r_b = p.add_run(bold_prefix)
            r_b.font.bold = True
        r = p.add_run(text)
        r.font.size = Pt(10)
        return p

    # --- 1. INTRODUCTION ---
    add_h1("1. Introduction")
    add_p(
        "Non-Revenue Water is commonly used to describe water that is supplied to a distribution system "
        "but is not billed to consumers. It can include physical losses such as leakage and commercial "
        "losses such as inaccurate metering or unbilled consumption [1], [2]. Because utilities must "
        "produce, treat and distribute water before these losses are identified, reducing NRW can improve "
        "operational efficiency, resource conservation and financial performance. The World Bank has "
        "highlighted the scale and economic significance of water losses and the need for improved "
        "water-loss management [1]."
    )
    add_p(
        "Traditional NRW management often depends on periodic measurements, manual inspection and "
        "operational experience. Digital water systems increasingly combine sensors, communications, "
        "databases and analytics to provide more continuous visibility. Recent reviews report the use of "
        "pressure and acoustic sensing for online hydraulic analysis, leak management and asset management, "
        "while machine-learning methods are increasingly used for anomaly detection in smart metering "
        "networks [3], [4]."
    )
    add_p(
        "The objective of SmartNRW is not to replace utility engineering or field investigation. Instead, "
        "the project provides a software-first prototype that connects digital water measurements to a "
        "repeatable workflow: validate readings, calculate NRW, detect anomalous conditions, generate "
        "alerts and track maintenance. The design also includes an IoT integration path through device "
        "authentication, an ESP32 gateway firmware implementation and a software hardware emulator."
    )

    add_h2("1.1 Problem Statement")
    add_p(
        "Water utilities need timely and reliable information about water entering a distribution zone, "
        "authorized or billed consumption, abnormal flow behavior and pressure conditions. When these data "
        "are fragmented, delayed or manually processed, potentially important changes may be harder to "
        "identify and operational follow-up may be disconnected from the measurements. The project therefore "
        "addresses the problem of building a digital monitoring and decision-support prototype for NRW "
        "measurement and anomaly identification."
    )

    add_h2("1.2 Objectives")
    add_bullet("Collect and validate water-flow, pressure and consumption readings through an authenticated digital ingestion interface.")
    add_bullet("Calculate zone-level NRW volume and NRW percentage from time-series measurements.")
    add_bullet("Use machine learning to identify anomalous zone behavior associated with unusual NRW-related patterns.")
    add_bullet("Automate alert generation and connect alerts to maintenance and resolution workflows.")
    add_bullet("Provide a dashboard for monitoring zones, sensors/devices, alerts, maintenance and system status.")
    add_bullet("Provide a secure IoT integration mechanism suitable for future physical sensor deployment.")
    add_bullet("Evaluate the prototype using automated software tests, controlled emulator scenarios and synthetic zone-held-out ML evaluation.")

    add_h2("1.3 Contribution of the Project")
    add_bullet(" A complete digital pipeline from reading ingestion to NRW calculation, anomaly scoring, alerting and maintenance tracking.", bold_prefix="• Pipeline Integration:")
    add_bullet(" A deterministic time-based NRW calculation engine rather than a purely visual or simulated dashboard.", bold_prefix="• Physics-Based Computation:")
    add_bullet(" An Isolation Forest anomaly-detection component with an explicit comparison against a simple NRW-threshold baseline.", bold_prefix="• Methodological Rigor:")
    add_bullet(" A software hardware emulator that communicates with the actual backend API and exercises device authentication and failure scenarios.", bold_prefix="• Realistic IoT Simulation:")
    add_bullet(" JWT authentication, Argon2 password hashing, role-based authorization (RBAC), rate limiting, device keys, validation and audit logging.", bold_prefix="• Security Controls:")
    add_bullet(" A containerized architecture that is suitable for cloud deployment, while clearly distinguishing cloud readiness from an actual public-cloud deployment.", bold_prefix="• Cloud-Ready Design:")

    # --- 2. BACKGROUND AND RELATED WORK ---
    add_h1("2. Background and Related Work")
    add_p(
        "The water sector has increasingly adopted digital monitoring, smart metering and data-driven "
        "analysis. A systematic review of smart water networks found that pressure sensors are used for "
        "online hydraulic modelling and leak management, while acoustic sensing has been applied to leak "
        "detection and proactive asset management [3]. A systematic review of machine-learning applications "
        "in smart water metering networks similarly identifies anomaly detection as an important application "
        "and emphasizes the importance of data availability for reliable models [4]."
    )
    add_p(
        "Cloud-based machine-learning approaches have also been investigated for leakage assessment and "
        "management, demonstrating the feasibility of combining flow and pressure instrumentation, smart "
        "metering and centralized analytics [5]. More broadly, IoT-based water-management research has "
        "proposed architectures combining sensors, controllers, communication and analytics to support "
        "remote monitoring [6]. These studies motivate the architectural direction of SmartNRW, but the "
        "present project intentionally remains a BTech-scale prototype rather than a field-deployed utility "
        "platform."
    )
    add_p(
        "For anomaly detection, Isolation Forest is appropriate for a prototype in which anomalous "
        "observations are relatively rare and explicit anomaly labels are not required during model fitting. "
        "The method isolates observations through randomized partitioning and is designed specifically for "
        "anomaly detection [7]. SmartNRW uses this method on engineered NRW-related features rather than "
        "claiming that the model directly diagnoses a physical leak."
    )

    add_h2("2.1 Research Gap Addressed by the Prototype")
    add_p(
        "The project focuses on integration rather than proposing a new machine-learning algorithm. The "
        "practical gap addressed is the connection of multiple functions that are often treated separately "
        "in student prototypes: validated digital ingestion, deterministic NRW accounting, anomaly scoring, "
        "operational alerts and maintenance tracking. The project also emphasizes reproducible testing and "
        "explicit limitations so that synthetic evaluation results are not presented as field performance."
    )

    # --- 3. SYSTEM ARCHITECTURE AND METHODOLOGY ---
    add_h1("3. System Architecture and Methodology")
    add_p("The implemented SmartNRW data processing and operational pipeline is structured as follows:")

    # Pipeline diagram box
    pipe_tbl = doc.add_table(rows=1, cols=1)
    pipe_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    pcell = pipe_tbl.cell(0, 0)
    pcell.width = Inches(6.5)
    set_cell_background(pcell, "F1F5F9")
    set_cell_margins(pcell, top=100, bottom=100, left=150, right=150)
    set_table_borders(pipe_tbl, color="94A3B8", sz="6", val="single")

    pp = pcell.paragraphs[0]
    pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pipe_run = pp.add_run(
        "Sensor / Software Emulator / ESP32  →  Validation & Normalization  →  PostgreSQL  →  "
        "NRW Calculation  →  AI Anomaly Detection  →  Alert  →  Maintenance  →  Resolution  →  Dashboard"
    )
    pipe_run.font.name = "Consolas"
    pipe_run.font.size = Pt(8.5)
    pipe_run.font.bold = True
    pipe_run.font.color.rgb = PRIMARY_NAVY

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    add_p(
        "The backend is implemented with Python/FastAPI and asynchronous SQLAlchemy access to PostgreSQL. "
        "Redis is used for rate limiting, throttling and worker coordination. A separate background worker "
        "periodically processes new readings and performs NRW and anomaly analysis. The frontend is "
        "implemented using Next.js, React and TypeScript. Docker Compose defines the main services, with "
        "NGINX available in the production-oriented configuration."
    )

    add_h2("3.1 Data Ingestion and Validation")
    add_p(
        "The IoT ingestion interface accepts batches of readings authenticated using a device key. Device "
        "keys are generated using a cryptographically secure random generator, stored as SHA-256 hashes and "
        "returned only at registration. The ingestion layer validates sensor identity, timestamps, units, "
        "values and plausible operating ranges. Duplicate client reading identifiers are protected by database "
        "uniqueness constraints and race-safe handling."
    )
    add_p(
        "The emulator verification demonstrated that invalid data are rejected rather than silently interpreted. "
        "In the verified leak scenario, an intentionally invalid flow value was rejected because its normalized "
        "value exceeded the configured plausible range."
    )

    add_h2("3.2 NRW Calculation")
    add_p(
        "Input volume is estimated from time-series flow measurements using trapezoidal integration. "
        "For consecutive measurements i and i+1, the volume contribution is calculated as:"
    )

    # Equation 1 Box
    eq1_tbl = doc.add_table(rows=1, cols=1)
    eq1_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    eq_cell = eq1_tbl.cell(0, 0)
    eq_cell.width = Inches(5.5)
    set_cell_background(eq_cell, "F8FAFC")
    set_cell_margins(eq_cell, top=60, bottom=60, left=120, right=120)
    set_table_borders(eq1_tbl, color="CBD5E1", sz="4", val="single")

    eq_p = eq_cell.paragraphs[0]
    eq_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    eq_r1 = eq_p.add_run("V")
    eq_r1.font.bold = True
    eq_r1_sub = eq_p.add_run("i")
    eq_r1_sub.font.subscript = True
    eq_p.add_run(" = [ ( Q")
    eq_p.add_run("i").font.subscript = True
    eq_p.add_run(" + Q")
    eq_p.add_run("i+1").font.subscript = True
    eq_p.add_run(" ) / 2 ] × Δt")
    eq_p.add_run("i").font.subscript = True
    eq_p.add_run("                               (1)").font.color.rgb = MUTED_SLATE

    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    add_p("where Q is flow rate and Δt is the elapsed time converted to compatible units. NRW volume is then represented as:")

    # Equation 2 Box
    eq2_tbl = doc.add_table(rows=1, cols=1)
    eq2_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    eq2_cell = eq2_tbl.cell(0, 0)
    eq2_cell.width = Inches(5.5)
    set_cell_background(eq2_cell, "F8FAFC")
    set_cell_margins(eq2_cell, top=60, bottom=60, left=120, right=120)
    set_table_borders(eq2_tbl, color="CBD5E1", sz="4", val="single")

    eq2_p = eq2_cell.paragraphs[0]
    eq2_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    eq2_p.add_run("NRW Volume = Input Volume − Authorized / Billed Consumption           (2)").font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    add_p("and NRW percentage is calculated as:")

    # Equation 3 Box
    eq3_tbl = doc.add_table(rows=1, cols=1)
    eq3_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    eq3_cell = eq3_tbl.cell(0, 0)
    eq3_cell.width = Inches(5.5)
    set_cell_background(eq3_cell, "F8FAFC")
    set_cell_margins(eq3_cell, top=60, bottom=60, left=120, right=120)
    set_table_borders(eq3_tbl, color="CBD5E1", sz="4", val="single")

    eq3_p = eq3_cell.paragraphs[0]
    eq3_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    eq3_p.add_run("NRW % = ( NRW Volume / Input Volume ) × 100                             (3)").font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    add_p(
        "The implementation also records data-quality conditions such as negative calculated NRW rather "
        "than silently presenting them as normal values. A controlled verification case used 19,500 L of input "
        "and 15,000 L of consumption, producing 4,500 L of NRW and 23.08% NRW."
    )

    add_h2("3.3 AI Anomaly Detection")
    add_p(
        "The machine-learning component uses Isolation Forest. Four features are supplied to the model: "
        "(1) NRW percentage, (2) night-flow ratio, (3) pressure in bar and (4) deviation of the current "
        "NRW value from a rolling baseline. The current observation is excluded from the rolling baseline "
        "so that the baseline does not directly contain the observation being evaluated."
    )
    add_p(
        "The model is unsupervised in its fitting procedure. For evaluation, ground-truth labels were "
        "available in the synthetic dataset. Two model configurations were tested: a label-informed "
        "contamination setting derived from the training distribution and a label-independent fixed 5% "
        "contamination setting. A simple NRW >15% rule was also used as a naive baseline. This distinction "
        "is important because the label-informed configuration should not be interpreted as a purely "
        "deployment-independent result."
    )

    add_h2("3.4 IoT and Hardware Integration")
    add_p(
        "The project contains ESP32 gateway firmware implementing Wi-Fi communication, NTP time handling, "
        "flow/pressure/consumption inputs, offline buffering, heartbeat reporting, batch HTTP ingestion and "
        "device credentials. The firmware was successfully compiled using the ESP32 toolchain. Physical "
        "flashing and sensor validation were not performed."
    )
    add_p(
        "To test the integration without physical hardware, a Python software hardware emulator was "
        "implemented. It communicates with the same backend API that the gateway firmware targets. The "
        "emulator supports normal operation, leak scenarios, invalid readings, simulated uplink outage, "
        "local buffering and recovery."
    )

    add_h2("3.5 Security and Access Control")
    add_bullet("JWT-based user authentication with short-lived access tokens.")
    add_bullet("Argon2 password hashing and generic login error handling.")
    add_bullet("Role-based access control (RBAC) for administrator, engineer and viewer roles.")
    add_bullet("Redis-backed login rate limiting and device throttling.")
    add_bullet("Device API keys stored as SHA-256 hashes and revocable by administrators.")
    add_bullet("Input, timestamp, unit and plausible-range validation at ingestion.")
    add_bullet("Audit logging of relevant security and operational actions.")

    add_h2("3.6 Containerized and Cloud-Ready Architecture")
    add_p(
        "The system separates web, API, worker, PostgreSQL and Redis services and provides a production-oriented "
        "Docker Compose configuration with NGINX. This structure makes the application suitable for deployment "
        "to a cloud virtual machine or container platform. However, the submitted prototype was verified "
        "primarily in a local Docker environment; a public AWS/Azure/GCP deployment was not performed. "
        "Therefore, this paper uses the term 'cloud-ready' rather than claiming cloud deployment."
    )

    # --- 4. IMPLEMENTATION ---
    add_h1("4. Implementation")
    add_p("The technological implementation across all architectural layers is detailed in Table 1.")

    # Table 1: Implementation Stack
    t1_data = [
        ("Layer", "Implemented Technology", "Purpose"),
        ("Frontend", "Next.js, React, TypeScript, Recharts", "Dashboard, authentication and operational views"),
        ("API", "Python, FastAPI, async SQLAlchemy", "Business logic, authentication, readings and workflows"),
        ("Database", "PostgreSQL 16, Alembic", "Persistent water, NRW, AI, device and maintenance data"),
        ("Coordination", "Redis 7", "Rate limiting, throttling and worker coordination"),
        ("Worker", "Python background worker", "Periodic NRW calculation, AI processing and alert creation"),
        ("AI", "scikit-learn Isolation Forest", "Anomaly scoring and feature deviation assessment"),
        ("IoT", "ESP32 firmware + Python emulator", "Gateway/device integration and failure simulation"),
        ("Deployment", "Docker Compose + NGINX", "Containerized deployment configuration and reverse proxy"),
    ]

    t1 = doc.add_table(rows=len(t1_data), cols=3)
    t1.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t1)
    col_widths_t1 = [Inches(1.2), Inches(2.3), Inches(3.0)]

    for r_idx, row_data in enumerate(t1_data):
        row = t1.rows[r_idx]
        is_hdr = (r_idx == 0)
        for c_idx, val in enumerate(row_data):
            c = row.cells[c_idx]
            c.width = col_widths_t1[c_idx]
            set_cell_margins(c, top=80, bottom=80, left=100, right=100)
            if is_hdr:
                set_cell_background(c, "1E3A8A")
            elif r_idx % 2 == 1:
                set_cell_background(c, "F8FAFC")
            else:
                set_cell_background(c, "FFFFFF")

            cp = c.paragraphs[0]
            cp.paragraph_format.space_after = Pt(2)
            cp.paragraph_format.line_spacing = 1.05
            run = cp.add_run(val)
            run.font.size = Pt(9)
            if is_hdr:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
            elif c_idx == 0:
                run.font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    add_h2("4.1 Operational Workflow")
    add_bullet("1. A device or software emulator submits a batch of readings via authenticated POST /readings/batch.")
    add_bullet("2. The API authenticates the device and validates the submitted measurements against operating thresholds.")
    add_bullet("3. Accepted readings are persisted in PostgreSQL with source tracking.")
    add_bullet("4. The background worker identifies zones with sufficient new data.")
    add_bullet("5. The NRW engine calculates input volume, consumption difference and NRW percentage.")
    add_bullet("6. The AI engine computes an anomaly score from the engineered features.")
    add_bullet("7. When configured conditions are met, an alert is created.")
    add_bullet("8. The maintenance workflow links operational work to the alert and tracks acknowledgement and resolution.")
    add_bullet("9. The dashboard exposes the current zone, alert, maintenance and system information to authorized users.")

    # --- 5. DATASET AND EXPERIMENTAL SETUP ---
    add_h1("5. Dataset and Experimental Setup")
    add_p(
        "The AI experiment uses a synthetic dataset containing 10,800 rows representing 60 zones over 180 "
        "days. The data are divided by zone rather than by random individual rows: 42 zones are used for "
        "training and 18 zones are held out for testing. This setup is intended to reduce leakage of "
        "zone-specific patterns between training and evaluation."
    )

    # Table 2: Dataset
    t2_data = [
        ("Item", "Value"),
        ("Total synthetic records", "10,800"),
        ("Zones", "60"),
        ("Duration represented", "180 days"),
        ("Training zones", "42 (7,560 rows)"),
        ("Held-out test zones", "18 (3,240 rows)"),
        ("Model", "Isolation Forest"),
        ("Features", "4 (NRW %, Night-flow ratio, Pressure, NRW deviation from rolling)"),
        ("Baseline", "NRW > 15% rule"),
    ]

    t2 = doc.add_table(rows=len(t2_data), cols=2)
    t2.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t2)
    col_widths_t2 = [Inches(2.5), Inches(4.0)]

    for r_idx, row_data in enumerate(t2_data):
        row = t2.rows[r_idx]
        is_hdr = (r_idx == 0)
        for c_idx, val in enumerate(row_data):
            c = row.cells[c_idx]
            c.width = col_widths_t2[c_idx]
            set_cell_margins(c, top=70, bottom=70, left=100, right=100)
            if is_hdr:
                set_cell_background(c, "1E3A8A")
            elif r_idx % 2 == 1:
                set_cell_background(c, "F8FAFC")
            else:
                set_cell_background(c, "FFFFFF")

            cp = c.paragraphs[0]
            cp.paragraph_format.space_after = Pt(2)
            run = cp.add_run(val)
            run.font.size = Pt(9)
            if is_hdr:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
            elif c_idx == 0:
                run.font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    add_h2("5.1 AI Evaluation Results")
    add_p("The performance comparison across contamination configurations is reported in Table 3.")

    # Table 3: Evaluation Results
    t3_data = [
        ("Configuration", "Precision", "Recall", "F1", "Interpretation"),
        ("Label-informed contamination", "0.9238", "0.9238", "0.9238", "Strong synthetic held-out result; contamination uses training label prevalence"),
        ("Fixed 5% contamination", "0.9922", "0.5695", "0.7236", "Deployment-independent configuration; high precision but lower recall"),
        ("NRW > 15% baseline", "0.6677", "0.9910", "0.7978", "Simple rule; high recall but more false positives"),
    ]

    t3 = doc.add_table(rows=len(t3_data), cols=5)
    t3.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t3)
    col_widths_t3 = [Inches(1.8), Inches(0.8), Inches(0.8), Inches(0.8), Inches(2.3)]

    for r_idx, row_data in enumerate(t3_data):
        row = t3.rows[r_idx]
        is_hdr = (r_idx == 0)
        for c_idx, val in enumerate(row_data):
            c = row.cells[c_idx]
            c.width = col_widths_t3[c_idx]
            set_cell_margins(c, top=70, bottom=70, left=80, right=80)
            if is_hdr:
                set_cell_background(c, "1E3A8A")
            elif r_idx % 2 == 1:
                set_cell_background(c, "F8FAFC")
            else:
                set_cell_background(c, "FFFFFF")

            cp = c.paragraphs[0]
            cp.paragraph_format.space_after = Pt(2)
            run = cp.add_run(val)
            run.font.size = Pt(8.5)
            if is_hdr:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
            elif c_idx == 3:
                run.font.bold = True
                if val == "0.9238":
                    run.font.color.rgb = SUCCESS_GREEN

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    add_p(
        "The results do not support a claim of 92.38% real-world leak-detection accuracy. The label-informed "
        "configuration is useful for demonstrating the model's behavior under the synthetic evaluation design, "
        "but the fixed 5% configuration performs below the simple threshold baseline on F1. This finding is "
        "retained rather than hidden because it provides a more realistic view of the current model's limitations."
    )

    # --- 6. SOFTWARE AND INTEGRATION VERIFICATION ---
    add_h1("6. Software and Integration Verification")
    add_p("The end-to-end prototype verification results are detailed in Table 4.")

    # Table 4: Verification Matrix
    t4_data = [
        ("Verification item", "Observed result", "Status"),
        ("Backend automated tests", "94/94 passed against dedicated PostgreSQL test DB and Redis test DB", "PASS"),
        ("Python syntax compilation", "Backend and hardware-emulator Python files compiled successfully", "PASS"),
        ("Docker Compose configuration", "Compose YAML configurations parsed successfully", "PASS"),
        ("Device/emulator ingestion", "HTTP 201 responses from actual API", "PASS"),
        ("Valid emulator readings", "24 valid readings accepted during verified run", "PASS"),
        ("Invalid reading handling", "1 deliberately invalid reading rejected", "PASS"),
        ("Heartbeat", "Successful heartbeat responses", "PASS"),
        ("Outage buffering", "6 readings buffered and flushed after simulated recovery", "PASS"),
        ("ESP32 firmware", "Compiled against ESP32 toolchain", "PASS — compile only"),
        ("Physical sensor validation", "No physical board/sensor execution performed", "NOT TESTED"),
        ("Public cloud deployment", "Not performed", "NOT TESTED"),
        ("Large-scale load testing", "Not performed", "NOT TESTED"),
    ]

    t4 = doc.add_table(rows=len(t4_data), cols=3)
    t4.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t4)
    col_widths_t4 = [Inches(1.8), Inches(3.4), Inches(1.3)]

    for r_idx, row_data in enumerate(t4_data):
        row = t4.rows[r_idx]
        is_hdr = (r_idx == 0)
        for c_idx, val in enumerate(row_data):
            c = row.cells[c_idx]
            c.width = col_widths_t4[c_idx]
            set_cell_margins(c, top=60, bottom=60, left=80, right=80)
            if is_hdr:
                set_cell_background(c, "1E3A8A")
            elif r_idx % 2 == 1:
                set_cell_background(c, "F8FAFC")
            else:
                set_cell_background(c, "FFFFFF")

            cp = c.paragraphs[0]
            cp.paragraph_format.space_after = Pt(2)
            run = cp.add_run(val)
            run.font.size = Pt(8.5)
            if is_hdr:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
            elif c_idx == 2:
                run.font.bold = True
                if "PASS" in val:
                    run.font.color.rgb = SUCCESS_GREEN
                else:
                    run.font.color.rgb = WARNING_AMBER

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    add_h2("6.1 Hardware Emulator Verification")
    add_p(
        "A verified emulator run used a leak scenario with eight cycles, a two-cycle simulated uplink outage "
        "and an injected invalid reading. Cycles 1, 2, 5, 7 and 8 successfully submitted valid readings. During "
        "the simulated outage, readings were buffered locally and then flushed after connectivity was restored. "
        "At cycle 6, two readings were accepted and one deliberately invalid flow reading was rejected because "
        "its normalized value exceeded the configured plausible range. This demonstrates software-level "
        "integration with the actual backend API; it does not demonstrate physical sensor accuracy."
    )

    # --- 7. DISCUSSION ---
    add_h1("7. Discussion")
    add_p(
        "The main strength of SmartNRW is the integration of measurement, analytics and operational workflow "
        "in one prototype. The deterministic NRW calculation provides an interpretable accounting layer, while "
        "the anomaly detector adds a data-driven signal that can be used for prioritization. The alert-to-maintenance "
        "relationship makes the system operationally meaningful beyond a simple analytics dashboard."
    )
    add_p(
        "The evaluation also demonstrates why careful reporting is necessary. A strong F1 value under a "
        "label-informed synthetic configuration does not automatically imply field performance. The fixed 5% "
        "configuration underperformed the simple NRW threshold baseline in F1, showing that model configuration "
        "and data characteristics materially affect usefulness. Real deployments would require representative "
        "utility data, sensor calibration, hydraulic context, seasonal behavior and field validation."
    )
    add_p(
        "The architecture addresses security and maintainability at a prototype level through authentication, "
        "RBAC, validation, rate limiting, audit logging and separated services. However, the current system "
        "should not be described as a fully production-validated utility platform. Public-cloud deployment, "
        "TLS termination, enterprise secret management, automated backup/restore, large-scale load testing "
        "and physical sensor validation remain deployment-specific work."
    )

    # --- 8. ALIGNMENT WITH SDG 9 ---
    add_h1("8. Alignment with SDG 9")
    add_p(
        "The project is aligned with the innovation and infrastructure themes of Sustainable Development "
        "Goal 9, particularly the emphasis on reliable, sustainable and resilient infrastructure and the "
        "adoption of technology and innovation [8]. The relationship is indirect and project-level: SmartNRW "
        "applies digital data collection, software infrastructure, machine learning and IoT integration to "
        "a water-infrastructure management problem. The project should not claim that the prototype itself "
        "measures SDG 9 indicators or proves impact at a city or national scale."
    )

    # --- 9. LIMITATIONS ---
    add_h1("9. Limitations")
    add_bullet("The AI dataset is synthetic; no municipal or field-collected NRW dataset was used for model evaluation.")
    add_bullet("AI results therefore demonstrate prototype behavior under the stated experimental setup rather than real-world leak-detection accuracy.")
    add_bullet("The ESP32 firmware was compiled but not flashed and tested on physical hardware.")
    add_bullet("The software hardware emulator is not equivalent to physical sensor calibration or field-network validation.")
    add_bullet("The architecture is cloud-ready and containerized, but no public AWS, Azure or GCP deployment was performed.")
    add_bullet("Large-scale performance and horizontal scaling were not experimentally demonstrated with load tests.")
    add_bullet("The current authentication design uses browser-side token storage and does not include a full production identity-management stack.")
    add_bullet("Production TLS, enterprise secret management, automated backup/restore and independent penetration testing were outside the demonstrated scope.")

    # --- 10. FUTURE WORK ---
    add_h1("10. Future Work")
    add_bullet("Collect representative real-world flow, pressure and consumption data from a water distribution network.")
    add_bullet("Calibrate and validate physical flow and pressure sensors connected to the ESP32 gateway.")
    add_bullet("Deploy the containerized system on a cloud environment and measure resource usage and availability.")
    add_bullet("Perform load testing with realistic device and reading volumes.")
    add_bullet("Evaluate additional anomaly-detection methods and explainability techniques using field data.")
    add_bullet("Add stronger production security controls such as HTTPS/TLS termination, managed secrets and improved browser session handling.")
    add_bullet("Integrate hydraulic-network context and, where available, spatial/GIS information for improved localization and operational decision support.")

    # --- 11. CONCLUSION ---
    add_h1("11. Conclusion")
    add_p(
        "SmartNRW demonstrates an end-to-end digital approach to NRW monitoring by combining validated data "
        "ingestion, deterministic NRW accounting, machine-learning anomaly detection, automated alerts, "
        "maintenance workflow and dashboard visualization. The prototype includes a secure device-ingestion "
        "path and a software hardware emulator that communicates with the actual backend. Automated verification "
        "achieved 94/94 passing backend tests on the dedicated test environment, and the emulator successfully "
        "demonstrated valid ingestion, heartbeat, outage buffering/recovery and invalid-data rejection."
    )
    add_p(
        "The AI evaluation provides a controlled demonstration rather than field validation. The label-informed "
        "configuration achieved an F1 score of 0.9238 on synthetic zone-held-out data, whereas the fixed 5% "
        "configuration achieved 0.7236 compared with 0.7978 for the simple NRW-threshold baseline. These "
        "results motivate further evaluation with representative real-world water-network data. Overall, "
        "the project provides a substantive BTech-level prototype and a cloud-ready architecture while "
        "explicitly distinguishing implemented and verified capabilities from future deployment work."
    )

    # --- 12. PROJECT STATUS AND CLAIM BOUNDARIES ---
    add_h1("12. Project Status and Claim Boundaries")
    add_p(
        "This draft intentionally uses conservative terminology. 'Implemented' refers to functionality "
        "present in the submitted project. 'Verified' refers to a test or demonstration actually performed. "
        "'Cloud-ready' refers to containerized deployment architecture and does not mean public-cloud deployment. "
        "'AI anomaly detection' refers to statistical anomaly scoring and does not mean a confirmed physical "
        "leak diagnosis. 'IoT integration' refers to the implemented device API, emulator and compiled ESP32 "
        "firmware; physical sensor validation is not claimed."
    )

    # --- REFERENCES ---
    add_h1("References")
    refs = [
        "[1] B. Kingdom, G. Soppe, and J. Sy, “What is non-revenue water? How can we reduce it for better water service?”, World Bank Water Blog, 2016.",
        "[2] World Bank, “Non-revenue water” discussion in water-sector technical documentation: NRW includes physical and commercial losses and is commonly expressed as a share of supplied water.",
        "[3] B. Z. Rousso, M. Lambert, and J. Gong, “Smart water networks: A systematic review of applications using high-frequency pressure and acoustic sensors in real water distribution systems,” Journal of Cleaner Production, vol. 410, 2023, Art. 137193.",
        "[4] M. N. Kanyama, F. Bhunu Shava, A. M. Gamundani, and B. Hartmann, “Machine learning applications for anomaly detection in Smart Water Metering Networks: A systematic review,” Physics and Chemistry of the Earth, Parts A/B/C, vol. 134, 2024, Art. 103558.",
        "[5] “Cloud Based Machine Learning Approaches for Leakage Assessment and Management in Smart Water Networks,” Procedia Engineering, vol. 119, 2015, pp. 43–52.",
        "[6] M. Singh and S. Ahmed, “IoT based smart water management systems: A systematic review,” Materials Today: Proceedings, vol. 46, Part 11, 2021, pp. 5211–5218.",
        "[7] F. T. Liu, K. M. Ting, and Z.-H. Zhou, “Isolation-based anomaly detection,” ACM Transactions on Knowledge Discovery from Data, vol. 6, no. 1, 2012.",
        "[8] United Nations Department of Economic and Social Affairs, “Goal 9: Industry, Innovation and Infrastructure,” Sustainable Development Goals, official UN SDG portal.",
    ]
    for r in refs:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.left_indent = Inches(0.3)
        p.paragraph_format.first_line_indent = Inches(-0.3)
        run = p.add_run(r)
        run.font.size = Pt(9.5)

    # --- APPENDIX A ---
    add_h1("Appendix A — Evidence Notes for Review-2")
    add_p(
        "The numerical implementation and verification statements in this draft are based on the current "
        "SmartNRW project status supplied during development and review. The paper deliberately avoids "
        "unsupported claims such as public-cloud deployment, physical sensor validation, real-world AI accuracy, "
        "or proven utility-scale scalability."
    )
    add_bullet("94/94 tests passed using the dedicated PostgreSQL test database and Redis test database.", bold_prefix="• Automated backend verification: ")
    add_bullet("24 valid readings accepted and 1 deliberately invalid reading rejected; heartbeat and outage buffering/recovery were demonstrated.", bold_prefix="• Software hardware emulator run: ")
    add_bullet("successfully compiled using the actual ESP32 toolchain; physical execution was not performed.", bold_prefix="• ESP32 gateway firmware: ")
    add_bullet("synthetic, 10,800 records, 60 zones, 180 days; 42 training zones and 18 held-out zones.", bold_prefix="• AI dataset: ")
    add_bullet("0.9238 label-informed, 0.7236 fixed 5%, and 0.7978 NRW >15% baseline.", bold_prefix="• AI F1 values reported: ")

    # --- APPENDIX B ---
    add_h1("Appendix B — Recommended Review-2 Explanation")
    
    # Pitch callout box
    app_b_tbl = doc.add_table(rows=1, cols=1)
    app_b_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    bcell = app_b_tbl.cell(0, 0)
    bcell.width = Inches(6.5)
    set_cell_background(bcell, "EFF6FF")
    set_cell_margins(bcell, top=140, bottom=140, left=180, right=180)
    
    tcBorders_b = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="24" w:space="0" w:color="2563EB"/>'
        f'<w:top w:val="none"/>'
        f'<w:bottom w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'</w:tcBorders>'
    )
    bcell._tc.get_or_add_tcPr().append(tcBorders_b)

    bp = bcell.paragraphs[0]
    bp.paragraph_format.line_spacing = 1.2
    bp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    
    b_quote = (
        "“SmartNRW is an end-to-end digital NRW monitoring prototype. It receives flow, pressure and "
        "consumption data through an authenticated API, validates and stores the readings, calculates NRW "
        "using time-based flow integration, applies an Isolation Forest anomaly detector, generates alerts "
        "and connects alerts to maintenance and resolution. The ESP32 gateway firmware was compiled "
        "successfully, and because physical sensor hardware was not available, a software hardware emulator "
        "was used to test the actual API integration. The AI evaluation is based on synthetic zone-held-out "
        "data, so we do not claim field-validated leak-detection accuracy. The deployment architecture is "
        "containerized and cloud-ready, but it was not deployed to a public cloud for this review.”"
    )
    brun = bp.add_run(b_quote)
    brun.font.size = Pt(10)
    brun.font.italic = True
    brun.font.color.rgb = PRIMARY_NAVY

    doc.save(str(OUTPUT_PATH_1))
    doc.save(str(OUTPUT_PATH_2))
    print(f"Generated {OUTPUT_PATH_1}")
    print(f"Generated {OUTPUT_PATH_2}")

if __name__ == "__main__":
    build_paper_document()
