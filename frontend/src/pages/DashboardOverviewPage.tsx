import { useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  Bell,
  Building2,
  CheckCircle2,
  Loader2,
} from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../components/StatusBadge";
import { getApiErrorMessage } from "../services/api";
import { fetchDashboardOverview } from "../services/platformService";
import type { DashboardOverview } from "../types";

export function DashboardOverviewPage() {
  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchDashboardOverview()
      .then((data) => {
        if (active) {
          setOverview(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(
            getApiErrorMessage(err, "Unable to load dashboard overview.")
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20 text-sm text-slate-600">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-blue-900" />
        Loading dashboard overview...
      </div>
    );
  }

  if (error || !overview) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-800">
        <div className="flex items-center gap-2 font-semibold">
          <AlertCircle className="h-4 w-4" />
          Unable to load dashboard
        </div>
        <p className="mt-1">{error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Dashboard Overview
          </h1>
          <p className="text-sm text-slate-600">
            Central enterprise summary, profile readiness, and connected module
            status.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <StatusBadge variant="live" label="Profile & Notifications: Live" />
          <StatusBadge
            variant="demo"
            label="Module Metrics: Awaiting Integration"
          />
        </div>
      </div>

      {/* Business Profile Completion Banner */}
      <div className="rounded-xl border border-slate-200 bg-white p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-950 text-white">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold text-slate-900">
                  Business Profile Completion
                </h2>
                <StatusBadge variant="live" label="Live" />
              </div>
              <p className="mt-0.5 text-sm text-slate-600">
                {overview.has_business && overview.business
                  ? `${overview.business.business_name} (${overview.business.industry} • ${overview.business.state})`
                  : "Register your MSME profile to share capabilities across all four AI services."}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-4">
            <span className="text-2xl font-bold text-blue-950">
              {overview.profile_completion}%
            </span>
            <Link
              to={
                overview.has_business
                  ? "/dashboard/business"
                  : "/business/register"
              }
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white hover:bg-blue-900"
            >
              {overview.has_business ? "Manage Profile" : "Register Business"}
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>

        <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
          <div
            className="h-full rounded-full bg-blue-900 transition-all"
            style={{ width: `${overview.profile_completion}%` }}
          />
        </div>

        {overview.missing_fields.length > 0 && (
          <p className="mt-3 text-xs text-slate-500">
            Missing or optional fields:{" "}
            <span className="font-medium text-slate-700">
              {overview.missing_fields.join(", ")}
            </span>
          </p>
        )}
      </div>

      {/* 5 Metric Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {overview.metrics.map((metric) => (
          <div
            key={metric.key}
            className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4"
          >
            <div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-slate-500">
                  {metric.module}
                </span>
                <StatusBadge
                  variant={metric.is_demo ? "demo" : "live"}
                  label={metric.is_demo ? "Pending" : "Live"}
                />
              </div>
              <p className="mt-2 text-sm font-medium text-slate-700">
                {metric.label}
              </p>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                {metric.value}
              </p>
            </div>
            <p className="mt-3 text-[11px] leading-snug text-slate-500">
              {metric.note}
            </p>
          </div>
        ))}
      </div>

      {/* Recent Notifications + Quick Actions */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Recent Notifications */}
        <div className="rounded-xl border border-slate-200 bg-white p-6 lg:col-span-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-blue-900" />
              <h2 className="text-base font-semibold text-slate-900">
                Recent Notifications
              </h2>
              <StatusBadge variant="live" label="Live" />
            </div>
            <Link
              to="/dashboard/notifications"
              className="text-xs font-medium text-blue-900 hover:underline"
            >
              View all ({overview.unread_notifications_count} unread)
            </Link>
          </div>

          {overview.recent_notifications.length === 0 ? (
            <div className="mt-6 rounded-lg border border-dashed border-slate-200 bg-slate-50 p-6 text-center">
              <p className="text-sm font-medium text-slate-700">
                No notifications yet
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Platform alerts and connected module updates will appear here.
              </p>
            </div>
          ) : (
            <ul className="mt-4 divide-y divide-slate-100">
              {overview.recent_notifications.map((note) => (
                <li key={note.id} className="py-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium text-slate-900">
                          {note.title}
                        </span>
                        {!note.is_read && (
                          <span className="h-2 w-2 rounded-full bg-blue-700" />
                        )}
                      </div>
                      <p className="mt-0.5 text-xs text-slate-600">
                        {note.message}
                      </p>
                    </div>
                    <span className="shrink-0 text-[11px] text-slate-400">
                      {new Date(note.created_at).toLocaleDateString()}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Quick Actions */}
        <div className="rounded-xl border border-slate-200 bg-white p-6">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-blue-900" />
            <h2 className="text-base font-semibold text-slate-900">
              Quick Actions
            </h2>
          </div>

          <div className="mt-4 space-y-2.5">
            {overview.quick_actions.map((action) => (
              <Link
                key={action.route}
                to={action.route}
                className="block rounded-lg border border-slate-200 bg-slate-50 p-3 transition-colors hover:border-blue-300 hover:bg-blue-50/50"
              >
                <div className="flex items-center justify-between text-sm font-medium text-slate-900">
                  <span>{action.label}</span>
                  <ArrowRight className="h-4 w-4 text-slate-400" />
                </div>
                <p className="mt-0.5 text-xs text-slate-600">
                  {action.description}
                </p>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

