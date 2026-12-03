import { useEffect, useState } from "react";
import { Building2, CheckCircle2, AlertCircle, Loader2 } from "lucide-react";
import { fetchBackendHealth, type HealthStatus } from "./services/api";

function App() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    let active = true;

    fetchBackendHealth()
      .then((data) => {
        if (active) {
          setHealth(data);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          const message =
            err instanceof Error
              ? err.message
              : "Unable to connect to backend API";
          setError(message);
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-900">
                MSME Nexus AI
              </h1>
              <p className="text-xs text-slate-500">
                Phase 1 — Core Platform Foundation
              </p>
            </div>
          </div>
          <span className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
            v0.1.0
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-10">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-lg font-semibold text-slate-900">
            One platform. Four AI business services. One connected MSME ecosystem.
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            The React + TypeScript + Vite frontend shell and FastAPI backend
            foundation are initialized.
          </p>

          <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-slate-700">
                Backend API Connectivity (/api/health)
              </span>
              {loading ? (
                <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Checking...
                </span>
              ) : health ? (
                <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700">
                  <CheckCircle2 className="h-4 w-4" />
                  Connected ({health.status})
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 text-xs font-medium text-rose-700">
                  <AlertCircle className="h-4 w-4" />
                  Disconnected
                </span>
              )}
            </div>

            {health && (
              <dl className="mt-3 grid grid-cols-2 gap-3 border-t border-slate-200 pt-3 text-xs sm:grid-cols-4">
                <div>
                  <dt className="text-slate-500">Service</dt>
                  <dd className="font-medium text-slate-900">{health.service}</dd>
                </div>
                <div>
                  <dt className="text-slate-500">Version</dt>
                  <dd className="font-medium text-slate-900">{health.version}</dd>
                </div>
                <div>
                  <dt className="text-slate-500">Environment</dt>
                  <dd className="font-medium text-slate-900">
                    {health.environment}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">Timestamp</dt>
                  <dd className="truncate font-medium text-slate-900">
                    {health.timestamp}
                  </dd>
                </div>
              </dl>
            )}

            {error && (
              <p className="mt-2 text-xs text-rose-600">
                {error}. Start the FastAPI server on port 8000 to verify
                connectivity.
              </p>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;

