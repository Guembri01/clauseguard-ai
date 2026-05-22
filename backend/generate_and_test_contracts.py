from __future__ import annotations
"""
ClauseGuard AI - End-to-End Contract Upload & Analysis Test
Generates 8 realistic contract PDFs, uploads them, runs OCR + compliance analysis,
and prints full results for every contract x jurisdiction combination.
"""


import asyncio
import io
import json
import sys
import time
import textwrap
from typing import Any, Dict, List

# Force UTF-8 output on Windows so Unicode chars don't crash
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import httpx
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY

# --- Config ------------------------------------------------------------------
BASE = "http://localhost:8000/api/v1"
EMAIL = "admin@acme-legal.com"
PASSWORD = "SecurePass123!"

# All seeded jurisdictions
JURISDICTIONS = {
    "GDPR":  "11111111-1111-1111-1111-111111111111",
    "PDPA":  "22222222-2222-2222-2222-222222222222",
    "CCPA":  "33333333-3333-3333-3333-333333333333",
    "HIPAA": "44444444-4444-4444-4444-444444444444",
    "DORA":  "55555555-5555-5555-5555-555555555555",
}

# --- PDF Generator -----------------------------------------------------------
def _styles():
    s = getSampleStyleSheet()
    title  = ParagraphStyle("CgTitle",  parent=s["Title"],   fontSize=18, spaceAfter=6)
    h1     = ParagraphStyle("CgH1",     parent=s["Heading1"],fontSize=13, spaceAfter=4)
    h2     = ParagraphStyle("CgH2",     parent=s["Heading2"],fontSize=11, spaceAfter=3)
    body   = ParagraphStyle("CgBody",   parent=s["Normal"],  fontSize=10, spaceAfter=4, alignment=TA_JUSTIFY, leading=14)
    clause = ParagraphStyle("CgClause", parent=s["Normal"],  fontSize=9,  spaceAfter=3, leftIndent=20, leading=13)
    return title, h1, h2, body, clause


def make_pdf(title_text: str, sections: List[Dict[str, Any]]) -> bytes:
    """Generate a multi-section legal contract PDF and return bytes."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter,
                            leftMargin=1*inch, rightMargin=1*inch,
                            topMargin=1*inch, bottomMargin=1*inch)
    T, H1, H2, BODY, CLAUSE = _styles()
    story = []

    # Cover
    story.append(Paragraph(title_text.upper(), T))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#4f46e5")))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "This Agreement is entered into as of the Effective Date between the parties identified herein. "
        "Both parties agree to be bound by the terms and conditions set forth in this document.",
        BODY))
    story.append(Spacer(1, 0.15*inch))

    for sec in sections:
        story.append(Paragraph(sec["heading"], H1))
        if "intro" in sec:
            story.append(Paragraph(sec["intro"], BODY))
        for clause in sec.get("clauses", []):
            story.append(Paragraph(f"<b>{clause['num']}</b>  {clause['text']}", CLAUSE))
        story.append(Spacer(1, 0.1*inch))

    # Signature block
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
    story.append(Spacer(1, 0.1*inch))
    sig_data = [
        ["PARTY A", "PARTY B"],
        ["Signature: ____________________", "Signature: ____________________"],
        ["Name: ________________________", "Name: ________________________"],
        ["Title: _______________________", "Title: _______________________"],
        ["Date:  _______________________", "Date:  _______________________"],
    ]
    t = Table(sig_data, colWidths=[3*inch, 3*inch])
    t.setStyle(TableStyle([("FONTSIZE", (0,0), (-1,-1), 9),
                           ("TOPPADDING", (0,0), (-1,-1), 4)]))
    story.append(t)
    doc.build(story)
    return buf.getvalue()


# --- Contract Definitions ----------------------------------------------------
CONTRACTS = [
    # -- 1. NDA --------------------------------------------------------------
    {
        "title": "Mutual Non-Disclosure Agreement",
        "contract_type": "nda",
        "vendor_name": "TechCorp Solutions Ltd",
        "departments": "Legal,Business Development",
        "effective_date": "2026-01-01",
        "expiry_date": "2028-12-31",
        "sections": [
            {"heading": "1. Definition of Confidential Information",
             "intro": "For purposes of this Agreement, 'Confidential Information' means any data or information.",
             "clauses": [
                 {"num": "1.1", "text": "Confidential Information includes all technical, financial, business, and personal data disclosed by either party, including but not limited to trade secrets, customer lists, financial projections, product roadmaps, and proprietary algorithms."},
                 {"num": "1.2", "text": "Personal data processed under this agreement shall be treated in accordance with applicable data protection laws including the General Data Protection Regulation (GDPR) and the California Consumer Privacy Act (CCPA)."},
                 {"num": "1.3", "text": "Special categories of personal data (health data, biometric data) shall not be disclosed without explicit written consent and a Data Protection Impact Assessment (DPIA)."},
             ]},
            {"heading": "2. Obligations of Receiving Party",
             "clauses": [
                 {"num": "2.1", "text": "The Receiving Party shall use the Confidential Information solely for the Purpose and shall not disclose it to any third party without prior written consent of the Disclosing Party."},
                 {"num": "2.2", "text": "The Receiving Party shall implement appropriate technical and organisational measures to protect the Confidential Information, including encryption at rest and in transit, access controls, and audit logging."},
                 {"num": "2.3", "text": "In the event of a data breach or unauthorised disclosure, the Receiving Party shall notify the Disclosing Party within 72 hours of becoming aware, as required by GDPR Article 33."},
             ]},
            {"heading": "3. Data Protection and Privacy",
             "clauses": [
                 {"num": "3.1", "text": "Both parties agree to comply with all applicable data protection regulations, including GDPR, CCPA, and PDPA. Each party shall appoint a Data Protection Officer where required by law."},
                 {"num": "3.2", "text": "Personal data shall only be transferred to countries that provide an adequate level of protection as recognised by the European Commission, or under appropriate safeguards such as Standard Contractual Clauses."},
                 {"num": "3.3", "text": "Data subjects shall be provided with transparent information about processing activities and shall be able to exercise their rights including access, rectification, erasure, and portability."},
             ]},
            {"heading": "4. Term and Termination",
             "clauses": [
                 {"num": "4.1", "text": "This Agreement shall remain in effect for a period of three (3) years from the Effective Date unless earlier terminated by either party upon thirty (30) days written notice."},
                 {"num": "4.2", "text": "Upon termination, the Receiving Party shall promptly destroy or return all Confidential Information, including all copies and derivatives thereof."},
             ]},
            {"heading": "5. Limitation of Liability",
             "clauses": [
                 {"num": "5.1", "text": "Neither party shall be liable for any indirect, incidental, special, or consequential damages arising from the disclosure or use of Confidential Information, except in cases of wilful misconduct or gross negligence."},
                 {"num": "5.2", "text": "The total aggregate liability of either party under this Agreement shall not exceed the greater of EUR 100,000 or the fees paid in the preceding twelve months."},
             ]},
        ]
    },
    # -- 2. MSA ---------------------------------------------------------------
    {
        "title": "Master Services Agreement",
        "contract_type": "msa",
        "vendor_name": "CloudInfra Services Inc",
        "departments": "IT,Procurement,Legal",
        "effective_date": "2026-02-01",
        "expiry_date": "2029-01-31",
        "sections": [
            {"heading": "1. Services",
             "clauses": [
                 {"num": "1.1", "text": "Vendor shall provide cloud infrastructure services including compute, storage, networking, and managed databases as described in each Statement of Work (SOW) executed hereunder."},
                 {"num": "1.2", "text": "Vendor warrants that all services shall be performed in a professional and workmanlike manner, consistent with industry standards and best practices for ICT service providers."},
                 {"num": "1.3", "text": "Vendor shall maintain ISO 27001 certification and SOC 2 Type II compliance throughout the term of this Agreement and provide evidence upon request."},
             ]},
            {"heading": "2. Data Processing and Security",
             "clauses": [
                 {"num": "2.1", "text": "Vendor shall act as a data processor on behalf of Client and shall process personal data only on documented instructions from Client in accordance with GDPR Article 28."},
                 {"num": "2.2", "text": "Vendor shall implement appropriate technical and organisational security measures including: (a) encryption of data at rest using AES-256; (b) TLS 1.3 for data in transit; (c) multi-factor authentication for all administrative access; (d) regular penetration testing."},
                 {"num": "2.3", "text": "Sub-processors may only be engaged with prior written consent from Client. Vendor shall maintain an up-to-date list of sub-processors and notify Client of any intended changes, providing a minimum of 30 days notice."},
                 {"num": "2.4", "text": "In accordance with HIPAA requirements, Vendor agrees to execute a Business Associate Agreement (BAA) if any Protected Health Information (PHI) is processed under this Agreement."},
             ]},
            {"heading": "3. Digital Operational Resilience",
             "clauses": [
                 {"num": "3.1", "text": "Vendor acknowledges that Client is subject to the Digital Operational Resilience Act (DORA) and agrees to cooperate with Client's ICT risk management framework, including providing audit rights and participating in resilience testing."},
                 {"num": "3.2", "text": "Vendor shall maintain a documented business continuity plan and disaster recovery plan, with Recovery Time Objective (RTO) of 4 hours and Recovery Point Objective (RPO) of 1 hour for critical systems."},
                 {"num": "3.3", "text": "Vendor shall report any ICT-related incidents that materially impact service availability to Client within 2 hours of detection, with a full incident report within 24 hours."},
             ]},
            {"heading": "4. Subcontracting",
             "clauses": [
                 {"num": "4.1", "text": "Vendor shall not subcontract any material portion of the Services without prior written consent from Client. Any approved subcontractors shall be bound by obligations at least as stringent as those in this Agreement."},
                 {"num": "4.2", "text": "Vendor remains fully liable for the acts and omissions of its subcontractors. Client shall have the right to audit subcontractors on reasonable notice."},
             ]},
            {"heading": "5. Audit Rights",
             "clauses": [
                 {"num": "5.1", "text": "Client shall have the right, upon 30 days written notice, to audit Vendor's compliance with this Agreement, including security controls, data processing activities, and subcontractor management."},
                 {"num": "5.2", "text": "Vendor shall provide Client with annual third-party audit reports (e.g., SOC 2, ISO 27001 surveillance audit) and promptly remediate any findings."},
             ]},
            {"heading": "6. Termination and Exit",
             "clauses": [
                 {"num": "6.1", "text": "Either party may terminate this Agreement for cause upon 30 days written notice if the other party materially breaches any provision and fails to cure such breach within the notice period."},
                 {"num": "6.2", "text": "Upon termination, Vendor shall provide Client with an exit assistance period of up to 90 days, during which Vendor shall cooperate in transitioning services to Client or a replacement vendor. All Client data shall be returned in a portable format and securely deleted from Vendor systems within 30 days of transition completion."},
             ]},
        ]
    },
    # -- 3. SLA ---------------------------------------------------------------
    {
        "title": "Service Level Agreement - Platform Services",
        "contract_type": "sla",
        "vendor_name": "Nexus Platform Corp",
        "departments": "IT,Operations",
        "effective_date": "2026-03-01",
        "expiry_date": "2027-02-28",
        "sections": [
            {"heading": "1. Service Availability",
             "clauses": [
                 {"num": "1.1", "text": "Vendor guarantees 99.95% monthly uptime for the core platform, measured as (total minutes - downtime minutes) / total minutes x 100. Scheduled maintenance windows (maximum 4 hours per month) are excluded from uptime calculations."},
                 {"num": "1.2", "text": "In the event of a service outage exceeding 15 minutes, Vendor shall provide status updates every 30 minutes via the customer portal and designated email distribution list."},
             ]},
            {"heading": "2. Performance Metrics",
             "clauses": [
                 {"num": "2.1", "text": "API response time for standard queries shall not exceed 200ms at the 95th percentile. Batch processing jobs shall complete within 4 hours of submission during business hours."},
                 {"num": "2.2", "text": "Vendor shall provide monthly performance reports including uptime statistics, incident summaries, response time distributions, and capacity utilisation metrics."},
             ]},
            {"heading": "3. Incident Management",
             "clauses": [
                 {"num": "3.1", "text": "Critical (P1) incidents affecting core functionality shall be acknowledged within 15 minutes and resolved within 4 hours. High (P2) incidents shall be acknowledged within 1 hour and resolved within 8 hours."},
                 {"num": "3.2", "text": "All incidents shall be logged in the incident management system with full root cause analysis provided for P1 and P2 incidents within 5 business days of resolution."},
                 {"num": "3.3", "text": "ICT-related incidents shall be reported in accordance with DORA Article 17 requirements, including classification, notification timelines, and post-incident reviews."},
             ]},
            {"heading": "4. Data Protection in Transit",
             "clauses": [
                 {"num": "4.1", "text": "All data transmitted between Client and Vendor systems shall be encrypted using TLS 1.3 minimum. Vendor shall not use deprecated cryptographic protocols (SSL, TLS 1.0, TLS 1.1)."},
                 {"num": "4.2", "text": "Personal data of EU residents processed under this SLA is subject to GDPR requirements. Vendor shall complete a Data Processing Agreement addendum within 30 days of contract execution."},
             ]},
            {"heading": "5. Service Credits",
             "clauses": [
                 {"num": "5.1", "text": "If monthly uptime falls below 99.95%, Client shall receive service credits: 99.0%-99.95% = 10% credit; 95.0%-99.0% = 25% credit; below 95.0% = 50% credit of monthly fees."},
                 {"num": "5.2", "text": "Service credits are Client's sole and exclusive remedy for availability failures. Credits shall be applied to the next invoice and shall not be redeemable for cash."},
             ]},
        ]
    },
    # -- 4. EMPLOYMENT --------------------------------------------------------
    {
        "title": "Executive Employment Agreement",
        "contract_type": "employment",
        "vendor_name": "Acme Legal Group",
        "departments": "HR,Legal",
        "effective_date": "2026-04-01",
        "expiry_date": "2029-03-31",
        "sections": [
            {"heading": "1. Position and Duties",
             "clauses": [
                 {"num": "1.1", "text": "Employee is hired as Chief Technology Officer (CTO) and shall report directly to the Chief Executive Officer. Employee's primary responsibilities include technology strategy, engineering team leadership, and digital transformation initiatives."},
                 {"num": "1.2", "text": "Employee shall devote full business time and attention to the performance of duties and shall not engage in any other business activity that conflicts with Company's interests without prior written approval."},
             ]},
            {"heading": "2. Compensation and Benefits",
             "clauses": [
                 {"num": "2.1", "text": "Base salary of EUR 180,000 per annum, payable in equal monthly instalments. Salary shall be reviewed annually and may be increased at the discretion of the Board of Directors."},
                 {"num": "2.2", "text": "Employee is eligible for an annual performance bonus of up to 30% of base salary, subject to achievement of agreed KPIs and Company financial targets."},
                 {"num": "2.3", "text": "Employee shall be enrolled in the Company's health insurance plan, pension scheme (10% employer contribution), and equity incentive plan (0.5% fully diluted shares, 4-year vest with 1-year cliff)."},
             ]},
            {"heading": "3. Confidentiality and Data Protection",
             "clauses": [
                 {"num": "3.1", "text": "Employee acknowledges that in the course of employment, they will have access to personal data of employees, customers, and business partners. Employee agrees to process such data in strict accordance with GDPR, applicable national data protection laws, and Company's Data Protection Policy."},
                 {"num": "3.2", "text": "Employee shall not, during or after employment, disclose any Confidential Information to any third party without Company's written consent. This obligation survives termination of employment for a period of five (5) years."},
                 {"num": "3.3", "text": "Employee shall immediately report any suspected data breach or privacy incident to the Data Protection Officer and shall cooperate fully in any investigation."},
             ]},
            {"heading": "4. Intellectual Property",
             "clauses": [
                 {"num": "4.1", "text": "All inventions, developments, discoveries, software, algorithms, and works of authorship created by Employee in the course of employment are the exclusive property of the Company and are deemed works made for hire."},
                 {"num": "4.2", "text": "Employee agrees to execute all documents necessary to assign, perfect, or maintain Company's intellectual property rights in any jurisdiction worldwide."},
             ]},
            {"heading": "5. Non-Compete and Non-Solicitation",
             "clauses": [
                 {"num": "5.1", "text": "For a period of twelve (12) months following termination of employment, Employee shall not, directly or indirectly, engage in any business activity that competes with the Company's core business within the European Union."},
                 {"num": "5.2", "text": "For a period of eighteen (18) months following termination, Employee shall not solicit, recruit, or hire any employee or contractor of the Company."},
             ]},
            {"heading": "6. Termination",
             "clauses": [
                 {"num": "6.1", "text": "Either party may terminate this Agreement with six (6) months written notice. Company may terminate for cause (material breach, gross misconduct) without notice or compensation."},
                 {"num": "6.2", "text": "Upon termination, Employee shall return all Company property, delete all Company data from personal devices, and cooperate in transitioning responsibilities."},
             ]},
        ]
    },
    # -- 5. DATA PROCESSING AGREEMENT (DPA) ----------------------------------
    {
        "title": "Data Processing Agreement (DPA) - GDPR Article 28",
        "contract_type": "vendor",
        "vendor_name": "DataStream Analytics BV",
        "departments": "Legal,Compliance,IT",
        "effective_date": "2026-01-15",
        "expiry_date": "2028-01-14",
        "sections": [
            {"heading": "1. Subject Matter and Duration",
             "clauses": [
                 {"num": "1.1", "text": "This Data Processing Agreement governs the processing of personal data by Processor on behalf of Controller in connection with the Analytics Platform services, as required by Article 28 of the General Data Protection Regulation (GDPR) (EU) 2016/679."},
                 {"num": "1.2", "text": "The categories of data subjects include: employees of Controller, business contacts, website visitors, and customers. Categories of personal data include: name, email address, IP address, device identifiers, behavioural analytics data, and financial transaction data."},
             ]},
            {"heading": "2. Processor Obligations",
             "clauses": [
                 {"num": "2.1", "text": "Processor shall process personal data only on documented instructions from Controller, including with regard to transfers of personal data to third countries, unless required to do so by Union or Member State law."},
                 {"num": "2.2", "text": "Processor ensures that persons authorised to process the personal data have committed themselves to confidentiality or are under an appropriate statutory obligation of confidentiality."},
                 {"num": "2.3", "text": "Processor shall implement the technical and organisational measures specified in Annex II, taking into account the state of the art, the costs of implementation, the nature, scope, context and purposes of processing, and the risk to the rights and freedoms of natural persons."},
                 {"num": "2.4", "text": "Processor shall not engage another processor (sub-processor) without prior specific or general written authorisation of Controller. Where general written authorisation is given, Processor shall inform Controller of any intended changes regarding the addition or replacement of sub-processors."},
             ]},
            {"heading": "3. Data Subject Rights",
             "clauses": [
                 {"num": "3.1", "text": "Processor shall assist Controller in fulfilling its obligations to respond to requests from data subjects exercising their rights under Chapter III of GDPR, including right of access (Art. 15), rectification (Art. 16), erasure (Art. 17), restriction (Art. 18), portability (Art. 20), and objection (Art. 21)."},
                 {"num": "3.2", "text": "Processor shall notify Controller without undue delay after becoming aware of a personal data breach. Notification shall include: nature of the breach, categories and approximate number of data subjects concerned, likely consequences, and measures taken to address the breach, in accordance with Article 33 GDPR."},
             ]},
            {"heading": "4. International Data Transfers",
             "clauses": [
                 {"num": "4.1", "text": "Processor shall not transfer personal data to any country outside the European Economic Area (EEA) without Controller's prior written consent and the implementation of appropriate safeguards pursuant to Chapter V of GDPR."},
                 {"num": "4.2", "text": "Where transfers are made on the basis of Standard Contractual Clauses (SCCs), Processor shall conduct a Transfer Impact Assessment (TIA) and implement supplementary measures where necessary."},
                 {"num": "4.3", "text": "For personal data of California residents, Processor acknowledges its obligations as a Service Provider under the CCPA and agrees not to sell, share, retain, use or disclose personal information for any purpose other than providing the contracted services."},
             ]},
            {"heading": "5. Return and Deletion of Data",
             "clauses": [
                 {"num": "5.1", "text": "At the choice of Controller, Processor shall delete or return all personal data to Controller after the end of the provision of services, and delete existing copies unless Union or Member State law requires storage of the personal data."},
                 {"num": "5.2", "text": "Processor shall provide written certification of deletion within 30 days of the termination of processing activities."},
             ]},
        ]
    },
    # -- 6. HEALTHCARE VENDOR AGREEMENT (HIPAA) -------------------------------
    {
        "title": "Healthcare Technology Vendor Agreement with BAA",
        "contract_type": "vendor",
        "vendor_name": "MedTech Solutions LLC",
        "departments": "Healthcare,Legal,Compliance",
        "effective_date": "2026-02-15",
        "expiry_date": "2028-02-14",
        "sections": [
            {"heading": "1. Services and Scope",
             "clauses": [
                 {"num": "1.1", "text": "Vendor shall provide electronic health record (EHR) integration services, including patient data ingestion, clinical decision support, and interoperability with hospital information systems."},
                 {"num": "1.2", "text": "Vendor acknowledges that in the performance of services, it will create, receive, maintain, or transmit Protected Health Information (PHI) on behalf of Covered Entity and therefore qualifies as a Business Associate under HIPAA."},
             ]},
            {"heading": "2. Business Associate Agreement (BAA)",
             "clauses": [
                 {"num": "2.1", "text": "Vendor (Business Associate) agrees to not use or disclose PHI other than as permitted or required by this Agreement or as required by law, in accordance with 45 CFR S.164.504(e)(2)."},
                 {"num": "2.2", "text": "Vendor shall implement administrative safeguards as required by 45 CFR S.164.308, including: risk analysis, risk management programme, workforce training, access management procedures, and contingency planning."},
                 {"num": "2.3", "text": "Vendor shall implement physical safeguards as required by 45 CFR S.164.310, including facility access controls, workstation security policies, and device and media controls."},
                 {"num": "2.4", "text": "Vendor shall implement technical safeguards as required by 45 CFR S.164.312, including: unique user identification, emergency access procedures, automatic logoff, encryption and decryption of PHI, audit controls, and integrity controls."},
                 {"num": "2.5", "text": "Vendor shall report to Covered Entity any use or disclosure of PHI not provided for by this Agreement within 60 days of discovery, as required by 45 CFR S.164.410 and the HITECH Act breach notification requirements."},
             ]},
            {"heading": "3. Data Security Requirements",
             "clauses": [
                 {"num": "3.1", "text": "All PHI shall be encrypted at rest using FIPS 140-2 validated encryption modules and in transit using TLS 1.3. Encryption keys shall be managed using a dedicated Key Management Service (KMS) with annual key rotation."},
                 {"num": "3.2", "text": "Access to PHI shall be restricted on a minimum necessary basis. Role-based access controls (RBAC) shall be implemented, with quarterly access reviews and immediate deprovisioning upon staff departure."},
                 {"num": "3.3", "text": "Vendor shall maintain comprehensive audit logs of all access to and modifications of PHI for a minimum of six (6) years, as required by HIPAA retention requirements."},
             ]},
            {"heading": "4. Subcontractors",
             "clauses": [
                 {"num": "4.1", "text": "Vendor shall ensure that any subcontractors that create, receive, maintain, or transmit PHI on behalf of Vendor agree to the same restrictions, conditions, and requirements that apply to Vendor through a written Business Associate Agreement."},
             ]},
            {"heading": "5. Termination",
             "clauses": [
                 {"num": "5.1", "text": "Upon termination of this Agreement, Vendor shall return or destroy all PHI received from, or created or received by Vendor on behalf of Covered Entity. This provision also applies to PHI in the possession of subcontractors."},
                 {"num": "5.2", "text": "Covered Entity may terminate this Agreement immediately if Vendor has breached a material term of this Agreement and the breach is not curable, or if continued use of PHI would violate HIPAA."},
             ]},
        ]
    },
    # -- 7. FINANCIAL SERVICES / DORA -----------------------------------------
    {
        "title": "ICT Third-Party Service Provider Agreement - Financial Services",
        "contract_type": "vendor",
        "vendor_name": "FinTech Infrastructure Partners",
        "departments": "IT Risk,Legal,Compliance,Operations",
        "effective_date": "2026-03-15",
        "expiry_date": "2029-03-14",
        "sections": [
            {"heading": "1. ICT Services",
             "clauses": [
                 {"num": "1.1", "text": "Vendor shall provide core banking technology infrastructure services including payment processing systems, real-time gross settlement (RTGS) interfaces, and fraud detection platforms, as detailed in the Technical Specifications Appendix."},
                 {"num": "1.2", "text": "Client is a financial entity subject to the Digital Operational Resilience Act (DORA) Regulation (EU) 2022/2554. Vendor acknowledges this regulatory context and agrees to cooperate fully with Client's digital operational resilience requirements."},
             ]},
            {"heading": "2. ICT Risk Management (DORA Article 6)",
             "clauses": [
                 {"num": "2.1", "text": "Vendor shall maintain a sound, comprehensive, and well-documented ICT risk management framework as required by DORA Article 6, including identification, classification, and documentation of ICT assets and their interdependencies."},
                 {"num": "2.2", "text": "Vendor shall implement protection and prevention measures, detection mechanisms, response and recovery procedures, and post-incident learning processes in accordance with DORA Articles 9-11."},
             ]},
            {"heading": "3. Incident Reporting (DORA Article 17)",
             "clauses": [
                 {"num": "3.1", "text": "Vendor shall notify Client of any ICT-related incident that has or may have an impact on the services provided within 2 hours of detection. Initial notification shall be followed by a detailed incident report within 24 hours and a final root cause report within 5 business days."},
                 {"num": "3.2", "text": "Vendor shall classify incidents in accordance with DORA Article 17 criteria including: number of clients affected, duration of impact, geographic spread, criticality of affected services, and financial impact."},
                 {"num": "3.3", "text": "Vendor shall maintain a register of all ICT-related incidents and shall provide Client with quarterly incident trend reports and annual ICT risk assessments."},
             ]},
            {"heading": "4. Digital Operational Resilience Testing (DORA Article 25)",
             "clauses": [
                 {"num": "4.1", "text": "Vendor shall participate in Client's digital operational resilience testing programme, including basic testing (vulnerability assessments, network security tests, gap analyses, physical security reviews) on an annual basis."},
                 {"num": "4.2", "text": "Vendor agrees to cooperate with Threat-Led Penetration Testing (TLPT) exercises conducted by or on behalf of Client under the TIBER-EU framework, as required by DORA Article 26 for significant ICT third-party providers."},
             ]},
            {"heading": "5. Contract Requirements (DORA Article 30)",
             "clauses": [
                 {"num": "5.1", "text": "This Agreement includes all mandatory contractual elements required by DORA Article 30, including: a full description of services, service levels with quantitative and qualitative performance targets, data location clauses restricting processing to approved jurisdictions, audit and inspection rights, and termination rights with adequate notice."},
                 {"num": "5.2", "text": "Client shall have the right to conduct audits of Vendor's ICT systems and controls, either directly or through a designated third-party auditor, upon 30 days written notice. Emergency audits may be conducted with 48 hours notice in the event of a material incident."},
                 {"num": "5.3", "text": "Sub-contracting of critical or important ICT functions requires prior written consent from Client and is subject to the same contractual requirements imposed on Vendor under this Agreement, in accordance with DORA Article 28."},
             ]},
            {"heading": "6. Data Location and Sovereignty",
             "clauses": [
                 {"num": "6.1", "text": "All personal data and financial transaction data shall be processed and stored exclusively within the European Economic Area (EEA), unless Client provides prior written consent for specific cross-border transfers."},
                 {"num": "6.2", "text": "Vendor shall promptly notify Client of any legal demand from a third-country authority to access Client data and shall challenge such demands through available legal mechanisms before complying."},
             ]},
        ]
    },
    # -- 8. SOFTWARE LICENSE ---------------------------------------------------
    {
        "title": "Enterprise Software License and Support Agreement",
        "contract_type": "license",
        "vendor_name": "Innovate Software GmbH",
        "departments": "IT,Legal,Finance",
        "effective_date": "2026-01-01",
        "expiry_date": "2030-12-31",
        "sections": [
            {"heading": "1. License Grant",
             "clauses": [
                 {"num": "1.1", "text": "Licensor hereby grants to Licensee a non-exclusive, non-transferable, worldwide license to install, use, and operate the Software for Licensee's internal business purposes only, for the number of named users specified in the Order Form."},
                 {"num": "1.2", "text": "Licensee shall not: (a) sublicense, sell, resell, transfer, or assign the Software; (b) reverse engineer, decompile or disassemble the Software; (c) create derivative works based on the Software without prior written consent."},
             ]},
            {"heading": "2. Data Processing and Privacy",
             "clauses": [
                 {"num": "2.1", "text": "Licensor's Software processes personal data of Licensee's employees and customers. Licensor acts as a data processor and has implemented privacy-by-design principles in accordance with GDPR Article 25 and the California Consumer Privacy Act (CCPA) requirements."},
                 {"num": "2.2", "text": "Licensor shall provide a Data Processing Agreement (DPA) as an addendum to this Agreement. The DPA shall govern all processing of personal data by Licensor on behalf of Licensee."},
                 {"num": "2.3", "text": "Licensee retains full ownership of all data processed through the Software. Licensor shall not use Licensee data for any purpose other than providing the licensed services, and shall not sell or share data with third parties."},
                 {"num": "2.4", "text": "The Software includes tools enabling Licensee to respond to data subject requests including export, correction, and deletion of personal data, supporting compliance with GDPR Articles 15-21 and CCPA Section 1798.100-1798.150."},
             ]},
            {"heading": "3. Security and Compliance",
             "clauses": [
                 {"num": "3.1", "text": "Licensor warrants that the Software has been developed following secure development lifecycle (SDLC) practices and has been independently assessed for compliance with OWASP Top 10 security standards."},
                 {"num": "3.2", "text": "Licensor shall provide security patches for critical vulnerabilities within 48 hours of public disclosure and shall maintain a vulnerability disclosure programme."},
             ]},
            {"heading": "4. Support and Maintenance",
             "clauses": [
                 {"num": "4.1", "text": "Licensor shall provide standard support services including bug fixes, security patches, minor feature updates, and access to the support portal during business hours (09:00-18:00 CET, Monday-Friday)."},
                 {"num": "4.2", "text": "Premium support is available 24/7/365 for P1 incidents with 1-hour response SLA. Licensor shall provide a named technical account manager for premium support customers."},
             ]},
            {"heading": "5. Intellectual Property Indemnification",
             "clauses": [
                 {"num": "5.1", "text": "Licensor shall defend, indemnify, and hold harmless Licensee against any third-party claims alleging that the Software infringes any patent, copyright, trademark, or trade secret, provided Licensee promptly notifies Licensor and cooperates in the defence."},
                 {"num": "5.2", "text": "If the Software is found or reasonably believed to infringe, Licensor shall, at its option: (a) procure the right to continue use; (b) modify the Software to be non-infringing; or (c) terminate the license and refund pre-paid fees."},
             ]},
            {"heading": "6. Limitation of Liability",
             "clauses": [
                 {"num": "6.1", "text": "Licensor's total aggregate liability under this Agreement shall not exceed the fees paid by Licensee in the twelve months preceding the claim. This limitation does not apply to liability for death or personal injury, gross negligence, wilful misconduct, or IP indemnification obligations."},
                 {"num": "6.2", "text": "Neither party shall be liable for any indirect, consequential, special, punitive or incidental damages, including loss of data, loss of profits, or business interruption, even if advised of the possibility of such damages."},
             ]},
        ]
    },
]


# --- API Helpers -------------------------------------------------------------
def login(client: httpx.Client) -> str:
    r = client.post(f"{BASE}/auth/login",
                    json={"email": EMAIL, "password": PASSWORD})
    r.raise_for_status()
    return r.json()["access_token"]


def upload_contract(client: httpx.Client, token: str, pdf_bytes: bytes, meta: dict) -> str:
    headers = {"Authorization": f"Bearer {token}"}
    files = {"file": (f"{meta['title']}.pdf", pdf_bytes, "application/pdf")}
    data = {
        "title": meta["title"],
        "contract_type": meta["contract_type"],
        "vendor_name": meta["vendor_name"],
        "departments": meta["departments"],
        "effective_date": meta["effective_date"],
        "expiry_date": meta["expiry_date"],
    }
    r = client.post(f"{BASE}/contracts", headers=headers, files=files, data=data, timeout=30)
    r.raise_for_status()
    return r.json()["id"]


def get_contract(client: httpx.Client, token: str, cid: str) -> dict:
    r = client.get(f"{BASE}/contracts/{cid}",
                   headers={"Authorization": f"Bearer {token}"}, timeout=10)
    r.raise_for_status()
    return r.json()


def get_clauses(client: httpx.Client, token: str, cid: str) -> list:
    r = client.get(f"{BASE}/contracts/{cid}/clauses",
                   headers={"Authorization": f"Bearer {token}"}, timeout=10)
    r.raise_for_status()
    return r.json().get("items", r.json() if isinstance(r.json(), list) else [])


def run_analysis(client: httpx.Client, token: str, cid: str, jur_id: str, jur_name: str) -> str:
    r = client.post(f"{BASE}/contracts/{cid}/analysis",
                    headers={"Authorization": f"Bearer {token}",
                             "Content-Type": "application/json"},
                    json={"jurisdiction_ids": [jur_id],
                          "run_name": f"{jur_name} Compliance Check"},
                    timeout=15)
    r.raise_for_status()
    return r.json()["id"]


def wait_analysis(client: httpx.Client, token: str, cid: str, run_id: str,
                  timeout_s: int = 120) -> dict:
    """Poll analysis run until completed or timeout."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            r = client.get(f"{BASE}/contracts/{cid}/analysis/{run_id}/gaps",
                           headers={"Authorization": f"Bearer {token}"}, timeout=10)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        time.sleep(3)
    return {}


def get_gaps(client: httpx.Client, token: str, cid: str, run_id: str) -> list:
    r = client.get(f"{BASE}/contracts/{cid}/analysis/{run_id}/gaps",
                   headers={"Authorization": f"Bearer {token}"}, timeout=10)
    if r.status_code != 200:
        return []
    data = r.json()
    return data.get("items", data if isinstance(data, list) else [])


# --- Async OCR processor -----------------------------------------------------
async def process_ocr(contract_id: str) -> int:
    from app.workers.ocr_tasks import _extract_contract_clauses_async
    await _extract_contract_clauses_async(contract_id)
    # Count clauses
    from sqlalchemy import select, func
    from app.database import AsyncSessionLocal
    from app.models.clause import ContractClause
    import uuid
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(func.count()).where(ContractClause.contract_id == uuid.UUID(contract_id))
        )
        return result.scalar() or 0


# --- Print helpers -----------------------------------------------------------
W = 90
SEP = "=" * W
SEP2 = "-" * W
RISK_ICON = {"critical": "[CRIT]", "high": "[HIGH]", "medium": "[MED]", "low": "[LOW]", None: "[ ]"}


def banner(text: str, char="="):
    pad = (W - len(text) - 2) // 2
    print(f"\n{char*pad} {text} {char*pad}")


def print_gap(i: int, gap: dict):
    risk = (gap.get("risk_level") or "").lower()
    icon = RISK_ICON.get(risk, "[ ]")
    print(f"  {i:2}. {icon} [{risk.upper():8}] {gap.get('rule_article','') or gap.get('article_ref','')}")
    desc = gap.get("description") or gap.get("gap_description") or ""
    for line in textwrap.wrap(desc, width=W-8):
        print(f"       {line}")
    suggestion = gap.get("redline_suggestion") or gap.get("suggestion") or ""
    if suggestion:
        print(f"       [!] {suggestion[:120]}{'...' if len(suggestion)>120 else ''}")


# --- Main --------------------------------------------------------------------
def main():
    print(SEP)
    print("  ClauseGuard AI - Full Contract Pipeline Test (8 contracts x 5 jurisdictions)")
    print(SEP)

    client = httpx.Client(timeout=30)

    # -- Login --------------------------------------------------------------
    print("\n[1/5] Authenticating...")
    token = login(client)
    print(f"      [OK] Token acquired")

    # -- Generate & Upload --------------------------------------------------
    print("\n[2/5] Generating PDFs and uploading contracts...")
    uploaded: List[Dict] = []
    for i, meta in enumerate(CONTRACTS, 1):
        pdf_bytes = make_pdf(meta["title"], meta["sections"])
        cid = upload_contract(client, token, pdf_bytes, meta)
        uploaded.append({"id": cid, **meta})
        print(f"      [{i:2}/{len(CONTRACTS)}] [OK] Uploaded  {meta['contract_type'].upper():12} "
              f"{meta['title'][:55]}  (id={cid[:8]}...)")

    # -- OCR Processing -----------------------------------------------------
    print(f"\n[3/5] Running OCR + GPT clause classification ({len(uploaded)} contracts)...")

    async def run_all_ocr(contracts):
        for i, c in enumerate(contracts, 1):
            print(f"      [{i:2}/{len(contracts)}] Processing  {c['title'][:55]}...", end=" ", flush=True)
            n = await process_ocr(c["id"])
            c["clause_count"] = n
            print(f"-> {n} clauses extracted")

    asyncio.run(run_all_ocr(uploaded))

    # -- Compliance Analysis ------------------------------------------------
    print(f"\n[4/5] Running compliance analysis ({len(uploaded)} contracts x {len(JURISDICTIONS)} jurisdictions)...")
    analysis_results: List[Dict] = []
    for c in uploaded:
        c["analyses"] = {}
        for jur_name, jur_id in JURISDICTIONS.items():
            try:
                run_id = run_analysis(client, token, c["id"], jur_id, jur_name)
                c["analyses"][jur_name] = {"run_id": run_id, "status": "queued"}
            except Exception as e:
                c["analyses"][jur_name] = {"run_id": None, "status": f"error: {e}"}

    # Wait for analyses (they run async in the backend)
    print("      Waiting for analysis runs to complete...")
    time.sleep(8)
    for c in uploaded:
        for jur_name, ana in c["analyses"].items():
            if ana["run_id"]:
                gaps = get_gaps(client, token, c["id"], ana["run_id"])
                ana["gaps"] = gaps
            else:
                ana["gaps"] = []

    # -- Print Full Results -------------------------------------------------
    print(f"\n[5/5] Results")
    print(SEP)

    total_gaps = 0
    critical_gaps = 0

    for c in uploaded:
        banner(f"{c['contract_type'].upper()} - {c['title'][:60]}", "-")
        print(f"  ID        : {c['id']}")
        print(f"  Vendor    : {c['vendor_name']}")
        print(f"  Departments: {c['departments']}")
        print(f"  Period    : {c['effective_date']} -> {c['expiry_date']}")
        print(f"  Clauses   : {c.get('clause_count', 0)} extracted by OCR+GPT")
        print()

        for jur_name, ana in c["analyses"].items():
            gaps = ana.get("gaps", [])
            total_gaps += len(gaps)
            critical_gaps += sum(1 for g in gaps if (g.get("risk_level") or "").lower() == "critical")

            risk_counts = {}
            for g in gaps:
                r = (g.get("risk_level") or "unknown").lower()
                risk_counts[r] = risk_counts.get(r, 0) + 1

            summary = "  ".join(f"{RISK_ICON.get(r,'[ ]')}{v} {r}" for r, v in sorted(risk_counts.items()))
            status = ana.get("status", "")

            print(f"  +- {jur_name:6}  {len(gaps):2} gap(s)  {summary or 'no gaps'}")

            if gaps:
                for idx, gap in enumerate(gaps[:5], 1):
                    print_gap(idx, gap)
                if len(gaps) > 5:
                    print(f"       ... and {len(gaps)-5} more gaps")
            elif "error" in status:
                print(f"       (!) {status}")
            else:
                print(f"       [OK] No compliance gaps detected")
            print(f"  +{'-'*(W-4)}")
        print()

    # -- Summary ------------------------------------------------------------
    print(SEP)
    print("  SUMMARY")
    print(SEP2)
    print(f"  Contracts uploaded      : {len(uploaded)}")
    print(f"  Jurisdictions checked   : {len(JURISDICTIONS)} ({', '.join(JURISDICTIONS.keys())})")
    print(f"  Total analyses          : {len(uploaded) * len(JURISDICTIONS)}")
    print(f"  Total compliance gaps   : {total_gaps}")
    print(f"  Critical gaps           : {critical_gaps}")
    print(f"  Total clauses extracted : {sum(c.get('clause_count',0) for c in uploaded)}")
    print(SEP)


if __name__ == "__main__":
    main()
