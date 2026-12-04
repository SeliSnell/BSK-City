import React, { useEffect, useState } from "react";
import {
  ArrowLeft,
  CalendarDays,
  ClipboardCheck,
  FileImage,
  LoaderCircle,
  Pencil,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import apiClient from "../api/client";
import { useOrganization } from "../contexts/OrganizationContext";
import { PrivateWorkOrderPhoto } from "../components/PrivateWorkOrderPhoto";
import {
  conditionOptions,
  formatDate,
  getAllRecords,
  getApiErrorMessage,
  inspectionStatuses,
  inspectionTypes,
  localDateValue,
} from "../utils/inspectionHelpers";

const emptyInspectionForm = {
  property: "",
  property_unit: "",
  tenancy: "",
  inspection_type: "ROUTINE",
  inspection_date: localDateValue(),
  inspector: "",
  summary: "",
  notes: "",
};

const emptyChecklistForm = {
  area: "",
  condition: "NOT_INSPECTED",
  comments: "",
  required_action: "",
  position: "0",
};

function InspectionFormDialog({ onClose, onSaved }) {
  const { activeOrg } = useOrganization();
  const [form, setForm] = useState(emptyInspectionForm);
  const [properties, setProperties] = useState([]);
  const [units, setUnits] = useState([]);
  const [tenancies, setTenancies] = useState([]);
  const [inspectors, setInspectors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [catalogError, setCatalogError] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadOptions() {
      setLoading(true);
      setCatalogError("");
      try {
        const [propertyRecords, unitRecords, tenancyRecords, assigneeResponse] =
          await Promise.all([
            getAllRecords("/properties/"),
            getAllRecords("/units/"),
            getAllRecords("/tenancies/"),
            apiClient.get("/maintenance/work-order-assignees/"),
          ]);
        if (!active) return;
        setProperties(propertyRecords);
        setUnits(unitRecords);
        setTenancies(tenancyRecords);
        setInspectors(
          (assigneeResponse.data || []).filter((person) =>
            ["ORG_ADMIN", "PROPERTY_MANAGER", "ESTATE_OFFICER"].includes(person.role),
          ),
        );
      } catch (requestError) {
        if (active) {
          setCatalogError(
            getApiErrorMessage(requestError, "Unable to load inspection options."),
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    loadOptions();
    return () => {
      active = false;
    };
  }, [activeOrg?.id]);

  const availableUnits = units.filter(
    (unit) => String(unit.property) === form.property,
  );
  const availableTenancies = tenancies.filter(
    (tenancy) => String(tenancy.property) === form.property,
  );
  const tenancyRequired = ["MOVE_IN", "MOVE_OUT"].includes(form.inspection_type);

  function setField(field, value) {
    setForm((current) => ({
      ...current,
      [field]: value,
      ...(field === "property"
        ? { property_unit: "", tenancy: "" }
        : {}),
    }));
  }

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    const payload = {
      property: form.property,
      property_unit: form.property_unit || null,
      tenancy: form.tenancy || null,
      inspection_type: form.inspection_type,
      inspection_date: form.inspection_date,
      summary: form.summary.trim(),
      notes: form.notes.trim(),
    };
    if (form.inspector) payload.inspector = form.inspector;
    try {
      const response = await apiClient.post("/inspections/", payload);
      onSaved(response.data);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, "Unable to create the inspection."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50">
      <button
        type="button"
        aria-label="Close inspection form"
        className="absolute inset-0 bg-surface-950/50"
        onClick={onClose}
      />
      <aside className="absolute inset-y-0 right-0 w-full max-w-xl overflow-y-auto bg-white p-5 shadow-2xl sm:p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-surface-950">Create inspection</h2>
            <p className="mt-1 text-xs text-surface-500">
              Move-in and move-out inspections need a linked tenancy to support handover records.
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

        {loading ? (
          <div className="mt-6 flex items-center gap-2 text-sm text-surface-500">
            <LoaderCircle className="h-4 w-4 animate-spin" />
            Loading properties and tenancies...
          </div>
        ) : catalogError ? (
          <p role="alert" className="mt-6 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
            {catalogError}
          </p>
        ) : (
          <form onSubmit={submit} className="mt-6 space-y-4">
            {error && (
              <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
                {error}
              </p>
            )}
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-surface-700">Inspection type</span>
              <select
                required
                value={form.inspection_type}
                onChange={(event) => setField("inspection_type", event.target.value)}
                className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
              >
                {inspectionTypes.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-surface-700">Property</span>
              <select
                required
                value={form.property}
                onChange={(event) => setField("property", event.target.value)}
                className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
              >
                <option value="">Select a property</option>
                {properties.map((property) => (
                  <option key={property.id} value={property.id}>
                    {property.property_reference} · {property.property_name}
                  </option>
                ))}
              </select>
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium text-surface-700">Property unit (optional)</span>
                <select
                  value={form.property_unit}
                  onChange={(event) => setField("property_unit", event.target.value)}
                  disabled={!form.property}
                  className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm disabled:bg-surface-50"
                >
                  <option value="">Whole property</option>
                  {availableUnits.map((unit) => (
                    <option key={unit.id} value={unit.id}>
                      {unit.unit_reference} · {unit.unit_name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium text-surface-700">
                  Tenancy {tenancyRequired ? "" : "(optional)"}
                </span>
                <select
                  required={tenancyRequired}
                  value={form.tenancy}
                  onChange={(event) => setField("tenancy", event.target.value)}
                  disabled={!form.property}
                  className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm disabled:bg-surface-50"
                >
                  <option value="">No linked tenancy</option>
                  {availableTenancies.map((tenancy) => (
                    <option key={tenancy.id} value={tenancy.id}>
                      {tenancy.agreement_reference} · {tenancy.tenant_name || "Tenant"}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium text-surface-700">Inspection date</span>
                <input
                  required
                  type="date"
                  value={form.inspection_date}
                  onChange={(event) => setField("inspection_date", event.target.value)}
                  className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
                />
              </label>
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium text-surface-700">Inspector</span>
                <select
                  value={form.inspector}
                  onChange={(event) => setField("inspector", event.target.value)}
                  className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
                >
                  <option value="">Assign me as inspector</option>
                  {inspectors.map((person) => (
                    <option key={person.user_id} value={person.user_id}>
                      {person.name} · {person.role.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-surface-700">Summary</span>
              <textarea
                rows={3}
                maxLength={5000}
                value={form.summary}
                onChange={(event) => setField("summary", event.target.value)}
                className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
                placeholder="Briefly describe the inspection."
              />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-xs font-medium text-surface-700">Notes</span>
              <textarea
                rows={3}
                value={form.notes}
                onChange={(event) => setField("notes", event.target.value)}
                className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
              />
            </label>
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
                disabled={saving || properties.length === 0}
                className="min-h-11 flex-1 rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white disabled:opacity-60"
              >
                {saving ? "Creating..." : "Create inspection"}
              </button>
            </div>
          </form>
        )}
      </aside>
    </div>
  );
}

export function InspectionsPage() {
  const navigate = useNavigate();
  const { activeOrg } = useOrganization();
  const [inspections, setInspections] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [type, setType] = useState("");
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [submittedSearch, setSubmittedSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(false);

  async function loadInspections(requestedPage = page) {
    setLoading(true);
    setError("");
    const params = { page: requestedPage };
    if (type) params.inspection_type = type;
    if (status) params.status = status;
    if (submittedSearch) params.search = submittedSearch;
    try {
      const response = await apiClient.get("/inspections/", { params });
      setInspections(response.data.results || []);
      setCount(response.data.count || 0);
      setPage(response.data.page || requestedPage);
      setTotalPages(response.data.total_pages || 1);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, "Unable to load inspections."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadInspections(1);
  }, [activeOrg?.id, type, status, submittedSearch]);

  function searchInspections(event) {
    event.preventDefault();
    setPage(1);
    setSubmittedSearch(search.trim());
  }

  function handleCreated(inspection) {
    setFormOpen(false);
    navigate(`/inspections/${inspection.id}`);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-surface-950">Inspections</h1>
          <p className="mt-1 text-sm text-surface-500">
            Create inspections and review the organization’s inspection history.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setFormOpen(true)}
          className="flex min-h-11 items-center gap-2 rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900"
        >
          <Plus className="h-4 w-4" />
          Create inspection
        </button>
      </div>

      <form
        onSubmit={searchInspections}
        className="grid gap-3 rounded-xl border border-surface-200 bg-white p-4 md:grid-cols-[minmax(0,1fr)_12rem_12rem_auto]"
      >
        <label className="relative">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search property, tenancy, inspector, or summary"
            className="min-h-11 w-full rounded-lg border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600"
          />
        </label>
        <select
          value={type}
          onChange={(event) => { setType(event.target.value); setPage(1); }}
          aria-label="Filter by inspection type"
          className="min-h-11 rounded-lg border border-surface-300 px-3 text-sm"
        >
          <option value="">All inspection types</option>
          {inspectionTypes.map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
        <select
          value={status}
          onChange={(event) => { setStatus(event.target.value); setPage(1); }}
          aria-label="Filter by inspection status"
          className="min-h-11 rounded-lg border border-surface-300 px-3 text-sm"
        >
          <option value="">All statuses</option>
          {inspectionStatuses.map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
        <button
          type="submit"
          className="min-h-11 rounded-lg border border-primary-800 px-4 text-sm font-semibold text-primary-900 hover:bg-primary-50"
        >
          Search
        </button>
      </form>

      {loading ? (
        <div className="flex items-center gap-2 rounded-xl border border-surface-200 bg-white p-6 text-sm text-surface-500">
          <LoaderCircle className="h-4 w-4 animate-spin" />
          Loading inspection history...
        </div>
      ) : error ? (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error}
        </div>
      ) : (
        <section className="overflow-hidden rounded-xl border border-surface-200 bg-white">
          <div className="border-b border-surface-200 px-5 py-4">
            <h2 className="text-sm font-semibold text-surface-900">
              {count} inspection{count === 1 ? "" : "s"}
            </h2>
          </div>
          {inspections.length ? (
            <div className="divide-y divide-surface-100">
              {inspections.map((inspection) => (
                <Link
                  key={inspection.id}
                  to={`/inspections/${inspection.id}`}
                  className="flex flex-wrap items-center justify-between gap-4 px-5 py-4 hover:bg-surface-50"
                >
                  <span className="flex min-w-0 items-center gap-3">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary-50 text-primary-700">
                      <ClipboardCheck className="h-5 w-5" />
                    </span>
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-semibold text-surface-900">
                        {inspection.property_name}
                        {inspection.property_unit_name ? ` · ${inspection.property_unit_name}` : ""}
                      </span>
                      <span className="mt-1 block truncate text-xs text-surface-500">
                        {inspection.inspection_type_display} · {inspection.inspector_name}
                        {inspection.tenancy_reference ? ` · ${inspection.tenancy_reference}` : ""}
                      </span>
                    </span>
                  </span>
                  <span className="flex items-center gap-3">
                    <span className="flex items-center gap-1 text-xs text-surface-500">
                      <CalendarDays className="h-3.5 w-3.5" />
                      {formatDate(inspection.inspection_date)}
                    </span>
                    <span className="rounded-full bg-surface-100 px-2.5 py-1 text-[11px] font-semibold text-surface-700">
                      {inspection.status_display}
                    </span>
                  </span>
                </Link>
              ))}
            </div>
          ) : (
            <div className="flex flex-col items-center px-5 py-12 text-center">
              <ClipboardCheck className="h-8 w-8 text-surface-300" />
              <p className="mt-3 text-sm font-semibold text-surface-700">No inspections found</p>
              <p className="mt-1 text-xs text-surface-500">
                Create an inspection or adjust the type, status, or search filters.
              </p>
            </div>
          )}
        </section>
      )}

      {!loading && !error && totalPages > 1 && (
        <div className="flex items-center justify-between rounded-xl border border-surface-200 bg-white px-4 py-3">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => { const next = page - 1; setPage(next); loadInspections(next); }}
            className="min-h-9 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50"
          >
            Previous
          </button>
          <p className="text-xs text-surface-500">Page {page} of {totalPages}</p>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => { const next = page + 1; setPage(next); loadInspections(next); }}
            className="min-h-9 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50"
          >
            Next
          </button>
        </div>
      )}

      {formOpen && (
        <InspectionFormDialog
          onClose={() => setFormOpen(false)}
          onSaved={handleCreated}
        />
      )}
    </div>
  );
}

export function InspectionDetailPage() {
  const { inspectionId } = useParams();
  const { activeOrg } = useOrganization();
  const [inspection, setInspection] = useState(null);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [itemError, setItemError] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editingItem, setEditingItem] = useState(null);
  const [itemForm, setItemForm] = useState(emptyChecklistForm);
  const [saving, setSaving] = useState(false);
  const [deletingId, setDeletingId] = useState("");
  const [uploadingId, setUploadingId] = useState("");

  async function loadItems() {
    const response = await apiClient.get(
      `/inspections/${inspectionId}/checklist-items/`,
    );
    setItems(response.data || []);
  }

  async function loadInspection() {
    setLoading(true);
    setError("");
    try {
      const response = await apiClient.get(`/inspections/${inspectionId}/`);
      setInspection(response.data);
      await loadItems();
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, "Unable to load inspection details."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadInspection();
  }, [activeOrg?.id, inspectionId]);

  function openCreateItem() {
    setEditingItem(null);
    setItemForm(emptyChecklistForm);
    setItemError("");
    setFormOpen(true);
  }

  function openEditItem(item) {
    setEditingItem(item);
    setItemForm({
      area: item.area,
      condition: item.condition,
      comments: item.comments || "",
      required_action: item.required_action || "",
      position: String(item.position ?? 0),
    });
    setItemError("");
    setFormOpen(true);
  }

  async function saveItem(event) {
    event.preventDefault();
    setSaving(true);
    setItemError("");
    const payload = {
      area: itemForm.area.trim(),
      condition: itemForm.condition,
      comments: itemForm.comments.trim(),
      required_action: itemForm.required_action.trim(),
      position: Number(itemForm.position) || 0,
    };
    const endpoint = `/inspections/${inspectionId}/checklist-items/`;
    try {
      if (editingItem) {
        await apiClient.patch(`${endpoint}${editingItem.id}/`, payload);
      } else {
        await apiClient.post(endpoint, payload);
      }
      setFormOpen(false);
      await loadItems();
    } catch (requestError) {
      setItemError(getApiErrorMessage(requestError, "Unable to save checklist item."));
    } finally {
      setSaving(false);
    }
  }

  async function deleteItem(item) {
    if (!window.confirm(`Remove "${item.area}" from this inspection checklist?`)) return;
    setDeletingId(item.id);
    setItemError("");
    try {
      await apiClient.delete(
        `/inspections/${inspectionId}/checklist-items/${item.id}/`,
      );
      await loadItems();
    } catch (requestError) {
      setItemError(getApiErrorMessage(requestError, "Unable to delete checklist item."));
    } finally {
      setDeletingId("");
    }
  }

  async function uploadPhoto(itemId, event) {
    const photo = event.target.files?.[0];
    if (!photo) return;
    setUploadingId(itemId);
    setItemError("");
    try {
      const payload = new FormData();
      payload.append("photo", photo);
      await apiClient.post(
        `/inspections/${inspectionId}/checklist-items/${itemId}/photos/`,
        payload,
        { headers: { "Content-Type": "multipart/form-data" } },
      );
      await loadItems();
      event.target.value = "";
    } catch (requestError) {
      setItemError(getApiErrorMessage(requestError, "Unable to upload inspection photo."));
    } finally {
      setUploadingId("");
    }
  }

  if (loading) {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-surface-200 bg-white p-6 text-sm text-surface-500">
        <LoaderCircle className="h-4 w-4 animate-spin" />
        Loading inspection...
      </div>
    );
  }
  if (error || !inspection) {
    return (
      <div className="space-y-4">
        <Link to="/inspections" className="inline-flex items-center gap-2 text-sm font-semibold text-primary-800">
          <ArrowLeft className="h-4 w-4" /> Inspection history
        </Link>
        <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error || "Inspection not found."}
        </p>
      </div>
    );
  }

  const hasHandover = ["MOVE_IN", "MOVE_OUT"].includes(inspection.inspection_type);

  return (
    <div className="space-y-6">
      <Link to="/inspections" className="inline-flex min-h-10 items-center gap-2 text-sm font-semibold text-primary-800 hover:underline">
        <ArrowLeft className="h-4 w-4" />
        Back to inspection history
      </Link>
      <section className="rounded-xl border border-surface-200 bg-white p-5 sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-primary-700">
              {inspection.inspection_type_display} · {inspection.status_display}
            </p>
            <h1 className="mt-2 text-xl font-bold text-surface-950">
              {inspection.property_name}
              {inspection.property_unit_name ? ` · ${inspection.property_unit_name}` : ""}
            </h1>
            <p className="mt-1 text-sm text-surface-500">
              {inspection.property_reference} · {formatDate(inspection.inspection_date)}
              {inspection.tenancy_reference ? ` · ${inspection.tenancy_reference}` : ""}
            </p>
          </div>
          {hasHandover && (
            <Link
              to={`/handovers/${inspection.id}`}
              className="flex min-h-10 items-center gap-2 rounded-lg border border-primary-800 px-3 text-xs font-semibold text-primary-900 hover:bg-primary-50"
            >
              Open handover
            </Link>
          )}
        </div>
        <dl className="mt-6 grid gap-4 border-t border-surface-100 pt-5 sm:grid-cols-2">
          <div>
            <dt className="text-xs text-surface-500">Inspector</dt>
            <dd className="mt-1 text-sm font-medium text-surface-900">{inspection.inspector_name}</dd>
          </div>
          <div>
            <dt className="text-xs text-surface-500">Inspection date</dt>
            <dd className="mt-1 text-sm font-medium text-surface-900">{formatDate(inspection.inspection_date)}</dd>
          </div>
          {inspection.summary && (
            <div className="sm:col-span-2">
              <dt className="text-xs text-surface-500">Summary</dt>
              <dd className="mt-1 whitespace-pre-wrap text-sm text-surface-800">{inspection.summary}</dd>
            </div>
          )}
          {inspection.notes && (
            <div className="sm:col-span-2">
              <dt className="text-xs text-surface-500">Notes</dt>
              <dd className="mt-1 whitespace-pre-wrap text-sm text-surface-800">{inspection.notes}</dd>
            </div>
          )}
        </dl>
      </section>

      <section className="overflow-hidden rounded-xl border border-surface-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-surface-200 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-surface-900">Inspection checklist</h2>
            <p className="mt-1 text-xs text-surface-500">
              Record each area’s condition, comments, evidence, and required action.
            </p>
          </div>
          <button
            type="button"
            onClick={openCreateItem}
            className="flex min-h-10 items-center gap-2 rounded-lg bg-primary-950 px-3 text-xs font-semibold text-white"
          >
            <Plus className="h-4 w-4" />
            Add area
          </button>
        </div>
        {itemError && (
          <p role="alert" className="m-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
            {itemError}
          </p>
        )}
        {items.length ? (
          <div className="divide-y divide-surface-100">
            {items.map((item) => (
              <article key={item.id} className="space-y-4 p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-surface-900">{item.area}</h3>
                      <span className="rounded-full bg-surface-100 px-2.5 py-1 text-[11px] font-semibold text-surface-700">
                        {item.condition_display}
                      </span>
                    </div>
                    {item.comments && (
                      <p className="mt-2 whitespace-pre-wrap text-sm text-surface-600">{item.comments}</p>
                    )}
                    {item.required_action && (
                      <p className="mt-2 text-xs text-amber-800">
                        <strong>Required action:</strong> {item.required_action}
                      </p>
                    )}
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => openEditItem(item)}
                      className="flex min-h-9 items-center gap-1.5 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700"
                    >
                      <Pencil className="h-3.5 w-3.5" /> Edit
                    </button>
                    <button
                      type="button"
                      disabled={deletingId === item.id}
                      onClick={() => deleteItem(item)}
                      className="flex min-h-9 items-center gap-1.5 rounded-lg border border-rose-200 px-3 text-xs font-semibold text-rose-700 disabled:opacity-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Remove
                    </button>
                  </div>
                </div>
                <div className="border-t border-surface-100 pt-3">
                  <div className="flex items-center gap-2 text-xs font-semibold text-surface-700">
                    <FileImage className="h-4 w-4" /> Photos ({item.photos?.length || 0})
                  </div>
                  {item.photos?.length > 0 && (
                    <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      {item.photos.map((photo) => (
                        <div key={photo.id} className="space-y-1">
                          <PrivateWorkOrderPhoto photo={photo} />
                          <p className="truncate text-[11px] text-surface-500">{photo.original_filename}</p>
                        </div>
                      ))}
                    </div>
                  )}
                  <label className="mt-3 block max-w-sm">
                    <span className="sr-only">Upload a checklist photo for {item.area}</span>
                    <input
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                      onChange={(event) => uploadPhoto(item.id, event)}
                      disabled={uploadingId === item.id || (item.photos?.length || 0) >= 10}
                      className="block w-full text-xs text-surface-600 file:mr-3 file:min-h-9 file:rounded-lg file:border-0 file:bg-surface-100 file:px-3 file:text-xs file:font-semibold disabled:opacity-50"
                    />
                    <span className="mt-1 block text-[11px] text-surface-500">
                      JPEG, PNG, or WebP; maximum 10 MB per image and 10 images per area.
                      {uploadingId === item.id ? " Uploading..." : ""}
                    </span>
                  </label>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className="flex flex-col items-center px-5 py-12 text-center">
            <ClipboardCheck className="h-8 w-8 text-surface-300" />
            <p className="mt-3 text-sm font-semibold text-surface-700">Checklist is empty</p>
            <p className="mt-1 text-xs text-surface-500">Add the first area to begin recording conditions.</p>
          </div>
        )}
      </section>

      {formOpen && (
        <div className="fixed inset-0 z-50">
          <button
            type="button"
            aria-label="Close checklist form"
            className="absolute inset-0 bg-surface-950/50"
            onClick={() => setFormOpen(false)}
          />
          <aside className="absolute inset-y-0 right-0 w-full max-w-lg overflow-y-auto bg-white p-5 shadow-2xl sm:p-6">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 className="text-lg font-bold text-surface-950">
                  {editingItem ? "Edit checklist area" : "Add checklist area"}
                </h2>
                <p className="mt-1 text-xs text-surface-500">
                  Condition, comments, and required action can be updated after the inspection.
                </p>
              </div>
              <button
                type="button"
                aria-label="Close"
                onClick={() => setFormOpen(false)}
                className="flex h-10 w-10 items-center justify-center rounded-lg text-surface-500 hover:bg-surface-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={saveItem} className="mt-6 space-y-4">
              {itemError && (
                <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
                  {itemError}
                </p>
              )}
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium text-surface-700">Area</span>
                <input
                  required
                  maxLength={150}
                  value={itemForm.area}
                  onChange={(event) => setItemForm({ ...itemForm, area: event.target.value })}
                  placeholder="Walls and paint"
                  className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
                />
              </label>
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium text-surface-700">Condition</span>
                <select
                  value={itemForm.condition}
                  onChange={(event) => setItemForm({ ...itemForm, condition: event.target.value })}
                  className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
                >
                  {conditionOptions.map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium text-surface-700">Comments</span>
                <textarea
                  rows={3}
                  value={itemForm.comments}
                  onChange={(event) => setItemForm({ ...itemForm, comments: event.target.value })}
                  className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
                />
              </label>
              <label className="block">
                <span className="mb-1.5 block text-xs font-medium text-surface-700">Required action</span>
                <textarea
                  rows={3}
                  value={itemForm.required_action}
                  onChange={(event) => setItemForm({ ...itemForm, required_action: event.target.value })}
                  className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
                />
              </label>
              <label className="block max-w-40">
                <span className="mb-1.5 block text-xs font-medium text-surface-700">Display position</span>
                <input
                  type="number"
                  min="0"
                  value={itemForm.position}
                  onChange={(event) => setItemForm({ ...itemForm, position: event.target.value })}
                  className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
                />
              </label>
              <button
                type="submit"
                disabled={saving}
                className="min-h-11 w-full rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white disabled:opacity-60"
              >
                {saving ? "Saving..." : editingItem ? "Save changes" : "Add area"}
              </button>
            </form>
          </aside>
        </div>
      )}
    </div>
  );
}
