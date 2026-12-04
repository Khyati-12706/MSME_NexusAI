import {
  ArrowRight,
  Building2,
  CheckCircle2,
  FileSearch,
  Landmark,
  Network,
  ShieldAlert,
} from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";

const MODULES = [
  {
    title: "SupplyGuard",
    provider: "Groq Reasoning",
    description:
      "Monitor inventory health, detect supplier delivery risks early, and discover alternative raw material vendors.",
    icon: ShieldAlert,
  },
  {
    title: "TenderPilot",
    provider: "Gemini Document AI",
    description:
      "Discover relevant government tenders, extract requirements from tender PDFs, assess eligibility, and prepare bids.",
    icon: FileSearch,
  },
  {
    title: "MSME Connect",
    provider: "Groq Matching",
    description:
      "Match with verified Indian MSMEs, suppliers, and buyers based on machinery, capacity, and manufacturing capabilities.",
    icon: Network,
  },
  {
    title: "SchemeSense",
    provider: "Gemini Document AI",
    description:
      "Identify central and state government schemes, verify eligibility criteria, track deadlines, and build checklists.",
    icon: Landmark,
  },
];

const BENEFITS = [
  "Single business profile shared seamlessly across all four AI services.",
  "Central AI orchestrator routes requests to the right specialist module.",
  "Row-level data isolation powered by Supabase Authentication and PostgreSQL RLS.",
  "Built for Indian MSME manufacturing, services, and trading enterprises.",
];

export function LandingPage() {
  const { isAuthenticated } = useAuth();

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-950 text-white">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <span className="text-base font-semibold text-slate-900">
                MSME Nexus AI
              </span>
              <span className="block text-[11px] text-slate-500">
                Connected MSME Ecosystem
              </span>
            </div>
          </Link>

          <div className="flex items-center gap-3">
            {isAuthenticated ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white hover:bg-blue-900"
              >
                Go to Dashboard
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Login
                </Link>
                <Link
                  to="/register"
                  className="rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white hover:bg-blue-900"
                >
                  Register Business
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <main className="flex-1">
        <section className="border-b border-slate-200 bg-white py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="max-w-3xl">
              <p className="inline-flex rounded-md border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-blue-900">
                Multi-Agent MSME Intelligence Platform
              </p>
              <h1 className="mt-4 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
                One platform. Four AI business services. One connected MSME
                ecosystem.
              </h1>
              <p className="mt-4 text-base leading-relaxed text-slate-600">
                MSME Nexus AI connects Indian Micro, Small, and Medium
                Enterprises to supply chain resilience, government tenders, B2B
                collaboration, and government schemes through one unified profile
                and central AI orchestrator.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link
                  to={isAuthenticated ? "/dashboard" : "/register"}
                  className="inline-flex items-center gap-2 rounded-lg bg-blue-950 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-900"
                >
                  {isAuthenticated ? "Open Workspace" : "Get Started"}
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  to="/login"
                  className="inline-flex items-center rounded-lg border border-slate-300 bg-white px-5 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Sign In to Account
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* Four Modules */}
        <section className="py-14">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="max-w-2xl">
              <h2 className="text-xl font-semibold text-slate-900">
                Four Connected Intelligent Modules
              </h2>
              <p className="mt-1.5 text-sm text-slate-600">
                Coordinated by OpenRouter orchestration with specialized Groq and
                Gemini intelligence.
              </p>
            </div>

            <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {MODULES.map((mod) => {
                const Icon = mod.icon;
                return (
                  <div
                    key={mod.title}
                    className="flex flex-col rounded-xl border border-slate-200 bg-white p-5"
                  >
                    <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-950 text-white">
                      <Icon className="h-5 w-5" />
                    </div>
                    <h3 className="mt-4 text-base font-semibold text-slate-900">
                      {mod.title}
                    </h3>
                    <p className="mt-1 text-xs font-medium text-blue-800">
                      {mod.provider}
                    </p>
                    <p className="mt-2.5 text-sm leading-relaxed text-slate-600">
                      {mod.description}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* Platform Benefits */}
        <section className="border-t border-slate-200 bg-white py-14">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="grid gap-8 lg:grid-cols-2 lg:items-center">
              <div>
                <h2 className="text-xl font-semibold text-slate-900">
                  Why MSME Nexus AI
                </h2>
                <p className="mt-2 text-sm text-slate-600">
                  Instead of maintaining separate tools for procurement,
                  tenders, networking, and subsidies, enter your enterprise
                  capabilities once and let the central orchestrator route every
                  request.
                </p>
              </div>
              <ul className="space-y-3">
                {BENEFITS.map((benefit) => (
                  <li
                    key={benefit}
                    className="flex items-start gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-sm text-slate-700"
                  >
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
                    <span>{benefit}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-slate-900 py-6 text-slate-400">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 text-xs sm:flex-row sm:px-6">
          <p className="font-medium text-slate-200">
            MSME Nexus AI — Central Platform Foundation
          </p>
          <p>
            FastAPI • React + TypeScript • Supabase PostgreSQL • Multi-LLM
            Orchestration
          </p>
        </div>
      </footer>
    </div>
  );
}

