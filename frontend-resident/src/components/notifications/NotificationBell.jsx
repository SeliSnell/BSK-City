import React, { useEffect, useRef, useState } from "react";
import { Bell, Check, ExternalLink } from "lucide-react";
import { Link } from "react-router-dom";
import apiClient from "../../api/client";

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

function NotificationCard({ notification, markingId, onMarkRead, onNavigate }) {
  return (
    <article
      className={`border-b border-surface-100 px-4 py-4 last:border-b-0 ${
        notification.is_read ? "bg-white" : "bg-primary-50/60"
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-primary-700">
            {notification.category_display}
          </p>
          <h3 className="mt-1 text-sm font-bold text-surface-950">
            {notification.title}
          </h3>
          <p className="mt-1 whitespace-pre-wrap text-sm leading-5 text-surface-600">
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
            onClick={() => onMarkRead(notification)}
            disabled={markingId === notification.id}
            aria-label={`Mark ${notification.title} as read`}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-surface-300 text-primary-800 hover:bg-white disabled:cursor-wait disabled:opacity-50"
          >
            <Check aria-hidden="true" className="h-4 w-4" />
          </button>
        )}
      </div>
      {isInternalActionUrl(notification.action_url) && (
        <Link
          to={notification.action_url}
          onClick={onNavigate}
          className="mt-3 inline-flex min-h-9 items-center gap-1 text-sm font-semibold text-primary-800 hover:underline"
        >
          View details <ExternalLink aria-hidden="true" className="h-3.5 w-3.5" />
        </Link>
      )}
    </article>
  );
}

export function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [markingId, setMarkingId] = useState("");
  const containerRef = useRef(null);

  useEffect(() => {
    let active = true;

    async function loadUnreadCount() {
      try {
        const response = await apiClient.get("/notifications/unread-count/");
        if (active) setUnreadCount(response.data.unread_count);
      } catch (requestError) {
        if (active) setError(requestError);
      }
    }

    loadUnreadCount();
    const intervalId = window.setInterval(loadUnreadCount, 60_000);
    return () => {
      active = false;
      window.clearInterval(intervalId);
    };
  }, []);

  useEffect(() => {
    if (!open) return undefined;
    let active = true;

    async function loadPanel() {
      setLoading(true);
      setError(null);
      try {
        const [notificationsResponse, countResponse] = await Promise.all([
          apiClient.get("/notifications/?page=1&page_size=5"),
          apiClient.get("/notifications/unread-count/"),
        ]);
        if (active) {
          setNotifications(notificationsResponse.data.results);
          setUnreadCount(countResponse.data.unread_count);
        }
      } catch (requestError) {
        if (active) setError(requestError);
      } finally {
        if (active) setLoading(false);
      }
    }

    loadPanel();
    return () => { active = false; };
  }, [open]);

  useEffect(() => {
    if (!open) return undefined;
    function handlePointerDown(event) {
      if (!containerRef.current?.contains(event.target)) setOpen(false);
    }
    function handleKeyDown(event) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  async function markAsRead(notification) {
    setMarkingId(notification.id);
    setError(null);
    try {
      const response = await apiClient.post(
        `/notifications/${notification.id}/read/`,
        {},
      );
      setNotifications((current) => current.map((item) => (
        item.id === notification.id ? response.data : item
      )));
      setUnreadCount((current) => Math.max(0, (current || 0) - 1));
    } catch (requestError) {
      setError(requestError);
    } finally {
      setMarkingId("");
    }
  }

  return (
    <div className="relative" ref={containerRef}>
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-label={
          unreadCount === null
            ? "Notifications"
            : `Notifications, ${unreadCount} unread`
        }
        aria-expanded={open}
        aria-controls="resident-notification-panel"
        className="relative flex h-10 w-10 items-center justify-center rounded-full text-white hover:bg-white/10 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-400 lg:text-primary-800 lg:hover:bg-surface-100"
      >
        <Bell aria-hidden="true" className="h-5 w-5" />
        {unreadCount > 0 && (
          <span
            aria-hidden="true"
            className="absolute -right-1 -top-1 flex min-h-5 min-w-5 items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold leading-none text-white"
          >
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <section
          id="resident-notification-panel"
          aria-label="Recent notifications"
          className="absolute right-0 top-12 z-50 w-[min(92vw,24rem)] overflow-hidden rounded-2xl border border-surface-200 bg-white shadow-xl"
        >
          <div className="flex items-center justify-between border-b border-surface-100 px-4 py-3">
            <div>
              <h2 className="text-sm font-bold text-surface-950">Notifications</h2>
              <p className="mt-0.5 text-xs text-surface-500">
                {unreadCount ?? "—"} unread
              </p>
            </div>
            <Link
              to="/notifications"
              onClick={() => setOpen(false)}
              className="text-xs font-semibold text-primary-800 hover:underline"
            >
              View all
            </Link>
          </div>

          {error && (
            <p role="alert" className="m-3 rounded-lg bg-rose-50 p-3 text-xs text-rose-800">
              {error.message || "Notifications could not be loaded."}
            </p>
          )}
          {loading ? (
            <p role="status" className="px-4 py-6 text-center text-sm text-surface-500">
              Loading notifications...
            </p>
          ) : notifications.length ? (
            <div className="max-h-[min(65vh,28rem)] overflow-y-auto">
              {notifications.map((notification) => (
                <NotificationCard
                  key={notification.id}
                  notification={notification}
                  markingId={markingId}
                  onMarkRead={markAsRead}
                  onNavigate={() => setOpen(false)}
                />
              ))}
            </div>
          ) : !error ? (
            <p className="px-4 py-8 text-center text-sm text-surface-600">
              You’re all caught up.
            </p>
          ) : null}
        </section>
      )}
    </div>
  );
}
