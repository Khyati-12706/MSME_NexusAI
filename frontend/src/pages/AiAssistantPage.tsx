import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, Bot, Cpu, Loader2, Send } from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../hooks/useAuth";
import { getApiErrorMessage } from "../services/api";
import {
  executeOrchestratorQuery,
  fetchLlmProviders,
} from "../services/platformService";
import type { OrchestratorExecuteResponse, ProviderStatus } from "../types";

const SAMPLE_PROMPTS = [
  "My supplier is delaying raw material delivery. Find another supplier.",
  "Find tenders suitable for my manufacturing business.",
  "Find other businesses that can collaborate with us.",
  "Which government schemes might suit my business?",
];

export function AiAssistantPage() {
  const { business } = useAuth();
  const [query, setQuery] = useState("");
  const [taskType, setTaskType] = useState("auto");
  const [providers, setProviders] = useState<ProviderStatus[]>([]);
  const [response, setResponse] = useState<OrchestratorExecuteResponse | null>(
    null
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchLlmProviders()
      .then(setProviders)
      .catch(() => {
        // Provider diagnostics remain optional on this view
      });
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!business || !query.trim()) return;

    setLoading(true);
    setError(null);
    try {
      const result = await executeOrchestratorQuery({
        business_id: business.id,
        user_query: query.trim(),
        task_type: taskType,
      });
      setResponse(result);
    } catch (err) {
      setError(
        getApiErrorMessage(err, "Unable to execute AI orchestrator request.")
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Central AI Assistant & Orchestrator
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Routes your business request to SupplyGuard, TenderPilot, MSME
            Connect, SchemeSense, or the Central OpenRouter Assistant.
          </p>
        </div>
      </div>

      {/* LLM Provider Status Strip */}
      {providers.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-3">
          {providers.map((item) => (
            <div
              key={item.provider}
              className="rounded-xl border border-slate-200 bg-white p-4"
            >
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-sm font-semibold capitalize text-slate-900">
                  <Cpu className="h-4 w-4 text-blue-900" />
                  {item.provider}
                </span>
                <StatusBadge
                  variant={item.configured ? "connected" : "pending"}
                  label={item.configured ? "API Key Set" : "Key Missing"}
                />
              </div>
              <p className="mt-1 font-mono text-xs text-slate-500">
                {item.model}
              </p>
              <p className="mt-1.5 text-xs text-slate-600">{item.role}</p>
            </div>
          ))}
        </div>
      )}

      {!business ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
          <Bot className="mx-auto h-8 w-8 text-blue-900" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">
            Business Profile Required
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            The Central AI Orchestrator requires an active{" "}
            <span className="font-mono text-xs">business_id</span> context.
          </p>
          <Link
            to="/business/register"
            className="mt-4 inline-flex rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white hover:bg-blue-900"
          >
            Register Business
          </Link>
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white p-6">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-4">
              <div className="sm:col-span-3">
                <label className="block text-sm font-medium text-slate-700">
                  Ask the Central AI Orchestrator
                </label>
                <textarea
                  rows={3}
                  required
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Describe what your business needs (procurement, tenders, partners, or schemes)..."
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus:border-blue-900 focus:outline-none focus:ring-1 focus:ring-blue-900"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Routing Mode
                </label>
                <select
                  value={taskType}
                  onChange={(e) => setTaskType(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-900 focus:outline-none"
                >
                  <option value="auto">Auto Detect</option>
                  <option value="supplyguard">SupplyGuard</option>
                  <option value="tenderpilot">TenderPilot</option>
                  <option value="msme_connect">MSME Connect</option>
                  <option value="schemesense">SchemeSense</option>
                  <option value="general_platform">General Platform</option>
                </select>

                <button
                  type="submit"
                  disabled={loading}
                  className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
                >
                  {loading ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Send className="h-4 w-4" />
                  )}
                  <span>{loading ? "Routing..." : "Execute"}</span>
                </button>
              </div>
            </div>
          </form>

          <div className="mt-4 border-t border-slate-200 pt-4">
            <p className="text-xs font-medium text-slate-500">
              Try routing test prompts:
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              {SAMPLE_PROMPTS.map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => setQuery(sample)}
                  className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-left text-xs text-slate-700 hover:border-blue-300 hover:bg-blue-50"
                >
                  {sample}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {response && (
        <div className="rounded-xl border border-slate-200 bg-white p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-slate-900">
              Orchestrator Decision & Output
            </h2>
            <div className="flex items-center gap-2">
              <StatusBadge
                variant={response.module_connected ? "live" : "demo"}
                label={
                  response.module_connected
                    ? "Module Connected"
                    : "Module Not Connected"
                }
              />
              <StatusBadge
                variant="pending"
                label={`Provider: ${response.assigned_provider}`}
              />
            </div>
          </div>

          <dl className="mt-4 grid gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs sm:grid-cols-4">
            <div>
              <dt className="text-slate-500">Routed Module</dt>
              <dd className="mt-0.5 font-semibold text-slate-900">
                {response.routed_module}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Assigned LLM</dt>
              <dd className="mt-0.5 font-semibold capitalize text-slate-900">
                {response.assigned_provider}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Routing Method</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {response.routing_method}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Expected Endpoint</dt>
              <dd className="mt-0.5 font-mono text-slate-900">
                {response.expected_endpoint || "Central Assistant"}
              </dd>
            </div>
          </dl>

          <div className="mt-4 rounded-lg border border-slate-200 p-4">
            <p className="text-sm font-medium text-slate-900">
              {response.message}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Routing reason: {response.routing_reason}
            </p>
            {typeof response.result?.answer === "string" && (
              <div className="mt-3 whitespace-pre-wrap border-t border-slate-200 pt-3 text-sm text-slate-700">
                {response.result.answer}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

