import React, { useEffect, useState } from "react";
import { AlertCircle, Hammer, Plus, Search, X } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import apiClient from "../api/client";
import { useOrganization } from "../contexts/OrganizationContext";
import { PrivateWorkOrderPhoto } from "../components/PrivateWorkOrderPhoto";

const priorities = [
  ["LOW", "Low"],
  ["MEDIUM", "Medium"],
  ["HIGH", "High"],
  ["URGENT", "Urgent"],
];

const statuses = [
  ["", "All statuses"],
  ["DRAFT", "Draft"],
  ["SCHEDULED", "Scheduled"],
  ["IN_PROGRESS", "In progress"],
  ["ON_HOLD", "On hold"],
  ["COMPLETED", "Completed"],
  ["CANCELLED", "Cancelled"],
];

export function WorkOrdersPage() {
  const { activeMembership } = useOrganization();
  const isContractor = activeMembership?.role === "CONTRACTOR";
  const [searchParams, setSearchParams] = useSearchParams();
  const [workOrders, setWorkOrders] = useState([]);
  const [requests, setRequests] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    maintenance_request_id: "",
    title: "",
    description: "",
    priority: "MEDIUM",
    scheduled_date: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [requestLoadError, setRequestLoadError] = useState("");
  const [requestsLoading, setRequestsLoading] = useState(false);
  const [assignees, setAssignees] = useState([]);
  const [assigneeError, setAssigneeError] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [actionStatus, setActionStatus] = useState("");
  const [actionNotes, setActionNotes] = useState("");
  const [actionError, setActionError] = useState("");
  const [acting, setActing] = useState(false);
  const [costData, setCostData] = useState(null);
  const [costForm, setCostForm] = useState({
    category: "LABOUR",
    description: "",
    amount: "",
    incurred_on: "",
  });
  const [costError, setCostError] = useState("");
  const [photos, setPhotos] = useState([]);
  const [photoFiles, setPhotoFiles] = useState({ BEFORE: null, AFTER: null });
  const [photoError, setPhotoError] = useState("");

  async function loadWorkOrders(requestedPage = page) {
    setLoading(true);
    setError("");
    try {
      const params = {};
      if (status) params.status = status;
      if (priority) params.priority = priority;
      if (search.trim()) params.search = search.trim();
      params.page = requestedPage;
      const response = await apiClient.get("/maintenance/work-orders/", { params });
      setWorkOrders(response.data.results || []);
      setCount(response.data.count || 0);
      setPage(response.data.page || requestedPage);
      setTotalPages(response.data.total_pages || 1);
    } catch (requestError) {
      setError(requestError?.message || "Unable to load work orders.");
    } finally {
      setLoading(false);
    }
  }

  async function loadEligibleRequests() {
    setRequestLoadError("");
    setRequestsLoading(true);
    try {
      const response = await apiClient.get("/maintenance/requests/", {
        params: { page_size: 100 },
      });
      setRequests(
        (response.data.results || []).filter(
          (item) => !["REJECTED", "COMPLETED", "CONFIRMED"].includes(item.status),
        ),
      );
    } catch (requestError) {
      setRequests([]);
      setRequestLoadError(
        requestError?.message || "Unable to load eligible maintenance requests.",
      );
    } finally {
      setRequestsLoading(false);
    }
  }

  useEffect(() => {
    loadWorkOrders();
  }, [status, priority, page]);

  useEffect(() => {
    if (createOpen) loadEligibleRequests();
  }, [createOpen]);

  useEffect(() => {
    if (activeMembership?.role === "CONTRACTOR") {
      setAssignees([]);
      return undefined;
    }
    let active = true;
    async function loadAssignees() {
      try {
        const response = await apiClient.get("/maintenance/work-order-assignees/");
        if (active) setAssignees(response.data || []);
      } catch (requestError) {
        if (active) {
          setAssignees([]);
          setAssigneeError(
            requestError?.message || "Unable to load work-order assignees.",
          );
        }
      }
    }
    setAssigneeError("");
    loadAssignees();
    return () => {
      active = false;
    };
  }, [activeMembership?.role]);

  useEffect(() => {
    const requestId = searchParams.get("request");
    if (!requestId || activeMembership?.role === "CONTRACTOR") return;
    openCreate(requestId);
    setSearchParams({}, { replace: true });
  }, [searchParams, setSearchParams, activeMembership?.role]);

  function openCreate(requestId = "") {
    setForm({
      maintenance_request_id: requestId,
      title: "",
      description: "",
      priority: "MEDIUM",
      scheduled_date: "",
    });
    setFormError("");
    setRequestLoadError("");
    setCreateOpen(true);
  }

  function searchWorkOrders() {
    if (page !== 1) {
      setPage(1);
      return;
    }
    loadWorkOrders(1);
  }

  async function createWorkOrder(event) {
    event.preventDefault();
    setSubmitting(true);
    setFormError("");
    try {
      const payload = {
        maintenance_request_id: form.maintenance_request_id,
        title: form.title,
        description: form.description,
        priority: form.priority,
      };
      if (form.scheduled_date) payload.scheduled_date = form.scheduled_date;
      const response = await apiClient.post("/maintenance/work-orders/", payload);
      setCreateOpen(false);
      setSelected(response.data);
      setCostData(null);
      setPhotos([]);
      setAssigneeId("");
      await loadCosts(response.data.id);
      await loadPhotos(response.data.id);
      if (page !== 1) setPage(1);
      else await loadWorkOrders(1);
    } catch (requestError) {
      setFormError(
        requestError?.errors?.maintenance_request_id?.[0] ||
          requestError?.errors?.title?.[0] ||
          requestError?.message ||
          "Unable to create the work order.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function openWorkOrder(workOrder) {
    try {
      const [response, costsResponse, photosResponse] = await Promise.all([
        apiClient.get(`/maintenance/work-orders/${workOrder.id}/`),
        apiClient.get(`/maintenance/work-orders/${workOrder.id}/costs/`),
        apiClient.get(`/maintenance/work-orders/${workOrder.id}/photos/`),
      ]);
      setSelected(response.data);
      setCostData(costsResponse.data);
      setPhotos(photosResponse.data || []);
      setPhotoFiles({ BEFORE: null, AFTER: null });
      setAssigneeId(
        response.data.assigned_contractor_id
          ? `CONTRACTOR:${response.data.assigned_contractor_id}`
          : response.data.assigned_to
            ? `USER:${response.data.assigned_to}`
            : "",
      );
      setActionStatus("");
      setActionNotes("");
      setActionError("");
      setCostError("");
      setPhotoError("");
    } catch (requestError) {
      setError(requestError?.message || "Unable to load the work order.");
    }
  }

  async function loadCosts(workOrderId) {
    const response = await apiClient.get(`/maintenance/work-orders/${workOrderId}/costs/`);
    setCostData(response.data);
  }

  async function loadPhotos(workOrderId) {
    const response = await apiClient.get(`/maintenance/work-orders/${workOrderId}/photos/`);
    setPhotos(response.data || []);
  }

  async function addCost(event) {
    event.preventDefault();
    if (!selected) return;
    setActing(true);
    setCostError("");
    try {
      const payload = {
        category: costForm.category,
        description: costForm.description,
        amount: costForm.amount,
      };
      if (costForm.incurred_on) payload.incurred_on = costForm.incurred_on;
      await apiClient.post(`/maintenance/work-orders/${selected.id}/costs/`, payload);
      await loadCosts(selected.id);
      setCostForm({ category: "LABOUR", description: "", amount: "", incurred_on: "" });
    } catch (requestError) {
      setCostError(
        requestError?.errors?.amount?.[0] ||
          requestError?.errors?.description?.[0] ||
          requestError?.message ||
          "Unable to record work-order cost.",
      );
    } finally {
      setActing(false);
    }
  }

  async function addPhoto(phase, event) {
    event.preventDefault();
    const photo = photoFiles[phase];
    if (!selected || !photo) return;
    setActing(true);
    setPhotoError("");
    try {
      const payload = new FormData();
      payload.append("phase", phase);
      payload.append("photo", photo);
      await apiClient.post(
        `/maintenance/work-orders/${selected.id}/photos/`,
        payload,
        { headers: { "Content-Type": "multipart/form-data" } },
      );
      await loadPhotos(selected.id);
      setPhotoFiles((current) => ({ ...current, [phase]: null }));
      event.target.reset();
    } catch (requestError) {
      setPhotoError(
        requestError?.errors?.photo?.[0] ||
          requestError?.errors?.phase?.[0] ||
          requestError?.message ||
          "Unable to upload the photo.",
      );
    } finally {
      setActing(false);
    }
  }

  async function assignWorkOrder() {
    if (!selected || !assigneeId) return;
    const [assignmentType, assigneeIdValue] = assigneeId.split(":");
    setActing(true);
    setActionError("");
    try {
      const response = await apiClient.post(
        `/maintenance/work-orders/${selected.id}/assign/`,
        assignmentType === "CONTRACTOR"
          ? { contractor_id: assigneeIdValue }
          : { assigned_to: assigneeIdValue },
      );
      setSelected(response.data);
      await loadWorkOrders(page);
    } catch (requestError) {
      setActionError(
        requestError?.errors?.contractor_id?.[0] ||
          requestError?.errors?.assigned_to?.[0] ||
          requestError?.message ||
          "Unable to assign the work order.",
      );
    } finally {
      setActing(false);
    }
  }

  async function updateWorkOrderStatus(event) {
    event.preventDefault();
    if (!selected || !actionStatus || !actionNotes.trim()) return;
    setActing(true);
    setActionError("");
    try {
      const response = await apiClient.post(
        `/maintenance/work-orders/${selected.id}/status/`,
        { status: actionStatus, notes: actionNotes.trim() },
      );
      setSelected(response.data);
      setActionStatus("");
      setActionNotes("");
      await loadWorkOrders(page);
    } catch (requestError) {
      setActionError(
        requestError?.errors?.status?.[0] ||
          requestError?.errors?.notes?.[0] ||
          requestError?.message ||
          "Unable to update the work order.",
      );
    } finally {
      setActing(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-surface-950">
            {isContractor ? "My assigned jobs" : "Work orders"}
          </h1>
          <p className="mt-1 text-sm text-surface-500">
            {isContractor
              ? "View your assigned jobs, update progress, and record completion evidence."
              : "Create and schedule work orders from approved maintenance requests."}
          </p>
        </div>
        {activeMembership?.role !== "CONTRACTOR" && (
          <button type="button" onClick={() => openCreate()} className="flex min-h-11 items-center gap-2 rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900">
            <Plus className="h-4 w-4" />
            Create work order
          </button>
        )}
      </div>

      <section className="grid gap-3 rounded-xl border border-surface-200 bg-white p-4 md:grid-cols-[minmax(0,1fr)_12rem_12rem]">
        <label className="relative">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
          <input value={search} onChange={(event) => setSearch(event.target.value)} onKeyDown={(event) => event.key === "Enter" && searchWorkOrders()} placeholder="Search reference, title, property, or tenant" className="min-h-11 w-full rounded-lg border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600" />
        </label>
        <select value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }} className="min-h-11 rounded-lg border border-surface-300 px-3 text-sm">
          {statuses.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        <select value={priority} onChange={(event) => { setPriority(event.target.value); setPage(1); }} className="min-h-11 rounded-lg border border-surface-300 px-3 text-sm">
          <option value="">All priorities</option>
          {priorities.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </section>

      {loading ? (
        <div className="rounded-xl border border-surface-200 bg-white p-6 text-sm text-surface-500">Loading work orders...</div>
      ) : error ? (
        <div role="alert" className="flex gap-2 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700"><AlertCircle className="h-4 w-4" />{error}</div>
      ) : (
        <section className="overflow-hidden rounded-xl border border-surface-200 bg-white">
          <div className="border-b border-surface-200 px-5 py-4 text-sm font-semibold text-surface-900">{count} work order{count === 1 ? "" : "s"}</div>
          {workOrders.length ? (
            <div className="divide-y divide-surface-100">
              {workOrders.map((workOrder) => (
                <button type="button" key={workOrder.id} onClick={() => openWorkOrder(workOrder)} className="w-full px-5 py-4 text-left hover:bg-surface-50">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-sm font-semibold text-surface-900">{workOrder.work_order_reference} · {workOrder.title}</p>
                      <p className="mt-1 text-xs text-surface-500">{workOrder.property_name}{workOrder.property_unit_name ? ` — ${workOrder.property_unit_name}` : ""} · {workOrder.priority_display}</p>
                    </div>
                    <span className="rounded-full bg-surface-100 px-2.5 py-1 text-[11px] font-semibold text-surface-700">{workOrder.status_display}</span>
                  </div>
                </button>
              ))}
            </div>
          ) : (
            <div className="flex flex-col items-center px-5 py-12 text-center"><Hammer className="h-8 w-8 text-surface-300" /><p className="mt-3 text-sm text-surface-500">No work orders match these filters.</p></div>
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
          <p className="text-xs text-surface-500">
            Page {page} of {totalPages} · {count} work orders
          </p>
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

      {createOpen && (
        <div className="fixed inset-0 z-50">
          <button type="button" aria-label="Close create work order" className="absolute inset-0 bg-surface-950/50" onClick={() => setCreateOpen(false)} />
          <aside className="absolute inset-y-0 right-0 w-full max-w-lg overflow-y-auto bg-white p-5 shadow-2xl">
            <div className="flex items-start justify-between">
              <div><h2 className="text-lg font-bold text-surface-950">Create work order</h2><p className="mt-1 text-xs text-surface-500">Link the work to an active maintenance request.</p></div>
              <button type="button" aria-label="Close" onClick={() => setCreateOpen(false)} className="flex h-10 w-10 items-center justify-center rounded-lg text-surface-500 hover:bg-surface-100"><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={createWorkOrder} className="mt-6 space-y-4">
              {formError && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">{formError}</p>}
              {requestLoadError && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">{requestLoadError}</p>}
              {!requestsLoading && !requestLoadError && requests.length === 0 && <p className="rounded-lg bg-surface-50 p-3 text-xs text-surface-500">No eligible maintenance requests are available.</p>}
              <label className="block"><span className="mb-1.5 block text-xs font-medium text-surface-700">Maintenance request</span><select required value={form.maintenance_request_id} onChange={(event) => setForm({ ...form, maintenance_request_id: event.target.value })} className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"><option value="">Select request</option>{requests.map((item) => <option key={item.id} value={item.id}>{item.property_name}{item.property_unit_name ? ` — ${item.property_unit_name}` : ""}: {item.description.slice(0, 70)}</option>)}</select></label>
              <label className="block"><span className="mb-1.5 block text-xs font-medium text-surface-700">Title</span><input required value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm" placeholder="Repair kitchen pipe" /></label>
              <label className="block"><span className="mb-1.5 block text-xs font-medium text-surface-700">Description</span><textarea rows={4} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm" /></label>
              <div className="grid grid-cols-2 gap-3">
                <label className="block"><span className="mb-1.5 block text-xs font-medium text-surface-700">Priority</span><select value={form.priority} onChange={(event) => setForm({ ...form, priority: event.target.value })} className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm">{priorities.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
                <label className="block"><span className="mb-1.5 block text-xs font-medium text-surface-700">Scheduled date</span><input type="date" value={form.scheduled_date} onChange={(event) => setForm({ ...form, scheduled_date: event.target.value })} className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm" /></label>
              </div>
              <button type="submit" disabled={submitting} className="min-h-11 w-full rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white disabled:opacity-60">{submitting ? "Creating..." : "Create work order"}</button>
            </form>
          </aside>
        </div>
      )}

      {selected && (
        <div className="fixed inset-0 z-40">
          <button type="button" aria-label="Close work order" className="absolute inset-0 bg-surface-950/50" onClick={() => setSelected(null)} />
          <aside className="absolute inset-y-0 right-0 w-full max-w-lg overflow-y-auto bg-white p-5 shadow-2xl">
            <div className="flex items-start justify-between"><div><p className="text-xs font-semibold text-primary-700">{selected.work_order_reference}</p><h2 className="mt-1 text-lg font-bold text-surface-950">{selected.title}</h2></div><button type="button" aria-label="Close" onClick={() => setSelected(null)} className="flex h-10 w-10 items-center justify-center rounded-lg text-surface-500 hover:bg-surface-100"><X className="h-5 w-5" /></button></div>
            <dl className="mt-6 grid grid-cols-2 gap-4 rounded-xl border border-surface-200 p-4 text-xs"><div><dt className="text-surface-500">Status</dt><dd className="mt-1 font-semibold text-surface-900">{selected.status_display}</dd></div><div><dt className="text-surface-500">Priority</dt><dd className="mt-1 font-semibold text-surface-900">{selected.priority_display}</dd></div><div><dt className="text-surface-500">Property</dt><dd className="mt-1 font-semibold text-surface-900">{selected.property_name}{selected.property_unit_name ? ` — ${selected.property_unit_name}` : ""}</dd></div><div><dt className="text-surface-500">Tenant</dt><dd className="mt-1 font-semibold text-surface-900">{selected.tenant_name}</dd></div><div><dt className="text-surface-500">Scheduled</dt><dd className="mt-1 font-semibold text-surface-900">{selected.scheduled_date || "Not scheduled"}</dd></div><div><dt className="text-surface-500">Assigned to</dt><dd className="mt-1 font-semibold text-surface-900">{selected.assigned_to_name || "Unassigned"}</dd></div></dl>
            {activeMembership?.role !== "CONTRACTOR" && selected.property_id && (
              <Link
                to={`/properties/${selected.property_id}/maintenance-history`}
                className="mt-4 inline-flex text-xs font-semibold text-primary-800 hover:underline"
              >
                View property maintenance history
              </Link>
            )}
            {selected.description && <section className="mt-6"><h3 className="text-sm font-semibold text-surface-900">Description</h3><p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-surface-600">{selected.description}</p></section>}
            <section className="mt-6 space-y-4 rounded-xl border border-surface-200 p-4">
              <div>
                <h3 className="text-sm font-semibold text-surface-900">Before-and-after photos</h3>
                <p className="mt-1 text-xs text-surface-500">Private evidence; JPEG, PNG, or WebP up to 10 MB per photo.</p>
              </div>
              {photoError && <p role="alert" className="text-xs text-rose-700">{photoError}</p>}
              {["BEFORE", "AFTER"].map((phase) => {
                const phasePhotos = photos.filter((photo) => photo.phase === phase);
                return (
                  <div key={phase} className="space-y-3 border-t border-surface-100 pt-3">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-surface-500">{phase === "BEFORE" ? "Before work" : "After work"}</h4>
                    {phasePhotos.length > 0 ? (
                      <div className="grid grid-cols-2 gap-3">
                        {phasePhotos.map((photo) => (
                          <article key={photo.id} className="space-y-1">
                            <PrivateWorkOrderPhoto photo={photo} />
                            <p className="truncate text-[11px] text-surface-500">{photo.original_filename}</p>
                          </article>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-surface-500">No photos added.</p>
                    )}
                    <form onSubmit={(event) => addPhoto(phase, event)} className="space-y-2">
                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        required
                        onChange={(event) => setPhotoFiles((current) => ({ ...current, [phase]: event.target.files?.[0] || null }))}
                        className="block w-full text-xs text-surface-600 file:mr-3 file:min-h-9 file:rounded-lg file:border-0 file:bg-surface-100 file:px-3 file:text-xs file:font-semibold"
                      />
                      <button type="submit" disabled={acting || !photoFiles[phase]} className="min-h-9 rounded-lg border border-primary-800 px-3 text-xs font-semibold text-primary-900 disabled:cursor-not-allowed disabled:opacity-60">
                        {acting ? "Uploading..." : `Upload ${phase.toLowerCase()} photo`}
                      </button>
                    </form>
                  </div>
                );
              })}
            </section>
            <section className="mt-6 space-y-4 rounded-xl border border-surface-200 p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-sm font-semibold text-surface-900">Cost tracking</h3>
                  <p className="mt-1 text-xs text-surface-500">Amounts are recorded in {costData?.currency || "organization currency"}.</p>
                </div>
                <p className="text-sm font-bold text-surface-900">
                  {costData ? `${costData.currency} ${Number(costData.total_amount).toFixed(2)}` : "Loading..."}
                </p>
              </div>
              {costError && <p role="alert" className="text-xs text-rose-700">{costError}</p>}
              {costData?.totals_by_category?.length > 0 && (
                <dl className="grid grid-cols-3 gap-2 rounded-lg bg-surface-50 p-3 text-[11px]">
                  {costData.totals_by_category.map((total) => (
                    <div key={total.category}>
                      <dt className="text-surface-500">{total.category_display}</dt>
                      <dd className="mt-1 font-semibold text-surface-900">
                        {costData.currency} {Number(total.amount).toFixed(2)}
                      </dd>
                    </div>
                  ))}
                </dl>
              )}
              {costData?.costs?.length > 0 ? (
                <div className="divide-y divide-surface-100">
                  {costData.costs.map((cost) => (
                    <article key={cost.id} className="py-3 first:pt-0 last:pb-0">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <p className="text-xs font-semibold text-surface-800">{cost.description}</p>
                          <p className="mt-1 text-[11px] text-surface-500">{cost.category_display} · {cost.incurred_on}</p>
                        </div>
                        <p className="whitespace-nowrap text-xs font-semibold text-surface-900">
                          {cost.currency} {Number(cost.amount).toFixed(2)}
                        </p>
                      </div>
                    </article>
                  ))}
                </div>
              ) : costData ? (
                <p className="text-xs text-surface-500">No costs recorded yet.</p>
              ) : null}
              {selected.status !== "CANCELLED" && (
                <form onSubmit={addCost} className="space-y-3 border-t border-surface-200 pt-4">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-surface-500">Add cost entry</h4>
                  <div className="grid grid-cols-2 gap-3">
                    <label className="block">
                      <span className="mb-1.5 block text-xs font-medium text-surface-700">Type</span>
                      <select value={costForm.category} onChange={(event) => setCostForm({ ...costForm, category: event.target.value })} className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm">
                        <option value="LABOUR">Labour</option>
                        <option value="MATERIALS">Materials</option>
                        <option value="OTHER">Other</option>
                      </select>
                    </label>
                    <label className="block">
                      <span className="mb-1.5 block text-xs font-medium text-surface-700">Amount ({costData?.currency || "currency"})</span>
                      <input type="number" min="0.01" step="0.01" required value={costForm.amount} onChange={(event) => setCostForm({ ...costForm, amount: event.target.value })} className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm" />
                    </label>
                  </div>
                  <label className="block">
                    <span className="mb-1.5 block text-xs font-medium text-surface-700">Description</span>
                    <input required maxLength={500} value={costForm.description} onChange={(event) => setCostForm({ ...costForm, description: event.target.value })} className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm" placeholder="Technician labour, replacement valve..." />
                  </label>
                  <label className="block">
                    <span className="mb-1.5 block text-xs font-medium text-surface-700">Date incurred</span>
                    <input type="date" value={costForm.incurred_on} onChange={(event) => setCostForm({ ...costForm, incurred_on: event.target.value })} className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm" />
                  </label>
                  <button type="submit" disabled={acting || !costForm.amount || !costForm.description.trim()} className="min-h-11 w-full rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-60">
                    {acting ? "Recording..." : "Record cost"}
                  </button>
                </form>
              )}
            </section>
            <section className="mt-6 space-y-4 rounded-xl border border-surface-200 p-4">
              {activeMembership?.role !== "CONTRACTOR" && <h3 className="text-sm font-semibold text-surface-900">Assignment</h3>}
              {actionError && <p role="alert" className="text-xs text-rose-700">{actionError}</p>}
              {activeMembership?.role !== "CONTRACTOR" && (
                <>
                  {assigneeError && <p role="alert" className="text-xs text-rose-700">{assigneeError}</p>}
                  <label className="block">
                    <span className="mb-1.5 block text-xs font-medium text-surface-700">Assigned staff or contractor</span>
                    <select value={assigneeId} onChange={(event) => setAssigneeId(event.target.value)} className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm">
                      <option value="">Unassigned</option>
                      {assignees.map((assignee) => (
                        <option
                          key={`${assignee.assignment_type}:${assignee.id}`}
                          value={`${assignee.assignment_type}:${assignee.id}`}
                        >
                          {assignee.name} — {assignee.role}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button type="button" disabled={acting || !assigneeId} onClick={assignWorkOrder} className="min-h-11 w-full rounded-lg border border-primary-800 px-4 text-sm font-semibold text-primary-900 hover:bg-primary-50 disabled:cursor-not-allowed disabled:opacity-60">
                    {acting ? "Saving..." : "Assign work order"}
                  </button>
                </>
              )}
              {["COMPLETED", "CANCELLED"].includes(selected.status) ? (
                <p className="text-xs text-surface-500">This work order is closed and cannot be reassigned.</p>
              ) : (
                <form onSubmit={updateWorkOrderStatus} className="space-y-3 border-t border-surface-200 pt-4">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-surface-500">Status update</h4>
                  <label className="block">
                    <span className="mb-1.5 block text-xs font-medium text-surface-700">Next status</span>
                    <select value={actionStatus} onChange={(event) => setActionStatus(event.target.value)} className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm">
                      <option value="">Select status</option>
                      {selected.status === "DRAFT" && <option value="SCHEDULED">Scheduled</option>}
                      {selected.status === "SCHEDULED" && <><option value="IN_PROGRESS">In progress</option><option value="ON_HOLD">On hold</option><option value="CANCELLED">Cancelled</option></>}
                      {selected.status === "IN_PROGRESS" && <><option value="ON_HOLD">On hold</option><option value="COMPLETED">Completed</option></>}
                      {selected.status === "ON_HOLD" && <><option value="SCHEDULED">Scheduled</option><option value="IN_PROGRESS">In progress</option><option value="CANCELLED">Cancelled</option></>}
                    </select>
                  </label>
                  <label className="block">
                    <span className="mb-1.5 block text-xs font-medium text-surface-700">Update notes</span>
                    <textarea required rows={3} value={actionNotes} onChange={(event) => setActionNotes(event.target.value)} className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm" placeholder="Describe progress or completion..." />
                  </label>
                  <button type="submit" disabled={acting || !actionStatus || !actionNotes.trim()} className="min-h-11 w-full rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-60">
                    {acting ? "Updating..." : "Update work order"}
                  </button>
                </form>
              )}
            </section>
          </aside>
        </div>
      )}
    </div>
  );
}
