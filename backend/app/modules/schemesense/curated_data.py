"""Curated dataset of Indian MSME government schemes with official source URLs."""

from typing import Any


CURATED_SCHEMES: list[dict[str, Any]] = [
    {
        "scheme_code": "MSME-CGTMSE",
        "scheme_name": "Credit Guarantee Fund Trust for Micro and Small Enterprises (CGTMSE)",
        "authority": "Ministry of MSME & SIDBI",
        "department": "Ministry of Micro, Small and Medium Enterprises",
        "category": "Credit Guarantee",
        "description": (
            "Provides credit guarantee coverage to Member Lending Institutions for collateral-free "
            "and third-party-guarantee-free credit facilities extended to eligible Micro and Small Enterprises."
        ),
        "target_beneficiaries": ["Micro Enterprises", "Small Enterprises", "Manufacturing & Service MSMEs"],
        "industry": "All eligible MSME sectors",
        "business_size_requirements": ["Micro", "Small"],
        "location_requirements": "All India",
        "state": None,
        "financial_conditions": (
            "Credit facility limits and guarantee coverage percentages depend on borrower category "
            "and lending institution norms; verify current ceiling on official portal."
        ),
        "required_registrations": ["Udyam Registration"],
        "eligibility_conditions": [
            {"label": "Enterprise Size", "condition": "New or existing Micro and Small Enterprises", "mandatory": True},
            {"label": "Registration", "condition": "Valid Udyam Registration recommended/required by lender", "mandatory": True},
            {"label": "Excluded Sectors", "condition": "Retail trade/educational/training rules subject to latest CGTMSE circular", "mandatory": False},
        ],
        "benefits_summary": "Collateral-free credit guarantee support for term loans and working capital facilities via member banks/NBFCs.",
        "document_checklist": [
            "Udyam Registration Certificate",
            "Business Project Report / Financial Projections",
            "KYC Documents (PAN, Aadhaar of promoters)",
            "Bank Loan Application & Audited/Provisional Financials",
        ],
        "application_procedure": (
            "Apply through a CGTMSE Member Lending Institution (Scheduled Commercial Bank / Regional Rural Bank / "
            "eligible NBFC); the lender evaluates creditworthiness and registers the guarantee."
        ),
        "application_deadline": "Ongoing",
        "application_deadline_date": None,
        "official_source_url": "https://www.cgtmse.in/",
        "last_verified_at": "2026-12-01",
        "status": "current",
        "source_type": "curated",
        "eligibility_status": "verify_criteria",
        "is_simulated": False,
    },
    {
        "scheme_code": "MSME-ZED",
        "scheme_name": "MSME Sustainable (ZED) Certification Scheme",
        "authority": "Ministry of MSME",
        "department": "Office of Development Commissioner (MSME)",
        "category": "Quality & Certification",
        "description": (
            "Encourages MSMEs to adopt Zero Defect Zero Effect (ZED) manufacturing practices across "
            "Bronze, Silver, and Gold certification levels with graded financial subsidy support."
        ),
        "target_beneficiaries": ["Registered Manufacturing MSMEs"],
        "industry": "Manufacturing",
        "business_size_requirements": ["Micro", "Small", "Medium"],
        "location_requirements": "All India",
        "state": None,
        "financial_conditions": (
            "Graded subsidy on certification fees (higher subsidy tiers for Micro, Small, and Women/SC/ST-owned "
            "MSMEs); verify current subsidy slab on zed.msme.gov.in."
        ),
        "required_registrations": ["Udyam Registration"],
        "eligibility_conditions": [
            {"label": "Udyam Registration", "condition": "Active Udyam Registration required before ZED portal registration", "mandatory": True},
            {"label": "Sector Focus", "condition": "Manufacturing enterprises registered under MSMED Act", "mandatory": True},
        ],
        "benefits_summary": "Subsidized ZED quality/sustainability certification, handholding support, and potential procurement preference.",
        "document_checklist": [
            "Udyam Registration Certificate",
            "Manufacturing Unit Address & Activity Proof",
            "Quality / Environmental Compliance Records (for Silver/Gold)",
        ],
        "application_procedure": (
            "Register on the official ZED portal using your Udyam Registration Number, complete the ZED pledge "
            "and self-assessment, and apply for Bronze/Silver/Gold desktop/site assessment."
        ),
        "application_deadline": "Ongoing",
        "application_deadline_date": None,
        "official_source_url": "https://zed.msme.gov.in/",
        "last_verified_at": "2026-12-01",
        "status": "current",
        "source_type": "curated",
        "eligibility_status": "verify_criteria",
        "is_simulated": False,
    },
    {
        "scheme_code": "MSME-PMEGP",
        "scheme_name": "Prime Minister's Employment Generation Programme (PMEGP)",
        "authority": "Ministry of MSME & KVIC",
        "department": "Khadi and Village Industries Commission (KVIC)",
        "category": "Credit-Linked Subsidy",
        "description": (
            "Credit-linked subsidy programme for setting up new micro-enterprises in manufacturing and "
            "service sectors in rural and urban areas."
        ),
        "target_beneficiaries": ["New Micro Enterprises", "Individual Entrepreneurs (18+ years)"],
        "industry": "Manufacturing & Services (Non-negative list)",
        "business_size_requirements": ["Micro"],
        "location_requirements": "All India (Rural & Urban)",
        "state": None,
        "financial_conditions": (
            "Margin money subsidy applies only to new units meeting project cost caps and educational/category "
            "conditions; existing units are generally not eligible except second-loan expansion rules."
        ),
        "required_registrations": ["PAN", "Aadhaar"],
        "eligibility_conditions": [
            {"label": "New Enterprise", "condition": "Applicable for new projects sanctioned through participating banks", "mandatory": True},
            {"label": "Age", "condition": "Individual applicant must be 18 years or above", "mandatory": True},
            {"label": "Education", "condition": "Minimum 8th standard pass for projects above notified cost thresholds", "mandatory": True},
        ],
        "benefits_summary": "Margin money capital subsidy for new micro manufacturing and service units.",
        "document_checklist": [
            "Project Report",
            "Identity & Address Proof (Aadhaar / PAN)",
            "Educational Qualification Certificate",
            "Special Category / Rural Area Certificate (if applicable)",
            "EDP Training Undertaking",
        ],
        "application_procedure": (
            "Submit an online application through the official KVIC PMEGP e-Portal, select the implementing agency "
            "(KVIC/KVIB/DIC) and financing bank branch, and complete EDP training upon sanction."
        ),
        "application_deadline": "Ongoing",
        "application_deadline_date": None,
        "official_source_url": "https://www.kviconline.gov.in/pmegpeportal/",
        "last_verified_at": "2026-12-01",
        "status": "current",
        "source_type": "curated",
        "eligibility_status": "verify_criteria",
        "is_simulated": False,
    },
    {
        "scheme_code": "MSME-LEAN",
        "scheme_name": "MSME Competitive (LEAN) Scheme",
        "authority": "Ministry of MSME",
        "department": "Office of Development Commissioner (MSME)",
        "category": "Productivity & Lean Manufacturing",
        "description": (
            "Supports manufacturing MSMEs in adopting Lean Manufacturing tools (5S, Kaizen, Kanban, TPM) "
            "across Basic, Intermediate, and Advanced stages to reduce waste and improve productivity."
        ),
        "target_beneficiaries": ["Manufacturing MSMEs"],
        "industry": "Manufacturing",
        "business_size_requirements": ["Micro", "Small", "Medium"],
        "location_requirements": "All India",
        "state": None,
        "financial_conditions": (
            "Government contribution toward Lean consultant handholding fees varies by stage and enterprise "
            "tier; confirm current cost-sharing terms on official portal."
        ),
        "required_registrations": ["Udyam Registration"],
        "eligibility_conditions": [
            {"label": "Udyam Registration", "condition": "Must hold an active Udyam Registration Certificate", "mandatory": True},
            {"label": "Manufacturing Activity", "condition": "Must be engaged in manufacturing operations", "mandatory": True},
        ],
        "benefits_summary": "Subsidized Lean Manufacturing consulting and productivity improvement support.",
        "document_checklist": [
            "Udyam Registration Certificate",
            "Plant / Unit Operational Details",
            "MSME Lean Pledge & Application Form",
        ],
        "application_procedure": (
            "Register on the official MSME Champion / LEAN portal via Udyam credentials, take the Lean pledge, "
            "and enrol in Basic/Intermediate/Advanced implementation cohorts."
        ),
        "application_deadline": "Ongoing",
        "application_deadline_date": None,
        "official_source_url": "https://msme.gov.in/",
        "last_verified_at": "2026-12-01",
        "status": "current",
        "source_type": "curated",
        "eligibility_status": "verify_criteria",
        "is_simulated": False,
    },
    {
        "scheme_code": "MSME-PMS",
        "scheme_name": "Procurement and Marketing Support (PMS) Scheme",
        "authority": "Ministry of MSME",
        "department": "Ministry of Micro, Small and Medium Enterprises",
        "category": "Market Access & Exhibitions",
        "description": (
            "Provides financial assistance to Micro and Small Enterprises for participation in domestic/international "
            "trade fairs, exhibitions, vendor development programmes, and packaging/barcode adoption."
        ),
        "target_beneficiaries": ["Micro Enterprises", "Small Enterprises"],
        "industry": "Manufacturing & Services",
        "business_size_requirements": ["Micro", "Small"],
        "location_requirements": "All India",
        "state": None,
        "financial_conditions": (
            "Reimbursement caps apply to stall space, travel, and freight depending on event type and enterprise "
            "category; verify approved event calendar and limits on official portal."
        ),
        "required_registrations": ["Udyam Registration"],
        "eligibility_conditions": [
            {"label": "Enterprise Size", "condition": "Restricted to registered Micro and Small Enterprises", "mandatory": True},
            {"label": "Udyam Registration", "condition": "Valid Udyam Registration required", "mandatory": True},
        ],
        "benefits_summary": "Reimbursement support for trade fair stalls, buyer-seller meets, and market development.",
        "document_checklist": [
            "Udyam Registration Certificate",
            "Event Participation Approval / Stall Invoice",
            "GST Invoice & Payment Proof",
            "Bank Mandate / Cancelled Cheque",
        ],
        "application_procedure": (
            "Apply online through the Ministry of MSME PMS portal prior to participating in an approved "
            "domestic/international fair, then submit post-event expenditure bills for reimbursement."
        ),
        "application_deadline": "Ongoing (event-specific cutoffs apply)",
        "application_deadline_date": None,
        "official_source_url": "https://www.myscheme.gov.in/",
        "last_verified_at": "2026-12-01",
        "status": "current",
        "source_type": "curated",
        "eligibility_status": "verify_criteria",
        "is_simulated": False,
    },
    {
        "scheme_code": "DPIIT-SISFS",
        "scheme_name": "Startup India Seed Fund Scheme (SISFS)",
        "authority": "DPIIT, Ministry of Commerce and Industry",
        "department": "Department for Promotion of Industry and Internal Trade",
        "category": "Startup & Innovation",
        "description": (
            "Provides early-stage financial assistance through eligible incubators for proof of concept, "
            "prototype development, product trials, market entry, and commercialization."
        ),
        "target_beneficiaries": ["DPIIT-Recognized Startups"],
        "industry": "Technology, Manufacturing Innovation & Services",
        "business_size_requirements": ["Micro", "Small"],
        "location_requirements": "All India",
        "state": None,
        "financial_conditions": (
            "Grant and debt/convertible debenture funding limits are subject to incubator evaluation and "
            "current DPIIT scheme guidelines."
        ),
        "required_registrations": ["DPIIT Startup Recognition", "Certificate of Incorporation"],
        "eligibility_conditions": [
            {"label": "DPIIT Recognition", "condition": "Must be a DPIIT-recognized startup incorporated within the eligible age window", "mandatory": True},
            {"label": "Indian Shareholding", "condition": "Minimum 51% Indian promoter shareholding as per scheme guidelines", "mandatory": True},
        ],
        "benefits_summary": "Early-stage seed funding (grant or convertible instrument) disbursed via selected incubators.",
        "document_checklist": [
            "DPIIT Startup Recognition Certificate",
            "Certificate of Incorporation / Partnership Deed",
            "Pitch Deck & Proof-of-Concept Details",
            "Shareholding Pattern & Bank Statements",
        ],
        "application_procedure": (
            "Apply on the official Startup India Seed Fund portal, select up to three eligible incubators, "
            "and submit your pitch deck and commercialization plan for evaluation."
        ),
        "application_deadline": "Ongoing",
        "application_deadline_date": None,
        "official_source_url": "https://www.startupindia.gov.in/",
        "last_verified_at": "2026-12-01",
        "status": "current",
        "source_type": "curated",
        "eligibility_status": "verify_criteria",
        "is_simulated": False,
    },
]
