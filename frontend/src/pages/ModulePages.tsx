import { FileSearch, Landmark, Network, ShieldAlert } from "lucide-react";
import { ModulePlaceholder } from "../components/ModulePlaceholder";

export function SupplyGuardPage() {
  return (
    <ModulePlaceholder
      name="SupplyGuard"
      tagline="Supply Chain Resilience, Risk Detection & Alternative Sourcing"
      description="Monitors raw material inventory, identifies supplier delay risks, and recommends verified alternative suppliers tailored to your manufacturing requirements."
      icon={ShieldAlert}
      assignedProvider="Groq (Llama Reasoning)"
      expectedEndpoint="POST /api/supplyguard/analyze"
      ownerTeam="Developer 2 (SupplyGuard + MSME Connect)"
      plannedCapabilities={[
        "Raw material inventory monitoring and reorder alerts",
        "Supplier delay risk scoring and impact explanations",
        "Procurement assistance based on production capacity",
        "Alternative domestic supplier discovery by state and material",
      ]}
    />
  );
}

export function TenderPilotPage() {
  return (
    <ModulePlaceholder
      name="TenderPilot"
      tagline="Government Tender Discovery, Extraction & Bid Preparation"
      description="Discovers relevant government and PSU tenders, extracts eligibility criteria and BOQ requirements from tender PDFs, and assists with bid readiness checklists."
      icon={FileSearch}
      assignedProvider="Google Gemini (Document Intelligence)"
      expectedEndpoint="POST /api/tenders/analyze"
      ownerTeam="Developer 3 (TenderPilot + SchemeSense)"
      plannedCapabilities={[
        "Relevant GeM and eProcurement tender matching",
        "Structured extraction from uploaded tender PDFs",
        "Automated eligibility gap analysis against MSME profile",
        "Bid preparation checklist and compliance verification",
      ]}
    />
  );
}

export function MsmeConnectPage() {
  return (
    <ModulePlaceholder
      name="MSME Connect"
      tagline="B2B Networking, Capability Matching & Collaboration"
      description="Connects Indian MSMEs for subcontracting, bulk procurement partnerships, and buyer-supplier matchmaking using shared machinery and product profiles."
      icon={Network}
      assignedProvider="Groq (Matching & Explanations)"
      expectedEndpoint="POST /api/msme/match"
      ownerTeam="Developer 2 (SupplyGuard + MSME Connect)"
      plannedCapabilities={[
        "Supplier and buyer capability matching across India",
        "Joint consortium bidding for large tender capacity",
        "Explainable match scoring based on machinery and output",
        "Direct collaboration requests and status tracking",
      ]}
    />
  );
}

export function SchemeSensePage() {
  return (
    <ModulePlaceholder
      name="SchemeSense"
      tagline="Government Scheme Discovery, Eligibility & Document Checklists"
      description="Matches MSMEs with central and state subsidies, credit guarantees, and technology upgradation schemes with clear eligibility checks and deadline reminders."
      icon={Landmark}
      assignedProvider="Google Gemini (Scheme Extraction)"
      expectedEndpoint="POST /api/schemes/match"
      ownerTeam="Developer 3 (TenderPilot + SchemeSense)"
      plannedCapabilities={[
        "Central and state MSME scheme discovery (e.g., CGTMSE, PMEGP)",
        "Scheme PDF extraction and structured eligibility criteria",
        "Personalized document checklist generation",
        "Application deadline tracking and alert notifications",
      ]}
    />
  );
}

