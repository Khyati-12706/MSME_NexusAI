import { useEffect, useState } from "react";
import { Cpu, Database, Loader2, Server, UserCheck } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../hooks/useAuth";
import { fetchBackendHealth, fetchDatabaseHealth } from "../services/api";
import { fetchLlmProviders } from "../services/platformService";
import type {
  DatabaseHealthStatus,
  HealthStatus,
  ProviderStatus,
} from "../types";

export function SettingsPage() {
  const { user, business } = useAuth();
  const [apiHealth, setApiHealth] = useState<HealthStatus | null>(null);
  const [dbHealth, setDbHealth] = useState<DatabaseHealthStatus | null>(null);
  const [providers, setProviders] = useState<ProviderStatus[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.allSettled([
      fetchBackendHealth(),
      fetchDatabaseHealth(),
      fetchLlmProviders(),
    ])
      .then(([apiRes, dbRes, provRes]) => {
        if (apiRes.status === "fulfilled") setApiHealth(apiRes.value);
        if (dbRes.status === "fulfilled") setDbHealth(dbRes.value);
        if (provRes.status === "fulfilled") setProviders(provRes.value);
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">
          Platform Settings & Diagnostics
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Inspect your account details, Supabase connectivity, and LLM provider
          configuration.
        </p>
      </div>

      {/* Account Info */}
      <div className="rounded-xl border border-slate-200 bg-white p-6">
        <div className="flex items-center gap-2 text-base font-semibold text-slate-900">
          <UserCheck className="h-4 w-4 text-blue-900" />
          Account & Workspace Summary
        </div>
        <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-xs text-slate-500">Full Name</dt>
            <dd className="mt-0.5 font-medium text-slate-900">
              {user?.full_name || "—"}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Email</dt>
            <dd className="mt-0.5 font-medium text-slate-900">
              {user?.email || "—"}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Registered Business ID</dt>
            <dd className="mt-0.5 font-mono text-xs text-slate-900">
              {business?.id || "Not registered"}
            </dd>
          </div>
        </dl>
      </div>

      {/* System Health */}
      {loading ? (
        <div className="flex items-center gap-2 text-sm text-slate-600">
          <Loader2 className="h-4 w-4 animate-spin text-blue-900" />
          Checking backend and database status...
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <Server className="h-4 w-4 text-blue-900" />
                FastAPI Backend
              </span>
              <StatusBadge
                variant={apiHealth ? "connected" : "error"}
                label={apiHealth ? `Connected (${apiHealth.status})` : "Offline"}
              />
            </div>
            {apiHealth && (
              <p className="mt-2 text-xs text-slate-600">
                Version {apiHealth.version} • Environment:{" "}
                {apiHealth.environment}
              </p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <Database className="h-4 w-4 text-blue-900" />
                Supabase Connection
              </span>
              <StatusBadge
                variant={dbHealth?.reachable ? "connected" : "demo"}
                label={
                  dbHealth?.reachable
                    ? "Connected"
                    : dbHealth?.status || "Unavailable"
                }
              />
            </div>
            <p className="mt-2 text-xs text-slate-600">
              {dbHealth?.detail || "Unable to verify Supabase connectivity."}
            </p>
          </div>
        </div>
      )}

      {/* LLM Providers */}
      <div className="rounded-xl border border-slate-200 bg-white p-6">
        <div className="flex items-center gap-2 text-base font-semibold text-slate-900">
          <Cpu className="h-4 w-4 text-blue-900" />
          Multi-LLM Provider Configuration (Backend `.env`)
        </div>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-2.5 pr-4">Provider</th>
                <th className="py-2.5 pr-4">Configured Model</th>
                <th className="py-2.5 pr-4">Platform Role</th>
                <th className="py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {providers.map((prov) => (
                <tr key={prov.provider}>
                  <td className="py-3 pr-4 font-medium capitalize text-slate-900">
                    {prov.provider}
                  </td>
                  <td className="py-3 pr-4 font-mono text-xs text-slate-700">
                    {prov.model}
                  </td>
                  <td className="py-3 pr-4 text-xs text-slate-600">
                    {prov.role}
                  </td>
                  <td className="py-3">
                    <StatusBadge
                      variant={prov.configured ? "connected" : "pending"}
                      label={prov.configured ? "Configured" : "Not Set"}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

