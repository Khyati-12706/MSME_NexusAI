import type { LucideIcon } from "lucide-react";
import { ArrowRight, Clock, Cpu, Server } from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "./StatusBadge";

interface ModulePlaceholderProps {
  name: string;
  tagline: string;
  description: string;
  icon: LucideIcon;
  assignedProvider: string;
  expectedEndpoint: string;
  ownerTeam: string;
  plannedCapabilities: string[];
}

export function ModulePlaceholder({
  name,
  tagline,
  description,
  icon: Icon,
  assignedProvider,
  expectedEndpoint,
  ownerTeam,
  plannedCapabilities,
}: ModulePlaceholderProps) {
  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-blue-950 text-white">
              <Icon className="h-6 w-6" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <h1 className="text-xl font-semibold text-slate-900">{name}</h1>
                <StatusBadge
                  variant="demo"
                  label="In Development — Module Pending"
                />
              </div>
              <p className="mt-1 text-sm font-medium text-blue-900">{tagline}</p>
              <p className="mt-2 max-w-2xl text-sm text-slate-600">
                {description}
              </p>
            </div>
          </div>

          <Link
            to="/dashboard/assistant"
            className="inline-flex shrink-0 items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Test Routing in AI Assistant
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="mt-6 grid gap-4 border-t border-slate-200 pt-6 sm:grid-cols-3">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-500">
              <Cpu className="h-4 w-4 text-blue-900" />
              Assigned LLM Provider
            </div>
            <p className="mt-1.5 text-sm font-semibold text-slate-900">
              {assignedProvider}
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-500">
              <Server className="h-4 w-4 text-blue-900" />
              Shared API Contract
            </div>
            <p className="mt-1.5 font-mono text-xs font-semibold text-slate-900">
              {expectedEndpoint}
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-500">
              <Clock className="h-4 w-4 text-blue-900" />
              Development Ownership
            </div>
            <p className="mt-1.5 text-sm font-semibold text-slate-900">
              {ownerTeam}
            </p>
          </div>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">
          Planned Module Capabilities
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          This module integrates with the shared{" "}
          <span className="font-mono text-xs font-medium text-slate-800">
            business_id
          </span>{" "}
          profile and Central AI Orchestrator once connected.
        </p>
        <ul className="mt-4 grid gap-3 sm:grid-cols-2">
          {plannedCapabilities.map((item) => (
            <li
              key={item}
              className="flex items-start gap-2.5 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700"
            >
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-900" />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

