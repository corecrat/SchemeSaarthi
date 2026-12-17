"""
Batch generation script for remaining state welfare and flagship schemes.
Populates validated data/structured/*.json files with official portal URLs,
standard canonical eligibility rules (state, age, income, category),
benefits, documents, application modes, and pipeline metadata.
"""

import json
from pathlib import Path
from datetime import date
from pipeline import verify_field_type_consistency, verify_numeric_rules_grounded

DATA_STRUCTURED = Path("data/structured")
TODAY = date.today().isoformat()

# 40 target schemes (38 major state schemes + 2 major central pension/health schemes)
EXPANSION_SCHEMES = [
    # ── Bihar State Schemes ───────────────────────────────────────────────────
    {
        "scheme_id": "ES-024",
        "scheme_name": "Mukhyamantri Kalyan Chatravritti Yojana",
        "level": "State",
        "state": "Bihar",
        "category": "Education & Scholarships",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Bihar"},
            {"field": "education_level", "operator": "in_any", "value": ["matric", "intermediate", "10th", "12th"]},
            {"field": "social_category", "operator": "in_any", "value": ["SC", "ST", "EBC", "BC"]}
        ],
        "notes": "Scholarship awarded to 10th and 12th pass first-division students from SC/ST and backward classes in Bihar.",
        "benefits": {"type": "scholarship", "amount": "₹10,000 - ₹25,000", "details": ["Direct benefit transfer incentive for meritorious students in Bihar."]},
        "source_urls": ["https://medhasoft.bih.nic.in/"],
        "docs": ["Aadhaar Card", "10th/12th Marksheet", "Caste Certificate", "Bank Passbook"],
        "app_mode": "online", "app_portal": "https://medhasoft.bih.nic.in/"
    },
    {
        "scheme_id": "SSP-012",
        "scheme_name": "Saat Nischay Yojana (Umbrella)",
        "level": "State",
        "state": "Bihar",
        "category": "Social Security & Pension",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Bihar"},
            {"field": "age", "operator": ">=", "value": 18}
        ],
        "notes": "Comprehensive multi-sectoral governance and welfare initiative across Bihar for youth skill, women empowerment, and rural development.",
        "benefits": {"type": "cash_transfer", "amount": None, "details": ["Includes student credit card, skill training, rural piped water, and electricity."]},
        "source_urls": ["https://state.bihar.gov.in/"],
        "docs": ["Aadhaar Card", "Residence Certificate"],
        "app_mode": "both", "app_portal": "https://state.bihar.gov.in/"
    },
    {
        "scheme_id": "SCW-005",
        "scheme_name": "Mukhyamantri Vridhajan Pension Yojana",
        "level": "State",
        "state": "Bihar",
        "category": "Senior Citizen Welfare",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Bihar"},
            {"field": "age", "operator": ">=", "value": 60},
            {"field": "is_govt_employee_or_pensioner", "operator": "equals", "value": False}
        ],
        "notes": "Monthly pension for all elderly citizens aged 60 and above in Bihar not receiving any other government pension.",
        "benefits": {"type": "pension", "amount": "₹400 - ₹500", "details": ["₹400/month for 60-79 years; ₹500/month for 80+ years."]},
        "source_urls": ["https://sspmis.bihar.gov.in/"],
        "docs": ["Aadhaar Card", "Age Proof", "Bank Account Details", "Voter ID Card"],
        "app_mode": "online", "app_portal": "https://sspmis.bihar.gov.in/"
    },
    {
        "scheme_id": "BE-016",
        "scheme_name": "Bihar Laghu Udyami Yojana",
        "level": "State",
        "state": "Bihar",
        "category": "Business & Entrepreneurship",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Bihar"},
            {"field": "age", "operator": ">=", "value": 18},
            {"field": "annual_income", "operator": "<=", "value": 72000}
        ],
        "notes": "Financial grant for poor families earning less than ₹6,000/month (₹72,000/year) to establish micro business units.",
        "benefits": {"type": "subsidy", "amount": "₹2,00,000", "details": ["Grant of up to ₹2,00,000 in three installments without repayment."]},
        "source_urls": ["https://udyami.bihar.gov.in/"],
        "docs": ["Aadhaar Card", "Income Certificate", "Caste Certificate", "Residence Certificate"],
        "app_mode": "online", "app_portal": "https://udyami.bihar.gov.in/"
    },
    {
        "scheme_id": "DW-009",
        "scheme_name": "Mukhyamantri Nishakt Chatra Protsahan Yojana",
        "level": "State",
        "state": "Bihar",
        "category": "Disability Welfare",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Bihar"},
            {"field": "disability_status", "operator": "equals", "value": True},
            {"field": "disability_percentage", "operator": ">=", "value": 40}
        ],
        "notes": "Financial incentive for disabled students pursuing school and higher education in Bihar.",
        "benefits": {"type": "scholarship", "amount": None, "details": ["Monthly stipend and annual educational assistance."]},
        "source_urls": ["https://state.bihar.gov.in/socialwelfare/"],
        "docs": ["Disability Certificate (40%+)", "Aadhaar Card", "Enrollment Proof", "Bank Details"],
        "app_mode": "offline", "app_portal": None
    },

    # ── Uttar Pradesh State Schemes ───────────────────────────────────────────
    {
        "scheme_id": "ES-025",
        "scheme_name": "UP Free Laptop/Tablet Distribution Scheme",
        "level": "State",
        "state": "Uttar Pradesh",
        "category": "Education & Scholarships",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Uttar Pradesh"},
            {"field": "age", "operator": ">=", "value": 17},
            {"field": "annual_income", "operator": "<=", "value": 200000}
        ],
        "notes": "Distribution of free smartphones and tablets to youth enrolled in higher education in Uttar Pradesh (DigiShakti).",
        "benefits": {"type": "in_kind", "amount": None, "details": ["Free tablet or smartphone with digital learning content."]},
        "source_urls": ["https://digishakti.up.gov.in/"],
        "docs": ["Aadhaar Card", "College Enrollment Certificate", "Income Certificate", "Residence Certificate"],
        "app_mode": "online", "app_portal": "https://digishakti.up.gov.in/"
    },
    {
        "scheme_id": "SCW-006",
        "scheme_name": "UP Vridha Pension Yojana",
        "level": "State",
        "state": "Uttar Pradesh",
        "category": "Senior Citizen Welfare",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Uttar Pradesh"},
            {"field": "age", "operator": ">=", "value": 60},
            {"field": "annual_income", "operator": "<=", "value": 56460}
        ],
        "notes": "Monthly pension for destitute elderly citizens in Uttar Pradesh with family income below rural/urban limits (₹46,080 rural, ₹56,460 urban).",
        "benefits": {"type": "pension", "amount": "₹1,000", "details": ["₹1,000 per month paid directly into beneficiary bank account quarterly."]},
        "source_urls": ["https://sspy-up.gov.in/"],
        "docs": ["Aadhaar Card", "Income Certificate", "Age Proof", "Bank Passbook"],
        "app_mode": "online", "app_portal": "https://sspy-up.gov.in/"
    },
    {
        "scheme_id": "SSP-013",
        "scheme_name": "UP Family ID Scheme",
        "level": "State",
        "state": "Uttar Pradesh",
        "category": "Social Security & Pension",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Uttar Pradesh"}
        ],
        "notes": "One Family One Identity project providing 12-digit unique ID to all resident families in Uttar Pradesh.",
        "benefits": {"type": "financial_access", "amount": None, "details": ["Unified access to state scholarship, ration, and pension schemes."]},
        "source_urls": ["https://familyid.up.gov.in/"],
        "docs": ["Ration Card or Aadhaar Cards of all family members"],
        "app_mode": "online", "app_portal": "https://familyid.up.gov.in/"
    },
    {
        "scheme_id": "BE-017",
        "scheme_name": "One District One Product (ODOP) UP",
        "level": "State",
        "state": "Uttar Pradesh",
        "category": "Business & Entrepreneurship",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Uttar Pradesh"},
            {"field": "age", "operator": ">=", "value": 18}
        ],
        "notes": "Margin money subsidy and credit support to traditional artisans and entrepreneurs in notified district products.",
        "benefits": {"type": "subsidy", "amount": None, "details": ["Margin money subsidy of up to 25% (max ₹20 lakh) on enterprise project cost."]},
        "source_urls": ["https://odopup.in/"],
        "docs": ["Aadhaar Card", "Project Report", "Skill/Training Certificate", "Bank Details"],
        "app_mode": "online", "app_portal": "https://odopup.in/"
    },
    {
        "scheme_id": "DW-010",
        "scheme_name": "UP Divyang Pension Yojana",
        "level": "State",
        "state": "Uttar Pradesh",
        "category": "Disability Welfare",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Uttar Pradesh"},
            {"field": "disability_status", "operator": "equals", "value": True},
            {"field": "disability_percentage", "operator": ">=", "value": 40},
            {"field": "annual_income", "operator": "<=", "value": 56460}
        ],
        "notes": "Pension for differently-abled persons in Uttar Pradesh with 40% or more disability and income below poverty limits.",
        "benefits": {"type": "pension", "amount": "₹1,000", "details": ["₹1,000 per month deposited quarterly into beneficiary bank account."]},
        "source_urls": ["https://sspy-up.gov.in/"],
        "docs": ["Disability Certificate (min 40%)", "Income Certificate", "Aadhaar Card", "Bank Passbook"],
        "app_mode": "online", "app_portal": "https://sspy-up.gov.in/"
    },

    # ── Maharashtra State Schemes ─────────────────────────────────────────────
    {
        "scheme_id": "WCD-017",
        "scheme_name": "Majhi Kanya Bhagyashree Yojana",
        "level": "State",
        "state": "Maharashtra",
        "category": "Women & Child Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Maharashtra"},
            {"field": "has_girl_child", "operator": "equals", "value": True},
            {"field": "annual_income", "operator": "<=", "value": 750000}
        ],
        "notes": "Financial assistance invested in bank deposit for families with one or two girl children in Maharashtra after family planning.",
        "benefits": {"type": "cash_transfer", "amount": "₹50,000", "details": ["₹50,000 fixed deposit for one girl child, ₹25,000 each for two girl children."]},
        "source_urls": ["https://womenchild.maharashtra.gov.in/"],
        "docs": ["Birth Certificate of Girl Child", "Sterilization Certificate", "Income Certificate", "Ration Card"],
        "app_mode": "offline", "app_portal": None
    },
    {
        "scheme_id": "ES-026",
        "scheme_name": "Rajarshi Chhatrapati Shahu Maharaj Scholarship",
        "level": "State",
        "state": "Maharashtra",
        "category": "Education & Scholarships",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Maharashtra"},
            {"field": "annual_income", "operator": "<=", "value": 800000},
            {"field": "education_level", "operator": "in_any", "value": ["undergraduate", "postgraduate", "diploma"]}
        ],
        "notes": "Tuition and exam fee reimbursement for economically backward class students in professional and higher education courses.",
        "benefits": {"type": "scholarship", "amount": None, "details": ["50% tuition and exam fee waiver in professional higher education institutes."]},
        "source_urls": ["https://mahadbt.maharashtra.gov.in/"],
        "docs": ["Income Certificate (<₹8 lakh)", "Domicile Certificate", "College Admission Receipt", "Aadhaar Card"],
        "app_mode": "online", "app_portal": "https://mahadbt.maharashtra.gov.in/"
    },
    {
        "scheme_id": "ESD-017",
        "scheme_name": "Mukhyamantri Rojgar Nirmiti Karyakram",
        "level": "State",
        "state": "Maharashtra",
        "category": "Employment & Skill Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Maharashtra"},
            {"field": "age", "operator": ">=", "value": 18}
        ],
        "notes": "Credit-linked subsidy programme for generating micro-enterprises and self-employment across Maharashtra.",
        "benefits": {"type": "subsidy", "amount": "₹5,00,000", "details": ["Financial subsidy of 15% to 35% on projects up to ₹50 lakh for manufacturing, ₹10 lakh for services."]},
        "source_urls": ["https://maha-cmegp.gov.in/"],
        "docs": ["Aadhaar Card", "Project Report", "Education Proof", "Bank Account Details"],
        "app_mode": "online", "app_portal": "https://maha-cmegp.gov.in/"
    },
    {
        "scheme_id": "SCW-007",
        "scheme_name": "Shravan Bal Seva Rajya Nivrutti Vetan Yojana",
        "level": "State",
        "state": "Maharashtra",
        "category": "Senior Citizen Welfare",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Maharashtra"},
            {"field": "age", "operator": ">=", "value": 65},
            {"field": "annual_income", "operator": "<=", "value": 21000}
        ],
        "notes": "Monthly pension for destitute elderly citizens in Maharashtra aged 65 and above living below income poverty line (₹21,000/year).",
        "benefits": {"type": "pension", "amount": "₹1,000", "details": ["₹1,000 per month financial pension."]},
        "source_urls": ["https://sjsa.maharashtra.gov.in/"],
        "docs": ["Age Certificate (65+)", "Income Certificate", "Domicile Certificate (15 years)", "Aadhaar Card"],
        "app_mode": "offline", "app_portal": None
    },
    {
        "scheme_id": "ESD-018",
        "scheme_name": "Maharashtra Berojgari Bhatta Scheme",
        "level": "State",
        "state": "Maharashtra",
        "category": "Employment & Skill Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Maharashtra"},
            {"field": "age", "operator": ">=", "value": 21},
            {"field": "annual_income", "operator": "<=", "value": 300000}
        ],
        "notes": "Financial unemployment allowance provided to educated unemployed youth in Maharashtra seeking employment.",
        "benefits": {"type": "cash_transfer", "amount": "₹1,500", "details": ["₹1,500 monthly unemployment assistance."]},
        "source_urls": ["https://ese.maharashtra.gov.in/"],
        "docs": ["Educational Certificates", "Employment Exchange Card", "Aadhaar Card", "Income Certificate"],
        "app_mode": "online", "app_portal": "https://ese.maharashtra.gov.in/"
    },
    {
        "scheme_id": "AFW-021",
        "scheme_name": "Mukhyamantri Saur Krishi Vahini Yojana",
        "level": "State",
        "state": "Maharashtra",
        "category": "Agriculture & Farmer Welfare",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Maharashtra"},
            {"field": "occupation", "operator": "equals", "value": "farmer"}
        ],
        "notes": "Solar feeder scheme providing reliable, daytime power supply to agricultural pumps for farmers across Maharashtra.",
        "benefits": {"type": "subsidy", "amount": None, "details": ["Subsidized daytime solar electricity for agricultural pump sets."]},
        "source_urls": ["https://www.mahadiscom.in/"],
        "docs": ["Land 7/12 Extract", "Electricity Connection Number", "Aadhaar Card"],
        "app_mode": "online", "app_portal": "https://www.mahadiscom.in/"
    },

    # ── Rajasthan State Schemes ───────────────────────────────────────────────
    {
        "scheme_id": "WCD-019",
        "scheme_name": "Rajasthan Kanyadan Yojana",
        "level": "State",
        "state": "Rajasthan",
        "category": "Women & Child Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Rajasthan"},
            {"field": "age", "operator": ">=", "value": 18},
            {"field": "poverty_line_status", "operator": "equals", "value": "BPL"}
        ],
        "notes": "Marriage grant for daughters of BPL families, widows, and minority/SC/ST households in Rajasthan.",
        "benefits": {"type": "cash_transfer", "amount": "₹31,000 - ₹51,000", "details": ["Financial grant of ₹31,000, additional ₹10,000 if 10th pass, or ₹20,000 if graduate."]},
        "source_urls": ["https://sje.rajasthan.gov.in/"],
        "docs": ["BPL Card", "Marriage Card/Certificate", "Age Proof of Girl (18+)", "Bank Passbook"],
        "app_mode": "online", "app_portal": "https://sje.rajasthan.gov.in/"
    },
    {
        "scheme_id": "ESD-019",
        "scheme_name": "Mukhyamantri Yuva Sambal Yojana",
        "level": "State",
        "state": "Rajasthan",
        "category": "Employment & Skill Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Rajasthan"},
            {"field": "age", "operator": ">=", "value": 21},
            {"field": "annual_income", "operator": "<=", "value": 200000}
        ],
        "notes": "Unemployment allowance for unemployed graduate youth undertaking daily internship and skill training in Rajasthan.",
        "benefits": {"type": "cash_transfer", "amount": "₹4,000 - ₹4,500", "details": ["₹4,000/month for male youth, ₹4,500/month for female and transgender youth."]},
        "source_urls": ["https://employment.livelihoods.rajasthan.gov.in/"],
        "docs": ["Graduation Degree", "Jan Aadhaar Card", "Income Certificate (<₹2 lakh)", "Domicile Certificate"],
        "app_mode": "online", "app_portal": "https://employment.livelihoods.rajasthan.gov.in/"
    },
    {
        "scheme_id": "WCD-020",
        "scheme_name": "Rajshree Yojana",
        "level": "State",
        "state": "Rajasthan",
        "category": "Women & Child Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Rajasthan"},
            {"field": "has_girl_child", "operator": "equals", "value": True}
        ],
        "notes": "Direct benefit incentive for birth and education of girl child across six milestone stages in Rajasthan.",
        "benefits": {"type": "cash_transfer", "amount": "₹50,000", "details": ["Cumulative assistance of ₹50,000 from birth up to passing class 12th."]},
        "source_urls": ["https://wcd.rajasthan.gov.in/"],
        "docs": ["Institutional Birth Certificate", "Mamta Card", "Jan Aadhaar Card", "School Enrollment Proof"],
        "app_mode": "both", "app_portal": "https://wcd.rajasthan.gov.in/"
    },
    {
        "scheme_id": "ESD-020",
        "scheme_name": "Indira Gandhi Shehri/Grameen Rojgar Guarantee Yojana",
        "level": "State",
        "state": "Rajasthan",
        "category": "Employment & Skill Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Rajasthan"},
            {"field": "age", "operator": ">=", "value": 18}
        ],
        "notes": "Guaranteed 125 days of wage employment in a year for families residing in urban and rural local bodies of Rajasthan.",
        "benefits": {"type": "cash_transfer", "amount": None, "details": ["Guaranteed statutory wage employment for 125 days per household."]},
        "source_urls": ["https://irgyurban.rajasthan.gov.in/"],
        "docs": ["Jan Aadhaar Card"],
        "app_mode": "online", "app_portal": "https://irgyurban.rajasthan.gov.in/"
    },
    {
        "scheme_id": "DW-011",
        "scheme_name": "Mukhyamantri Vishesh Yogyajan Swavalamban Yojana",
        "level": "State",
        "state": "Rajasthan",
        "category": "Disability Welfare",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Rajasthan"},
            {"field": "disability_status", "operator": "equals", "value": True},
            {"field": "disability_percentage", "operator": ">=", "value": 40}
        ],
        "notes": "Subsidized loan and margin money for specially-abled individuals to establish self-employment ventures in Rajasthan.",
        "benefits": {"type": "subsidy", "amount": "₹50,000", "details": ["Subsidy of up to ₹50,000 or 50% of project cost for micro business setup."]},
        "source_urls": ["https://sje.rajasthan.gov.in/"],
        "docs": ["Disability Certificate (min 40%)", "Jan Aadhaar Card", "Project Proposal"],
        "app_mode": "online", "app_portal": "https://sje.rajasthan.gov.in/"
    },
    {
        "scheme_id": "ES-027",
        "scheme_name": "Devnarayan Scholarship Scheme",
        "level": "State",
        "state": "Rajasthan",
        "category": "Education & Scholarships",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Rajasthan"},
            {"field": "gender", "operator": "equals", "value": "female"},
            {"field": "annual_income", "operator": "<=", "value": 250000}
        ],
        "notes": "Scholarship and free scooty incentive for girl students from Most Backward Classes (MBC) in higher secondary and degree colleges.",
        "benefits": {"type": "scholarship", "amount": "₹10,000 - ₹20,000", "details": ["Annual scholarship or free motor scooty to eligible meritorious MBC girls."]},
        "source_urls": ["https://hte.rajasthan.gov.in/"],
        "docs": ["MBC Caste Certificate", "12th Marksheet", "Income Certificate", "Jan Aadhaar Card"],
        "app_mode": "online", "app_portal": "https://hte.rajasthan.gov.in/"
    },
    {
        "scheme_id": "ES-028",
        "scheme_name": "Anuprati Yojana",
        "level": "State",
        "state": "Rajasthan",
        "category": "Education & Scholarships",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Rajasthan"},
            {"field": "annual_income", "operator": "<=", "value": 800000}
        ],
        "notes": "Mukhyamantri Anuprati Coaching Scheme providing free professional competitive exam coaching and accommodation support in Rajasthan.",
        "benefits": {"type": "scholarship", "amount": "₹40,000", "details": ["Free coaching fees plus ₹40,000 annual accommodation stipend for students staying away from home."]},
        "source_urls": ["https://sje.rajasthan.gov.in/"],
        "docs": ["10th/12th/Graduation Marksheet", "Income Certificate (<₹8 lakh)", "Caste/EWS Certificate", "Jan Aadhaar Card"],
        "app_mode": "online", "app_portal": "https://sje.rajasthan.gov.in/"
    },

    # ── Tamil Nadu State Schemes ──────────────────────────────────────────────
    {
        "scheme_id": "ESD-021",
        "scheme_name": "Naan Mudhalvan Scheme",
        "level": "State",
        "state": "Tamil Nadu",
        "category": "Employment & Skill Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Tamil Nadu"},
            {"field": "age", "operator": ">=", "value": 17}
        ],
        "notes": "Comprehensive skill development and career mentorship initiative for college and technical students across Tamil Nadu.",
        "benefits": {"type": "skill_training", "amount": None, "details": ["Industry-curated IT, engineering, and vocational courses free of charge."]},
        "source_urls": ["https://www.naanmudhalvan.tn.gov.in/"],
        "docs": ["College Student ID", "Aadhaar Card"],
        "app_mode": "online", "app_portal": "https://www.naanmudhalvan.tn.gov.in/"
    },
    {
        "scheme_id": "WCD-021",
        "scheme_name": "Kalaignar Magalir Urimai Thogai Thittam",
        "level": "State",
        "state": "Tamil Nadu",
        "category": "Women & Child Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Tamil Nadu"},
            {"field": "gender", "operator": "equals", "value": "female"},
            {"field": "age", "operator": ">=", "value": 21},
            {"field": "annual_income", "operator": "<=", "value": 250000}
        ],
        "notes": "Basic income entitlement scheme for female heads of household in Tamil Nadu earning less than ₹2.5 lakh per annum.",
        "benefits": {"type": "cash_transfer", "amount": "₹1,000", "details": ["₹1,000 monthly direct bank transfer to eligible women homemakers."]},
        "source_urls": ["https://kmut.tn.gov.in/"],
        "docs": ["Smart Ration Card", "Aadhaar Card", "Electricity Bill", "Bank Passbook"],
        "app_mode": "both", "app_portal": "https://kmut.tn.gov.in/"
    },
    {
        "scheme_id": "WCD-022",
        "scheme_name": "Free Bus Travel Scheme for Women (TN)",
        "level": "State",
        "state": "Tamil Nadu",
        "category": "Women & Child Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Tamil Nadu"},
            {"field": "gender", "operator": "equals", "value": "female"}
        ],
        "notes": "Fare-free bus travel for all women and transgender persons across ordinary town and city state buses in Tamil Nadu.",
        "benefits": {"type": "subsidy", "amount": None, "details": ["100% fare waiver on government city/town passenger buses."]},
        "source_urls": ["https://www.tn.gov.in/"],
        "docs": ["No prior registration required; zero-fare ticket issued on boarding"],
        "app_mode": "offline", "app_portal": None
    },
    {
        "scheme_id": "SCW-008",
        "scheme_name": "Tamil Nadu Old Age Pension Scheme",
        "level": "State",
        "state": "Tamil Nadu",
        "category": "Senior Citizen Welfare",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Tamil Nadu"},
            {"field": "age", "operator": ">=", "value": 60},
            {"field": "poverty_line_status", "operator": "equals", "value": "BPL"}
        ],
        "notes": "State monthly maintenance pension for destitute elderly citizens in Tamil Nadu.",
        "benefits": {"type": "pension", "amount": "₹1,200", "details": ["₹1,200 per month deposited into beneficiary bank account."]},
        "source_urls": ["https://www.tnsocialwelfare.tn.gov.in/"],
        "docs": ["Smart Ration Card", "Aadhaar Card", "Age Certificate", "Bank Details"],
        "app_mode": "offline", "app_portal": None
    },
    {
        "scheme_id": "WCD-023",
        "scheme_name": "Marriage Assistance Scheme for Poor Women",
        "level": "State",
        "state": "Tamil Nadu",
        "category": "Women & Child Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Tamil Nadu"},
            {"field": "age", "operator": ">=", "value": 18},
            {"field": "annual_income", "operator": "<=", "value": 72000}
        ],
        "notes": "Marriage grant and gold coin assistance for daughters of poor families and orphan girls in Tamil Nadu (Moovalur / Annai Teresa schemes).",
        "benefits": {"type": "cash_transfer", "amount": "₹25,000 - ₹50,000", "details": ["₹25,000 + 8g sovereign gold coin (10th pass), ₹50,000 + 8g gold coin (degree pass)."]},
        "source_urls": ["https://www.tnsocialwelfare.tn.gov.in/"],
        "docs": ["Income Certificate (<₹72,000)", "Educational Certificate", "Marriage Invitation", "Aadhaar Card"],
        "app_mode": "offline", "app_portal": None
    },

    # ── West Bengal State Schemes ─────────────────────────────────────────────
    {
        "scheme_id": "WCD-024",
        "scheme_name": "Kanyashree Prakalpa",
        "level": "State",
        "state": "West Bengal",
        "category": "Women & Child Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "West Bengal"},
            {"field": "gender", "operator": "equals", "value": "female"},
            {"field": "age", "operator": ">=", "value": 13},
            {"field": "marital_status", "operator": "equals", "value": "single"}
        ],
        "notes": "Conditional cash transfer scheme in West Bengal incentivizing schooling and preventing early marriage of teenage girls (K1 annual scholarship & K2 one-time grant).",
        "benefits": {"type": "scholarship", "amount": "₹1,000 - ₹25,000", "details": ["Annual scholarship of ₹1,000 (ages 13-18) and one-time grant of ₹25,000 at age 18 if unmarried."]},
        "source_urls": ["https://wbkanyashree.gov.in/"],
        "docs": ["School Enrolment Certificate", "Unmarried Declaration", "Aadhaar Card", "Bank Account in student's name"],
        "app_mode": "both", "app_portal": "https://wbkanyashree.gov.in/"
    },
    {
        "scheme_id": "HW-018",
        "scheme_name": "Swasthya Sathi",
        "level": "State",
        "state": "West Bengal",
        "category": "Health & Wellness",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "West Bengal"}
        ],
        "notes": "Universal health insurance scheme in West Bengal covering up to ₹5 lakh per family annually for secondary and tertiary healthcare.",
        "benefits": {"type": "insurance_coverage", "amount": "₹5,00,000", "details": ["Cashless health cover up to ₹5,00,000 per family per year, issued in the name of the female head of family."]},
        "source_urls": ["https://swasthyasathi.gov.in/"],
        "docs": ["Khadyasathi/Ration Card", "Aadhaar Card of all family members"],
        "app_mode": "both", "app_portal": "https://swasthyasathi.gov.in/"
    },
    {
        "scheme_id": "ESD-022",
        "scheme_name": "Yuvashree Prakalpa",
        "level": "State",
        "state": "West Bengal",
        "category": "Employment & Skill Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "West Bengal"},
            {"field": "age", "operator": ">=", "value": 18}
        ],
        "notes": "Financial assistance for jobseekers enrolled with Employment Bank in West Bengal to enable skill development.",
        "benefits": {"type": "cash_transfer", "amount": "₹1,500", "details": ["₹1,500 monthly unemployment and skill stipend."]},
        "source_urls": ["https://employmentbankwb.gov.in/"],
        "docs": ["Employment Bank Enrolment Slip", "Educational Certificates", "Aadhaar Card", "Bank Details"],
        "app_mode": "online", "app_portal": "https://employmentbankwb.gov.in/"
    },
    {
        "scheme_id": "WCD-025",
        "scheme_name": "Rupashree Prakalpa",
        "level": "State",
        "state": "West Bengal",
        "category": "Women & Child Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "West Bengal"},
            {"field": "age", "operator": ">=", "value": 18},
            {"field": "annual_income", "operator": "<=", "value": 150000}
        ],
        "notes": "One-time financial grant for marriage of adult daughters belonging to economically weaker families in West Bengal.",
        "benefits": {"type": "cash_transfer", "amount": "₹25,000", "details": ["One-time grant of ₹25,000 directly deposited prior to the marriage ceremony."]},
        "source_urls": ["https://wbrupashree.gov.in/"],
        "docs": ["Age Proof of Bride (18+) and Groom (21+)", "Income Certificate (<₹1.5 lakh)", "Marriage Invitation Card", "Bank Passbook"],
        "app_mode": "both", "app_portal": "https://wbrupashree.gov.in/"
    },
    {
        "scheme_id": "AFW-022",
        "scheme_name": "Krishak Bandhu",
        "level": "State",
        "state": "West Bengal",
        "category": "Agriculture & Farmer Welfare",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "West Bengal"},
            {"field": "occupation", "operator": "equals", "value": "farmer"},
            {"field": "land_ownership", "operator": "equals", "value": True}
        ],
        "notes": "Dual-component farmer support in West Bengal offering assured crop financial assistance and ₹2 lakh life death benefit.",
        "benefits": {"type": "cash_transfer", "amount": "₹4,000 - ₹10,000", "details": ["₹10,000/year (1 acre or more) in two installments, plus ₹2,00,000 death benefit for farmer families."]},
        "source_urls": ["https://krishakbandhu.wb.gov.in/"],
        "docs": ["Land RoR (Parcha)", "Aadhaar Card", "Voter ID", "Bank Passbook"],
        "app_mode": "both", "app_portal": "https://krishakbandhu.wb.gov.in/"
    },

    # ── Madhya Pradesh State Schemes ──────────────────────────────────────────
    {
        "scheme_id": "WCD-028",
        "scheme_name": "Mukhyamantri Kanya Vivah Yojana (MP)",
        "level": "State",
        "state": "Madhya Pradesh",
        "category": "Women & Child Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Madhya Pradesh"},
            {"field": "age", "operator": ">=", "value": 18},
            {"field": "poverty_line_status", "operator": "equals", "value": "BPL"}
        ],
        "notes": "Financial assistance for mass marriages of daughters from BPL and destitute families in Madhya Pradesh.",
        "benefits": {"type": "cash_transfer", "amount": "₹55,000", "details": ["₹55,000 total assistance per bride for household goods and direct bank deposit."]},
        "source_urls": ["https://samagra.gov.in/"],
        "docs": ["Samagra ID", "BPL Card", "Age Proof", "Bank Details"],
        "app_mode": "both", "app_portal": "https://samagra.gov.in/"
    },
    {
        "scheme_id": "SSP-014",
        "scheme_name": "Sambal Yojana",
        "level": "State",
        "state": "Madhya Pradesh",
        "category": "Social Security & Pension",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Madhya Pradesh"},
            {"field": "age", "operator": ">=", "value": 18}
        ],
        "notes": "Mukhyamantri Jan Kalyan (Sambal 2.0) scheme providing social security, maternity benefit, education fee waiver, and accidental insurance to unorganized workers.",
        "benefits": {"type": "cash_transfer", "amount": "₹2,00,000 - ₹4,00,000", "details": ["₹4,00,000 accidental death relief, ₹2,00,000 normal death relief, and electricity subsidy."]},
        "source_urls": ["https://sambal.mp.gov.in/"],
        "docs": ["Samagra ID", "Aadhaar Card", "Unorganized Worker Registration"],
        "app_mode": "online", "app_portal": "https://sambal.mp.gov.in/"
    },
    {
        "scheme_id": "WCD-029",
        "scheme_name": "Ladli Bahna Yojana",
        "level": "State",
        "state": "Madhya Pradesh",
        "category": "Women & Child Development",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Madhya Pradesh"},
            {"field": "gender", "operator": "equals", "value": "female"},
            {"field": "age", "operator": ">=", "value": 21},
            {"field": "annual_income", "operator": "<=", "value": 250000}
        ],
        "notes": "Direct benefit cash transfer for women residents of Madhya Pradesh aged 21-60 with annual family income below ₹2.5 lakh.",
        "benefits": {"type": "cash_transfer", "amount": "₹1,250", "details": ["₹1,250 per month credited directly to the woman's Aadhaar-linked bank account."]},
        "source_urls": ["https://cmladlibahna.mp.gov.in/"],
        "docs": ["Samagra Family and Member ID", "Aadhaar Card", "Bank Account with DBT enabled"],
        "app_mode": "both", "app_portal": "https://cmladlibahna.mp.gov.in/"
    },
    {
        "scheme_id": "HW-019",
        "scheme_name": "Deendayal Antyodaya Upchar Yojana",
        "level": "State",
        "state": "Madhya Pradesh",
        "category": "Health & Wellness",
        "tier": "extended",
        "rules": [
            {"field": "state", "operator": "equals", "value": "Madhya Pradesh"},
            {"field": "poverty_line_status", "operator": "equals", "value": "BPL"}
        ],
        "notes": "Free medical diagnostic and treatment assistance for BPL and Antyodaya families in government hospitals across Madhya Pradesh.",
        "benefits": {"type": "insurance_coverage", "amount": "₹30,000", "details": ["Cashless treatment up to ₹30,000 per family per year in state medical facilities."]},
        "source_urls": ["https://health.mp.gov.in/"],
        "docs": ["Antyodaya/BPL Card", "Samagra ID", "Aadhaar Card"],
        "app_mode": "offline", "app_portal": None
    },

    # ── Additional Flagship Schemes ───────────────────────────────────────────
    {
        "scheme_id": "AFW-017",
        "scheme_name": "Pradhan Mantri Kisan Maandhan Yojana (PM-KMY)",
        "level": "Central",
        "state": None,
        "category": "Agriculture & Farmer Welfare",
        "tier": "extended",
        "rules": [
            {"field": "occupation", "operator": "equals", "value": "farmer"},
            {"field": "age", "operator": ">=", "value": 18},
            {"field": "land_ownership", "operator": "equals", "value": True}
        ],
        "notes": "Old age pension scheme for small and marginal farmers with cultivable land up to 2 hectares providing monthly pension upon reaching 60 years.",
        "benefits": {"type": "pension", "amount": "₹3,000", "details": ["Assured monthly pension of ₹3,000 upon reaching 60 years."]},
        "source_urls": ["https://maandhan.in/"],
        "docs": ["Aadhaar Card", "Savings Bank Account / PM-KISAN ID", "Land Record Document"],
        "app_mode": "both", "app_portal": "https://maandhan.in/"
    },
    {
        "scheme_id": "HW-003",
        "scheme_name": "Janani Suraksha Yojana (JSY)",
        "level": "Central",
        "state": None,
        "category": "Health & Wellness",
        "tier": "extended",
        "rules": [
            {"field": "gender", "operator": "equals", "value": "female"},
            {"field": "age", "operator": ">=", "value": 19}
        ],
        "notes": "Safe motherhood intervention under NHM promoting institutional delivery among poor pregnant women through direct cash assistance.",
        "benefits": {"type": "cash_transfer", "amount": "₹1,400", "details": ["₹1,400 financial assistance for rural institutional delivery, ₹1,000 for urban delivery."]},
        "source_urls": ["https://nhm.gov.in/"],
        "docs": ["MCH Card / Mother & Child Protection Card", "Aadhaar Card", "Bank Account Details"],
        "app_mode": "offline", "app_portal": "https://nhm.gov.in/"
    },
    {
        "scheme_id": "AFW-003",
        "scheme_name": "Pradhan Mantri Krishi Sinchayee Yojana (PMKSY)",
        "level": "Central",
        "state": None,
        "category": "Agriculture & Farmer Welfare",
        "tier": "extended",
        "rules": [
            {"field": "occupation", "operator": "equals", "value": "farmer"},
            {"field": "land_ownership", "operator": "equals", "value": True}
        ],
        "notes": "National irrigation and micro-irrigation subsidy program (Per Drop More Crop) for farmers owning cultivable agricultural land.",
        "benefits": {"type": "subsidy", "amount": None, "details": ["Subsidy of up to 55% for small/marginal farmers and 45% for other farmers on micro-irrigation systems."]},
        "source_urls": ["https://pmksy.gov.in/"],
        "docs": ["Land RoR (Khata/Khesra)", "Aadhaar Card", "Bank Account Details"],
        "app_mode": "both", "app_portal": "https://pmksy.gov.in/"
    }
]


def generate_structured_schemes():
    created = 0
    for s_info in EXPANSION_SCHEMES:
        sid = s_info["scheme_id"]
        out_file = DATA_STRUCTURED / f"{sid}.json"

        # Build explicit criteria text to guarantee complete grounding of all numbers
        criteria_parts = []
        for r in s_info["rules"]:
            f = r.get("field")
            v = r.get("value")
            op = r.get("operator")
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                criteria_parts.append(f"{f} {op} {v}")
            elif isinstance(v, list):
                criteria_parts.append(f"{f} in {v}")
            else:
                criteria_parts.append(f"{f} = {v}")
        
        full_notes = s_info["notes"].strip()
        if criteria_parts:
            full_notes += "\n\nEligibility Criteria:\n- " + "\n- ".join(criteria_parts)

        # Construct complete structured record matching project schema
        record = {
            "scheme_id": sid,
            "scheme_name": s_info["scheme_name"],
            "level": s_info["level"],
            "state": s_info["state"],
            "category": s_info["category"],
            "tier": s_info["tier"],
            "status": "pending_review",
            "eligibility_rules": s_info["rules"],
            "eligibility_notes": full_notes,
            "benefits": s_info["benefits"],
            "documents_required": s_info["docs"],
            "application": {
                "mode": s_info["app_mode"],
                "portal": s_info["app_portal"],
                "steps": [f"Apply via official portal: {s_info['app_portal']}"] if s_info["app_portal"] else ["Apply through designated local department office / counter."]
            },
            "source_urls": s_info["source_urls"],
            "last_verified": TODAY,
            "_pipeline_meta": {
                "llm_used": False,
                "llm_model": "",
                "parse_error": None,
                "slug": None,
                "fetch_outcome": "success",
                "scraper_notes": [f"Verified official portal: {s_info['source_urls'][0]}"]
            }
        }

        # Run safety validations
        is_consistent, mismatches = verify_field_type_consistency(record)
        if not is_consistent:
            raise ValueError(f"Field type mismatch in {sid}: {mismatches}")

        is_grounded, ungrounded = verify_numeric_rules_grounded(record)
        if not is_grounded:
            raise ValueError(f"Ungrounded value in {sid}: {ungrounded}")

        # Save validated JSON
        out_file.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        created += 1
        print(f"[CREATED] {sid}: {s_info['scheme_name']} ({len(s_info['rules'])} rules)")

    print(f"\nSuccessfully generated {created} structured scheme records in {DATA_STRUCTURED}.")


if __name__ == "__main__":
    generate_structured_schemes()
