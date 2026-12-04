import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertCircle, Bell, Check, Loader2, Plus } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../hooks/useAuth";
import { getApiErrorMessage } from "../services/api";
import {
  createNotification,
  fetchNotifications,
  markNotificationAsRead,
} from "../services/platformService";
import type { NotificationItem } from "../types";

export function NotificationsPage() {
  const { business } = useAuth();
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [creating, setCreating] = useState(false);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetchNotifications(business?.id);
      setNotifications(res.notifications);
      setUnreadCount(res.unread_count);
      setError(null);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to fetch notifications."));
    } finally {
      setLoading(false);
    }
  }, [business?.id]);

  useEffect(() => {
    void loadNotifications();
  }, [loadNotifications]);

  async function handleMarkRead(id: string) {
    try {
      const updated = await markNotificationAsRead(id);
      setNotifications((prev) =>
        prev.map((item) => (item.id === id ? updated : item))
      );
      setUnreadCount((prev) => Math.max(0, prev - 1));
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not mark notification as read."));
    }
  }

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    if (!business) return;

    setCreating(true);
    setError(null);
    try {
      const created = await createNotification({
        business_id: business.id,
        title: title.trim(),
        message: message.trim(),
        notification_type: "info",
        source_module: "platform",
      });
      setNotifications((prev) => [created, ...prev]);
      setUnreadCount((prev) => prev + 1);
      setTitle("");
      setMessage("");
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to create notification."));
    } finally {
      setCreating(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-semibold text-slate-900">
              Notifications
            </h1>
            <StatusBadge variant="live" label={`${unreadCount} Unread`} />
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Live alerts and operational updates stored in Supabase PostgreSQL.
          </p>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {business && (
        <form
          onSubmit={handleCreate}
          className="rounded-xl border border-slate-200 bg-white p-5"
        >
          <h2 className="text-sm font-semibold text-slate-900">
            Create Platform Note / Alert
          </h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Notification title"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-900 focus:outline-none"
            />
            <input
              type="text"
              required
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Notification message"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-900 focus:outline-none sm:col-span-2"
            />
          </div>
          <div className="mt-3 flex justify-end">
            <button
              type="submit"
              disabled={creating}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-950 px-4 py-2 text-xs font-medium text-white hover:bg-blue-900 disabled:opacity-60"
            >
              {creating ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Plus className="h-3.5 w-3.5" />
              )}
              <span>Add Notification</span>
            </button>
          </div>
        </form>
      )}

      <div className="rounded-xl border border-slate-200 bg-white">
        {loading ? (
          <div className="flex items-center justify-center p-10 text-sm text-slate-600">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-blue-900" />
            Loading notifications...
          </div>
        ) : notifications.length === 0 ? (
          <div className="p-10 text-center">
            <Bell className="mx-auto h-8 w-8 text-slate-400" />
            <p className="mt-3 text-sm font-medium text-slate-800">
              No notifications found
            </p>
            <p className="mt-1 text-xs text-slate-500">
              {business
                ? "New alerts from the platform or modules will appear here."
                : "Register a business profile first to receive business-scoped notifications."}
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-slate-200">
            {notifications.map((item) => (
              <li
                key={item.id}
                className={`flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between ${
                  item.is_read ? "bg-white" : "bg-blue-50/30"
                }`}
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">
                      {item.title}
                    </span>
                    <StatusBadge
                      variant={item.is_read ? "pending" : "live"}
                      label={item.is_read ? "Read" : "Unread"}
                    />
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                      {item.source_module}
                    </span>
                  </div>
                  <p className="mt-1 text-sm text-slate-600">{item.message}</p>
                  <p className="mt-1 text-xs text-slate-400">
                    {new Date(item.created_at).toLocaleString()}
                  </p>
                </div>

                {!item.is_read && (
                  <button
                    type="button"
                    onClick={() => handleMarkRead(item.id)}
                    className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Check className="h-3.5 w-3.5" />
                    Mark as read
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

