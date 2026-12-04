import React, { useEffect, useState } from "react";
import {
  ArrowLeft,
  Building2,
  CircleAlert,
  LoaderCircle,
  Mail,
  Pencil,
  Phone,
  Plus,
  Search,
  Trash2,
  UserRound,
  Wrench,
  X,
} from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import apiClient from "../api/client";

const serviceCategories = [
  ["PLUMBING", "Plumbing"],
  ["ELECTRICAL", "Electrical"],
  ["STRUCTURAL", "Structural"],
  ["AIR_CONDITIONING", "Air conditioning"],
  ["DOORS_WINDOWS", "Doors and windows"],
  ["PAINTING", "Painting"],
  ["SECURITY", "Security"],
  ["LANDSCAPING", "Landscaping"],
  ["GENERAL", "General"],
  ["OTHER", "Other"],
];

const statusOptions = [
  ["ACTIVE", "Active"],
  ["INACTIVE", "Inactive"],
];

const emptyForm = {
  name: "",
  company_name: "",
  service_category: "GENERAL",
  email: "",
  phone: "",
  status: "ACTIVE",
  user: "",
};

function getErrorMessage(error, fallback) {
  return error?.message || fallback;
}

function fieldError(error, field) {
  const value = error?.errors?.[field];
  return Array.isArray(value) ? value[0] : value;
}

function ContractorFormDialog({ contractor, onClose, onSaved }) {
  const [form, setForm] = useState(() => ({
    ...emptyForm,
    ...(contractor || {}),
    user: contractor?.user ? String(contractor.user) : "",
  }));
  const [users, setUsers] = useState([]);
  const [usersLoading, setUsersLoading] = useState(true);
  const [usersError, setUsersError] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const currentUserId = contractor?.user ? String(contractor.user) : "";

  useEffect(() => {
    let active = true;
    async function loadContractorUsers() {
      setUsersLoading(true);
      setUsersError("");
      try {
        const response = await apiClient.get("/maintenance/work-order-assignees/");
        const seen = new Set();
        const options = (response.data || [])
          .filter(
            (assignee) =>
              assignee.role === "CONTRACTOR" &&
              (assignee.assignment_type === "USER" ||
                String(assignee.user_id) === currentUserId),
          )
          .map((assignee) => ({
            id: String(assignee.user_id || assignee.id),
            name: assignee.name,
            email: assignee.email,
          }))
          .filter((assignee) => {
            if (!assignee.id || seen.has(assignee.id)) return false;
            seen.add(assignee.id);
            return true;
          });
        if (active) setUsers(options);
      } catch (requestError) {
        if (active) {
          setUsersError(
            getErrorMessage(requestError, "Unable to load eligible contractor accounts."),
          );
        }
      } finally {
        if (active) setUsersLoading(false);
      }
    }
    loadContractorUsers();
    return () => {
      active = false;
    };
  }, [currentUserId]);

  const availableUsers = [...users];
  if (
    currentUserId &&
    !availableUsers.some((user) => user.id === currentUserId)
  ) {
    availableUsers.push({
      id: currentUserId,
      name: contractor.user_name || contractor.user_email,
      email: contractor.user_email,
    });
  }

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    const payload = {
      name: form.name.trim(),
      company_name: form.company_name.trim(),
      service_category: form.service_category,
      email: form.email.trim(),
      phone: form.phone.trim(),
      status: form.status,
    };
    if (form.user !== currentUserId) payload.user = form.user || null;
    try {
      const response = contractor
        ? await apiClient.patch(`/contractors/${contractor.id}/`, payload)
        : await apiClient.post("/contractors/", payload);
      onSaved(response.data);
    } catch (requestError) {
      setError(requestError);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50">
      <button
        type="button"
        aria-label="Close contractor form"
        className="absolute inset-0 bg-surface-950/50"
        onClick={onClose}
      />
      <aside className="absolute inset-y-0 right-0 w-full max-w-xl overflow-y-auto bg-white p-5 shadow-2xl sm:p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-surface-950">
              {contractor ? "Edit contractor" : "Add contractor"}
            </h2>
            <p className="mt-1 text-xs text-surface-500">
              Maintain service details and link an active contractor account for job assignments.
            </p>
          </div>
          <button
            type="button"
            aria-label="Close"
            onClick={onClose}
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg text-surface-500 hover:bg-surface-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={submit} className="mt-6 space-y-4">
          {error && (
            <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
              <p>{getErrorMessage(error, "Unable to save contractor details.")}</p>
              {["name", "service_category", "email", "phone", "user"].map((field) => {
                const message = fieldError(error, field);
                return message ? <p key={field} className="mt-1">{message}</p> : null;
              })}
            </div>
          )}
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-surface-700">Contractor name</span>
            <input
              required
              maxLength={255}
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
              className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
              autoComplete="name"
            />
          </label>
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-surface-700">Company</span>
            <input
              maxLength={255}
              value={form.company_name}
              onChange={(event) => setForm({ ...form, company_name: event.target.value })}
              className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
              autoComplete="organization"
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-surface-700">Service category</span>
              <select
                value={form.service_category}
                onChange={(event) => setForm({ ...form, service_category: event.target.value })}
                className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
              >
                {serviceCategories.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-surface-700">Status</span>
              <select
                value={form.status}
                onChange={(event) => setForm({ ...form, status: event.target.value })}
                className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
              >
                {statusOptions.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-surface-700">Email</span>
              <input
                type="email"
                maxLength={254}
                value={form.email}
                onChange={(event) => setForm({ ...form, email: event.target.value })}
                className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
                autoComplete="email"
              />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-surface-700">Phone</span>
              <input
                type="tel"
                maxLength={32}
                value={form.phone}
                onChange={(event) => setForm({ ...form, phone: event.target.value })}
                className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
                autoComplete="tel"
              />
            </label>
          </div>
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-surface-700">Contractor account</span>
            <select
              value={form.user}
              onChange={(event) => setForm({ ...form, user: event.target.value })}
              className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
              aria-describedby="contractor-account-help"
            >
              <option value="">No linked account</option>
              {availableUsers.map((user) => (
                <option key={user.id} value={user.id}>
                  {user.name || user.email} {user.email ? `— ${user.email}` : ""}
                </option>
              ))}
            </select>
            <span id="contractor-account-help" className="mt-1.5 block text-xs text-surface-500">
              {usersLoading
                ? "Loading active contractor accounts..."
                : "Only active contractor accounts in this organization can be linked."}
            </span>
          </label>
          {usersError && (
            <p role="alert" className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
              {usersError}
            </p>
          )}
          {!usersLoading && !usersError && availableUsers.length === 0 && (
            <p className="rounded-lg bg-surface-50 p-3 text-xs text-surface-600">
              No active contractor accounts are available to link. You can save the profile and link an account later.
            </p>
          )}
          <div className="flex gap-3 border-t border-surface-200 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="min-h-11 flex-1 rounded-lg border border-surface-300 px-4 text-sm font-semibold text-surface-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="min-h-11 flex-1 rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white disabled:opacity-60"
            >
              {saving ? "Saving..." : contractor ? "Save changes" : "Add contractor"}
            </button>
          </div>
        </form>
      </aside>
    </div>
  );
}

export function ContractorsPage() {
  const [contractors, setContractors] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(false);

  async function loadContractors(requestedPage = page) {
    setLoading(true);
    setError("");
    try {
      const params = { page: requestedPage };
      if (status) params.status = status;
      if (category) params.service_category = category;
      if (search.trim()) params.search = search.trim();
      const response = await apiClient.get("/contractors/", { params });
      setContractors(response.data.results || []);
      setCount(response.data.count || 0);
      setPage(response.data.page || requestedPage);
      setTotalPages(response.data.total_pages || 1);
    } catch (requestError) {
      setError(getErrorMessage(requestError, "Unable to load contractors."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadContractors();
  }, [status, category, page]);

  function runSearch(event) {
    event.preventDefault();
    if (page !== 1) {
      setPage(1);
      return;
    }
    loadContractors(1);
  }

  function handleSaved() {
    setFormOpen(false);
    loadContractors(1);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-surface-950">Contractors</h1>
          <p className="mt-1 text-sm text-surface-500">
            Manage service providers and link their operations accounts for job assignments.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setFormOpen(true)}
          className="flex min-h-11 items-center gap-2 rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900"
        >
          <Plus className="h-4 w-4" />
          Add contractor
        </button>
      </div>

      <form onSubmit={runSearch} className="grid gap-3 rounded-xl border border-surface-200 bg-white p-4 md:grid-cols-[minmax(0,1fr)_12rem_12rem_auto]">
        <label className="relative">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search name, company, email, or phone"
            className="min-h-11 w-full rounded-lg border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600"
          />
        </label>
        <select
          value={category}
          onChange={(event) => { setCategory(event.target.value); setPage(1); }}
          aria-label="Filter by service category"
          className="min-h-11 rounded-lg border border-surface-300 px-3 text-sm"
        >
          <option value="">All service categories</option>
          {serviceCategories.map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
        <select
          value={status}
          onChange={(event) => { setStatus(event.target.value); setPage(1); }}
          aria-label="Filter by contractor status"
          className="min-h-11 rounded-lg border border-surface-300 px-3 text-sm"
        >
          <option value="">All statuses</option>
          {statusOptions.map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
        <button type="submit" className="min-h-11 rounded-lg border border-primary-800 px-4 text-sm font-semibold text-primary-900 hover:bg-primary-50">
          Search
        </button>
      </form>

      {loading ? (
        <div className="flex items-center gap-2 rounded-xl border border-surface-200 bg-white p-6 text-sm text-surface-500">
          <LoaderCircle className="h-4 w-4 animate-spin" />
          Loading contractors...
        </div>
      ) : error ? (
        <div role="alert" className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          <CircleAlert className="h-4 w-4 shrink-0" />
          {error}
        </div>
      ) : (
        <section className="overflow-hidden rounded-xl border border-surface-200 bg-white">
          <div className="border-b border-surface-200 px-5 py-4">
            <h2 className="text-sm font-semibold text-surface-900">
              {count} contractor{count === 1 ? "" : "s"}
            </h2>
          </div>
          {contractors.length ? (
            <div className="divide-y divide-surface-100">
              {contractors.map((contractor) => (
                <Link
                  key={contractor.id}
                  to={`/contractors/${contractor.id}`}
                  className="flex flex-wrap items-center justify-between gap-4 px-5 py-4 hover:bg-surface-50"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary-50 text-primary-700">
                      <Wrench className="h-5 w-5" />
                    </span>
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-semibold text-surface-900">{contractor.name}</span>
                      <span className="mt-1 block truncate text-xs text-surface-500">
                        {contractor.company_name || contractor.service_category_display}
                        {contractor.company_name ? ` · ${contractor.service_category_display}` : ""}
                      </span>
                    </span>
                  </div>
                  <span className="flex items-center gap-3">
                    <span className="hidden text-xs text-surface-500 sm:inline">
                      {contractor.email || contractor.phone || "No contact details"}
                    </span>
                    <span className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${
                      contractor.status === "ACTIVE"
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-surface-100 text-surface-600"
                    }`}>
                      {contractor.status_display}
                    </span>
                  </span>
                </Link>
              ))}
            </div>
          ) : (
            <div className="flex flex-col items-center px-5 py-12 text-center">
              <UserRound className="h-8 w-8 text-surface-300" />
              <p className="mt-3 text-sm font-semibold text-surface-700">No contractors found</p>
              <p className="mt-1 text-xs text-surface-500">Add a service provider or adjust your filters.</p>
            </div>
          )}
        </section>
      )}

      {!loading && !error && totalPages > 1 && (
        <div className="flex items-center justify-between rounded-xl border border-surface-200 bg-white px-4 py-3">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((current) => current - 1)}
            className="min-h-9 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50"
          >
            Previous
          </button>
          <p className="text-xs text-surface-500">Page {page} of {totalPages}</p>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => setPage((current) => current + 1)}
            className="min-h-9 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50"
          >
            Next
          </button>
        </div>
      )}

      {formOpen && (
        <ContractorFormDialog
          onClose={() => setFormOpen(false)}
          onSaved={handleSaved}
        />
      )}
    </div>
  );
}

export function ContractorDetailPage() {
  const { contractorId } = useParams();
  const navigate = useNavigate();
  const [contractor, setContractor] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadContractor() {
      setLoading(true);
      setError("");
      try {
        const response = await apiClient.get(`/contractors/${contractorId}/`);
        if (active) setContractor(response.data);
      } catch (requestError) {
        if (active) setError(getErrorMessage(requestError, "Unable to load contractor details."));
      } finally {
        if (active) setLoading(false);
      }
    }
    loadContractor();
    return () => {
      active = false;
    };
  }, [contractorId]);

  async function deleteContractor() {
    if (!window.confirm(`Delete ${contractor.name} from this contractor directory?`)) return;
    setDeleting(true);
    setDeleteError("");
    try {
      await apiClient.delete(`/contractors/${contractor.id}/`);
      navigate("/contractors", { replace: true });
    } catch (requestError) {
      setDeleteError(getErrorMessage(requestError, "Unable to delete contractor."));
    } finally {
      setDeleting(false);
    }
  }

  function handleSaved(updatedContractor) {
    setContractor(updatedContractor);
    setFormOpen(false);
  }

  if (loading) {
    return <div className="rounded-xl border border-surface-200 bg-white p-6 text-sm text-surface-500">Loading contractor details...</div>;
  }
  if (error || !contractor) {
    return (
      <div className="space-y-4">
        <Link to="/contractors" className="inline-flex items-center gap-2 text-sm font-semibold text-primary-800">
          <ArrowLeft className="h-4 w-4" /> Contractors
        </Link>
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error || "Contractor not found."}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Link to="/contractors" className="inline-flex min-h-10 items-center gap-2 text-sm font-semibold text-primary-800 hover:underline">
        <ArrowLeft className="h-4 w-4" />
        Back to contractors
      </Link>
      <section className="rounded-xl border border-surface-200 bg-white p-5 sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex min-w-0 items-start gap-4">
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-primary-50 text-primary-700">
              <Wrench className="h-6 w-6" />
            </span>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-bold text-surface-950">{contractor.name}</h1>
                <span className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${
                  contractor.status === "ACTIVE"
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-surface-100 text-surface-600"
                }`}>
                  {contractor.status_display}
                </span>
              </div>
              <p className="mt-1 text-sm text-surface-500">
                {contractor.company_name || "Independent service provider"} · {contractor.service_category_display}
              </p>
            </div>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setFormOpen(true)}
              className="flex min-h-10 items-center gap-2 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 hover:bg-surface-50"
            >
              <Pencil className="h-4 w-4" />
              Edit
            </button>
            <button
              type="button"
              disabled={deleting}
              onClick={deleteContractor}
              className="flex min-h-10 items-center gap-2 rounded-lg border border-rose-200 px-3 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-60"
            >
              <Trash2 className="h-4 w-4" />
              {deleting ? "Deleting..." : "Delete"}
            </button>
          </div>
        </div>

        {deleteError && (
          <p role="alert" className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
            {deleteError}
          </p>
        )}

        <dl className="mt-7 grid gap-4 border-t border-surface-100 pt-6 sm:grid-cols-2">
          <div className="flex gap-3">
            <Building2 className="mt-0.5 h-4 w-4 shrink-0 text-surface-400" />
            <div>
              <dt className="text-xs text-surface-500">Company</dt>
              <dd className="mt-1 text-sm font-medium text-surface-900">{contractor.company_name || "Not provided"}</dd>
            </div>
          </div>
          <div className="flex gap-3">
            <Mail className="mt-0.5 h-4 w-4 shrink-0 text-surface-400" />
            <div>
              <dt className="text-xs text-surface-500">Email</dt>
              <dd className="mt-1 text-sm font-medium text-surface-900">
                {contractor.email ? <a href={`mailto:${contractor.email}`} className="hover:underline">{contractor.email}</a> : "Not provided"}
              </dd>
            </div>
          </div>
          <div className="flex gap-3">
            <Phone className="mt-0.5 h-4 w-4 shrink-0 text-surface-400" />
            <div>
              <dt className="text-xs text-surface-500">Phone</dt>
              <dd className="mt-1 text-sm font-medium text-surface-900">
                {contractor.phone ? <a href={`tel:${contractor.phone}`} className="hover:underline">{contractor.phone}</a> : "Not provided"}
              </dd>
            </div>
          </div>
          <div className="flex gap-3">
            <UserRound className="mt-0.5 h-4 w-4 shrink-0 text-surface-400" />
            <div>
              <dt className="text-xs text-surface-500">Operations account</dt>
              <dd className="mt-1 text-sm font-medium text-surface-900">
                {contractor.user_name || contractor.user_email || "No linked contractor account"}
              </dd>
              {contractor.user_email && (
                <dd className="mt-1 text-xs text-surface-500">{contractor.user_email}</dd>
              )}
            </div>
          </div>
        </dl>
        <p className="mt-6 text-xs text-surface-500">
          {contractor.user
            ? "This contractor account can view and update work orders assigned to this profile."
            : "Link an active contractor account to enable work-order assignment."}
        </p>
      </section>
      {formOpen && (
        <ContractorFormDialog
          contractor={contractor}
          onClose={() => setFormOpen(false)}
          onSaved={handleSaved}
        />
      )}
    </div>
  );
}
