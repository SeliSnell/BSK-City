import React, { useEffect, useState } from "react";
import { Check, ChevronLeft, ChevronRight, ExternalLink } from "lucide-react";
import { Link } from "react-router-dom";
import apiClient from "../api/client";

function isInternalActionUrl(actionUrl) {
  return typeof actionUrl === "string"
    && actionUrl.startsWith("/")
    && !actionUrl.startsWith("//")
    && !actionUrl.includes("\\");
}

function formatNotificationDate(value) {
  if (!value) return "Date unavailable";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function ResidentNotificationPage() {
  const [pageData, setPageData] = useState(null);
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [markingId, setMarkingId] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadNotifications() {
      setLoading(true);
      setError(null);
      const query = new URLSearchParams({
        page: String(page),
        page_size: "20",
      });
      if (unreadOnly) query.set("unread_only", "true");

      try {
        const [notificationsResponse, countResponse] = await Promise.all([
          apiClient.get(`/notifications/?${query.toString()}`),
          apiClient.get("/notifications/unread-count/"),
        ]);
        if (active) {
          setPageData(notificationsResponse.data);
          setUnreadCount(countResponse.data.unread_count);
        }
      } catch (requestError) {
        if (active) setError(requestError);
      } finally {
        if (active) setLoading(false);
      }
    }

    loadNotifications();
    return () => { active = false; };
  }, [page, unreadOnly, reloadKey]);

  async function markAsRead(notification) {
    setMarkingId(notification.id);
    setError(null);
    try {
      const response = await apiClient.post(
        `/notifications/${notification.id}/read/`,
        {},
      );
      setPageData((current) => ({
        ...current,
        results: unreadOnly
          ? current.results.filter((item) => item.id !== notification.id)
          : current.results.map((item) => (
            item.id === notification.id ? response.data : item
          )),
      }));
      setUnreadCount((current) => Math.max(0, current - 1));
      if (unreadOnly) setReloadKey((key) => key + 1);
    } catch (requestError) {
      setError(requestError);
    } finally {
      setMarkingId("");
    }
  }

  function changeFilter(showUnreadOnly) {
    setUnreadOnly(showUnreadOnly);
    setPage(1);
  }

  if (loading && !pageData) {
    return (
      <div role="status" className="rounded-2xl border border-surface-200 bg-white p-6 text-sm text-surface-600 shadow-sm">
        Loading your notifications...
      </div>
    );
  }

  if (error && !pageData) {
    return (
      <section className="rounded-2xl border border-rose-200 bg-white p-6 shadow-sm">
        <h1 className="text-lg font-bold text-surface-950">Notifications could not be loaded</h1>
        <p role="alert" className="mt-2 text-sm text-surface-600">
          {error.message || "The notification service is unavailable. Please try again."}
        </p>
        <button
          type="button"
          onClick={() => setReloadKey((key) => key + 1)}
          className="mt-4 min-h-11 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900"
        >
          Try again
        </button>
      </section>
    );
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">
            Resident portal
          </p>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-surface-950">Notifications</h1>
          <p className="mt-1 text-sm leading-6 text-surface-600">
            {unreadCount} unread update{unreadCount === 1 ? "" : "s"} for your account.
          </p>
        </div>
        <div className="inline-flex rounded-xl border border-surface-200 bg-white p-1">
          <button
            type="button"
            aria-pressed={!unreadOnly}
            onClick={() => changeFilter(false)}
            className={`min-h-9 rounded-lg px-3 text-sm font-semibold ${
              unreadOnly ? "text-surface-600" : "bg-primary-950 text-white"
            }`}
          >
            All
          </button>
          <button
            type="button"
            aria-pressed={unreadOnly}
            onClick={() => changeFilter(true)}
            className={`min-h-9 rounded-lg px-3 text-sm font-semibold ${
              unreadOnly ? "bg-primary-950 text-white" : "text-surface-600"
            }`}
          >
            Unread
          </button>
        </div>
      </header>

      {error && (
        <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {error.message || "The notification could not be updated. Please try again."}
        </p>
      )}
      {loading && pageData && (
        <p role="status" className="text-sm text-surface-500">Refreshing notifications...</p>
      )}

      {pageData?.results.length ? (
        <section aria-label="Notification feed" className="overflow-hidden rounded-2xl border border-surface-200 bg-white shadow-sm">
          <ul className="divide-y divide-surface-100">
            {pageData.results.map((notification) => (
              <li
                key={notification.id}
                className={`p-5 sm:p-6 ${
                  notification.is_read ? "bg-white" : "bg-primary-50/50"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-xs font-semibold uppercase tracking-wide text-primary-700">
                      {notification.category_display}
                    </p>
                    <h2 className="mt-1 text-base font-bold text-surface-950">
                      {notification.title}
                    </h2>
                    <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-surface-700">
                      {notification.message}
                    </p>
                    <time
                      className="mt-2 block text-xs text-surface-500"
                      dateTime={notification.created_at}
                    >
                      {formatNotificationDate(notification.created_at)}
                    </time>
                  </div>
                  {!notification.is_read && (
                    <button
                      type="button"
                      onClick={() => markAsRead(notification)}
                      disabled={markingId === notification.id}
                      className="inline-flex min-h-10 shrink-0 items-center gap-2 rounded-xl border border-surface-300 px-3 text-sm font-semibold text-primary-800 hover:bg-white disabled:cursor-wait disabled:opacity-60"
                    >
                      <Check aria-hidden="true" className="h-4 w-4" />
                      {markingId === notification.id ? "Saving..." : "Mark as read"}
                    </button>
                  )}
                </div>
                {isInternalActionUrl(notification.action_url) && (
                  <Link
                    to={notification.action_url}
                    className="mt-3 inline-flex min-h-9 items-center gap-2 text-sm font-semibold text-primary-800 hover:underline"
                  >
                    View details <ExternalLink aria-hidden="true" className="h-3.5 w-3.5" />
                  </Link>
                )}
              </li>
            ))}
          </ul>

          <div className="flex items-center justify-between gap-3 border-t border-surface-100 px-5 py-3">
            <p className="text-xs text-surface-500">
              Page {pageData.page} of {pageData.total_pages}
            </p>
            <div className="flex items-center gap-2">
              <button
                type="button"
                aria-label="Previous notifications page"
                disabled={!pageData.previous}
                onClick={() => setPage((current) => Math.max(1, current - 1))}
                className="flex h-9 w-9 items-center justify-center rounded-lg border border-surface-300 text-surface-700 hover:bg-surface-50 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ChevronLeft aria-hidden="true" className="h-4 w-4" />
              </button>
              <button
                type="button"
                aria-label="Next notifications page"
                disabled={!pageData.next}
                onClick={() => setPage((current) => current + 1)}
                className="flex h-9 w-9 items-center justify-center rounded-lg border border-surface-300 text-surface-700 hover:bg-surface-50 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ChevronRight aria-hidden="true" className="h-4 w-4" />
              </button>
            </div>
          </div>
        </section>
      ) : (
        <section className="rounded-2xl border border-surface-200 bg-white p-8 text-center shadow-sm">
          <h2 className="text-lg font-bold text-surface-950">
            {unreadOnly ? "No unread notifications" : "No notifications yet"}
          </h2>
          <p className="mt-1 text-sm text-surface-600">
            {unreadOnly
              ? "You’re all caught up."
              : "Important updates about your tenancy will appear here."}
          </p>
        </section>
      )}
    </div>
  );
}
