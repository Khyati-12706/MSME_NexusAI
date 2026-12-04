import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Briefcase, Loader2, Network, Plus, Search, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuth } from "../../hooks/useAuth";
import { getApiErrorMessage } from "../../services/api";
import {
  createCollaboration,
  discoverBusinesses,
  fetchCollaborations,
  fetchWorkspaces,
  matchBusinesses,
  type CollaborationRequestItem,
  type PublicBusinessCard,
  type WorkspaceItem,
} from "./msmeConnectApi";

type TabKey = "discover" | "collaborations" | "workspaces";

export function MsmeConnectWorkspace() {
  const { business } = useAuth();
  const [activeTab, setActiveTab] = useState<TabKey>("discover");
  const [businesses, setBusinesses] = useState<PublicBusinessCard[]>([]);
  const [matches, setMatches] = useState<PublicBusinessCard[]>([]);
  const [collaborations, setCollaborations] = useState<CollaborationRequestItem[]>([]);
  const [workspaces, setWorkspaces] = useState<WorkspaceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [matchQuery, setMatchQuery] = useState("");
  const [matchType, setMatchType] = useState<"supplier" | "buyer" | "collaboration">(
    "collaboration"
  );
  const [matching, setMatching] = useState(false);

  const [collabTitle, setCollabTitle] = useState("");
  const [collabCaps, setCollabCaps] = useState("");
  const [collabDesc, setCollabDesc] = useState("");

  const loadAll = useCallback(async () => {
    if (!business) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [disc, collabs, ws] = await Promise.all([
        discoverBusinesses(business.id),
        fetchCollaborations(business.id),
        fetchWorkspaces(business.id),
      ]);
      setBusinesses(disc);
      setCollaborations(collabs);
      setWorkspaces(ws);
      setError(null);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load MSME Connect data."));
    } finally {
      setLoading(false);
    }
  }, [business]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  if (!business) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
        <Network className="mx-auto h-8 w-8 text-blue-900" />
        <h2 className="mt-3 text-base font-semibold text-slate-900">
          Business Profile Required
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Register your MSME profile to discover partners and join collaboration workspaces.
        </p>
        <Link
          to="/business/register"
          className="mt-4 inline-flex rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white"
        >
          Register Business
        </Link>
      </div>
    );
  }

  async function handleRunMatch(e: FormEvent) {
    e.preventDefault();
    if (!business || !matchQuery.trim()) return;
    setMatching(true);
    try {
      const res = await matchBusinesses({
        business_id: business.id,
        match_type: matchType,
        query: matchQuery.trim(),
      });
      setMatches(res.matches);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to run AI matching."));
    } finally {
      setMatching(false);
    }
  }

  async function handleCreateCollab(e: FormEvent) {
    e.preventDefault();
    if (!business || !collabTitle.trim()) return;
    try {
      await createCollaboration({
        creator_business_id: business.id,
        opportunity_title: collabTitle.trim(),
        description: collabDesc.trim(),
        required_capabilities: collabCaps
          .split(",")
          .map((c) => c.trim())
          .filter(Boolean),
      });
      setCollabTitle("");
      setCollabCaps("");
      setCollabDesc("");
      await loadAll();
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to create collaboration request."));
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">MSME Connect</h1>
          <p className="text-sm text-slate-600">
            Privacy-aware business discovery, AI capability matching, and collaboration workspaces.
          </p>
        </div>
        <StatusBadge variant="live" label="Connected to Backend" />
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {(
          [
            ["discover", "Discovery & AI Matching"],
            ["collaborations", "Collaboration Requests"],
            ["workspaces", "Shared Workspaces"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setActiveTab(key)}
            className={`rounded-lg px-3.5 py-2 text-sm font-medium ${
              activeTab === key
                ? "bg-blue-950 text-white"
                : "bg-white text-slate-700 hover:bg-slate-100"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-16 text-sm text-slate-600">
          <Loader2 className="mr-2 h-4 w-4 animate-spin text-blue-900" />
          Loading MSME Connect...
        </div>
      ) : (
        <>
          {activeTab === "discover" && (
            <div className="space-y-6">
              <form
                onSubmit={handleRunMatch}
                className="rounded-xl border border-slate-200 bg-white p-5"
              >
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Search className="h-4 w-4 text-blue-900" />
                  AI Supplier / Buyer / Collaboration Matcher
                </h2>
                <div className="mt-3 grid gap-3 sm:grid-cols-4">
                  <select
                    value={matchType}
                    onChange={(e) =>
                      setMatchType(
                        e.target.value as "supplier" | "buyer" | "collaboration"
                      )
                    }
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    <option value="collaboration">Collaboration Partner</option>
                    <option value="supplier">Supplier Discovery</option>
                    <option value="buyer">Buyer Discovery</option>
                  </select>
                  <input
                    required
                    value={matchQuery}
                    onChange={(e) => setMatchQuery(e.target.value)}
                    placeholder="e.g., Find cotton yarn suppliers or CNC fabrication partners"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
                  />
                  <button
                    type="submit"
                    disabled={matching}
                    className="rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
                  >
                    {matching ? "Matching..." : "Find Matches"}
                  </button>
                </div>
              </form>

              {matches.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Top Ranked Matches
                  </h3>
                  <div className="grid gap-4 sm:grid-cols-2">
                    {matches.map((m) => (
                      <div
                        key={m.business_id}
                        className="rounded-xl border border-blue-200 bg-white p-5"
                      >
                        <div className="flex items-center justify-between">
                          <h4 className="font-semibold text-slate-900">
                            {m.business_name}
                          </h4>
                          <StatusBadge
                            variant="live"
                            label={`Score: ${m.match_score ?? 0}/100`}
                          />
                        </div>
                        <p className="mt-1 text-xs text-slate-500">
                          {m.industry} • {m.location}, {m.state}
                        </p>
                        <p className="mt-2 text-xs text-slate-700">
                          {m.match_explanation}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="space-y-3">
                <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Users className="h-4 w-4 text-blue-900" />
                  Registered MSME Directory ({businesses.length})
                </h3>
                {businesses.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-slate-200 bg-white p-6 text-center text-sm text-slate-500">
                    No other public/registered MSME profiles found yet.
                  </p>
                ) : (
                  <div className="grid gap-4 sm:grid-cols-2">
                    {businesses.map((biz) => (
                      <div
                        key={biz.business_id}
                        className="rounded-xl border border-slate-200 bg-white p-5"
                      >
                        <h4 className="font-semibold text-slate-900">
                          {biz.business_name}
                        </h4>
                        <p className="mt-1 text-xs text-slate-500">
                          {biz.industry} • {biz.location}, {biz.state}
                        </p>
                        <p className="mt-2 text-xs text-slate-700">
                          Products: {biz.products.join(", ") || "—"}
                        </p>
                        <p className="mt-1 text-xs text-slate-700">
                          Services: {biz.services.join(", ") || "—"}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {activeTab === "collaborations" && (
            <div className="space-y-6">
              <form
                onSubmit={handleCreateCollab}
                className="rounded-xl border border-slate-200 bg-white p-5"
              >
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Plus className="h-4 w-4 text-blue-900" />
                  Create Collaboration Requirement
                </h2>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <input
                    required
                    value={collabTitle}
                    onChange={(e) => setCollabTitle(e.target.value)}
                    placeholder="Opportunity Title (e.g., Industrial Tender Consortium)"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    value={collabCaps}
                    onChange={(e) => setCollabCaps(e.target.value)}
                    placeholder="Required capabilities (comma separated)"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    value={collabDesc}
                    onChange={(e) => setCollabDesc(e.target.value)}
                    placeholder="Opportunity description"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
                  />
                </div>
                <div className="mt-3 flex justify-end">
                  <button
                    type="submit"
                    className="rounded-lg bg-blue-950 px-4 py-2 text-xs font-medium text-white hover:bg-blue-900"
                  >
                    Create Request
                  </button>
                </div>
              </form>

              <div className="space-y-3">
                {collaborations.map((c) => (
                  <div
                    key={c.id}
                    className="rounded-xl border border-slate-200 bg-white p-5"
                  >
                    <div className="flex items-center justify-between">
                      <h3 className="font-semibold text-slate-900">
                        {c.opportunity_title}
                      </h3>
                      <StatusBadge variant="pending" label={c.status} />
                    </div>
                    <p className="mt-1 text-sm text-slate-600">{c.description}</p>
                    <p className="mt-2 text-xs text-slate-500">
                      Capabilities: {c.required_capabilities.join(", ") || "—"}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === "workspaces" && (
            <div className="space-y-3">
              {workspaces.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 bg-white p-8 text-center">
                  <Briefcase className="mx-auto h-8 w-8 text-slate-400" />
                  <p className="mt-2 text-sm font-medium text-slate-700">
                    No active collaboration workspaces yet
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Workspaces are created automatically when a collaboration invitation is accepted.
                  </p>
                </div>
              ) : (
                workspaces.map((ws) => (
                  <div
                    key={ws.id}
                    className="rounded-xl border border-slate-200 bg-white p-5"
                  >
                    <div className="flex items-center justify-between">
                      <h3 className="font-semibold text-slate-900">
                        {ws.workspace_name}
                      </h3>
                      <StatusBadge variant="live" label={ws.status} />
                    </div>
                  </div>
                ))
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
