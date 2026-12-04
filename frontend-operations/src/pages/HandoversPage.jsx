import React, { useEffect, useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  KeyRound,
  LoaderCircle,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";
import apiClient from "../api/client";
import { useOrganization } from "../contexts/OrganizationContext";
import {
  formatDate,
  getApiErrorMessage,
  inspectionTypes,
  meterTypes,
} from "../utils/inspectionHelpers";

const emptyHandover = {
  key_count: "",
  key_notes: "",
  property_condition: "",
  damage_observations: "",
};

const emptyReading = {
  meter_type: "ELECTRICITY",
  meter_identifier: "",
  reading: "",
  unit: "",
  notes: "",
};

function isMissingHandover(error) {
  return error?.message === "Handover record not found.";
}

function dateTime(value) {
  return value ? new Date(value).toLocaleString() : "Not acknowledged";
}

export function HandoversPage() {
  const { activeOrg } = useOrganization();
  const [inspections, setInspections] = useState([]);
  const [inspectionType, setInspectionType] = useState("");
  const [search, setSearch] = useState("");
  const [submittedSearch, setSubmittedSearch] = useState("");
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadInspections(requestedPage = page) {
    setLoading(true);
    setError("");
    const types = inspectionType ? [inspectionType] : ["MOVE_IN", "MOVE_OUT"];
    const pageSize = inspectionType ? 20 : 10;
    try {
      const responses = await Promise.all(
        types.map((type) =>
          apiClient.get("/inspections/", {
            params: {
              inspection_type: type,
              page: requestedPage,
              page_size: pageSize,
              ...(submittedSearch ? { search: submittedSearch } : {}),
            },
          }),
        ),
      );
      const results = responses
        .flatMap((response) => response.data.results || [])
        .sort((left, right) =>
          right.inspection_date.localeCompare(left.inspection_date),
        );
      const resultCount = responses.reduce(
        (total, response) => total + (response.data.count || 0),
        0,
      );
      setInspections(results);
      setCount(resultCount);
      setPage(requestedPage);
      setTotalPages(Math.max(1, Math.ceil(resultCount / 20)));
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, "Unable to load handover history."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadInspections(1);
  }, [activeOrg?.id, inspectionType, submittedSearch]);

  function searchHandovers(event) {
    event.preventDefault();
    setPage(1);
    setSubmittedSearch(search.trim());
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-surface-950">Move-in & move-out handovers</h1>
        <p className="mt-1 text-sm text-surface-500">
          Review handover history and manage keys, meter readings, condition reports, and acknowledgements.
        </p>
      </div>
      <form
        onSubmit={searchHandovers}
        className="grid gap-3 rounded-xl border border-surface-200 bg-white p-4 md:grid-cols-[minmax(0,1fr)_14rem_auto]"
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
          value={inspectionType}
          onChange={(event) => { setInspectionType(event.target.value); setPage(1); }}
          aria-label="Filter by handover type"
          className="min-h-11 rounded-lg border border-surface-300 px-3 text-sm"
        >
          <option value="">Move-in and move-out</option>
          {inspectionTypes
            .filter(([value]) => ["MOVE_IN", "MOVE_OUT"].includes(value))
            .map(([value, label]) => (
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
          Loading handover history...
        </div>
      ) : error ? (
        <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error}
        </p>
      ) : (
        <section className="overflow-hidden rounded-xl border border-surface-200 bg-white">
          <div className="border-b border-surface-200 px-5 py-4">
            <h2 className="text-sm font-semibold text-surface-900">
              {count} move-in / move-out inspection{count === 1 ? "" : "s"}
            </h2>
          </div>
          {inspections.length ? (
            <div className="divide-y divide-surface-100">
              {inspections.map((inspection) => (
                <article
                  key={inspection.id}
                  className="flex flex-wrap items-center justify-between gap-4 px-5 py-4"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary-50 text-primary-700">
                      <KeyRound className="h-5 w-5" />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-surface-900">
                        {inspection.property_name}
                        {inspection.property_unit_name ? ` · ${inspection.property_unit_name}` : ""}
                      </p>
                      <p className="mt-1 truncate text-xs text-surface-500">
                        {inspection.inspection_type_display} · {formatDate(inspection.inspection_date)}
                        {inspection.tenancy_reference ? ` · ${inspection.tenancy_reference}` : ""}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    {!inspection.tenancy && (
                      <span className="text-xs font-medium text-amber-700">Tenancy required</span>
                    )}
                    <span className="rounded-full bg-surface-100 px-2.5 py-1 text-[11px] font-semibold text-surface-700">
                      {inspection.status_display}
                    </span>
                    <Link
                      to={`/handovers/${inspection.id}`}
                      className="flex min-h-9 items-center rounded-lg border border-primary-800 px-3 text-xs font-semibold text-primary-900 hover:bg-primary-50"
                    >
                      Manage handover
                    </Link>
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <div className="flex flex-col items-center px-5 py-12 text-center">
              <KeyRound className="h-8 w-8 text-surface-300" />
              <p className="mt-3 text-sm font-semibold text-surface-700">No move-in or move-out inspections</p>
              <p className="mt-1 text-xs text-surface-500">
                Create a move-in or move-out inspection to start a handover record.
              </p>
              <Link to="/inspections" className="mt-4 text-xs font-semibold text-primary-800 hover:underline">
                Go to inspections
              </Link>
            </div>
          )}
        </section>
      )}
      {!loading && !error && totalPages > 1 && (
        <div className="flex items-center justify-between rounded-xl border border-surface-200 bg-white px-4 py-3">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => loadInspections(page - 1)}
            className="min-h-9 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50"
          >
            Previous
          </button>
          <p className="text-xs text-surface-500">Page {page} of {totalPages}</p>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => loadInspections(page + 1)}
            className="min-h-9 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}

export function HandoverDetailPage() {
  const { inspectionId } = useParams();
  const { activeOrg } = useOrganization();
  const [inspection, setInspection] = useState(null);
  const [handover, setHandover] = useState(null);
  const [form, setForm] = useState(emptyHandover);
  const [readingForm, setReadingForm] = useState(emptyReading);
  const [tenantAck, setTenantAck] = useState({ acknowledged_by_name: "", notes: "" });
  const [managementNotes, setManagementNotes] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [readingSaving, setReadingSaving] = useState(false);
  const [ackSaving, setAckSaving] = useState("");
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");

  async function loadHandover() {
    const response = await apiClient.get(`/inspections/${inspectionId}/handover/`);
    setHandover(response.data);
    setForm({
      key_count: response.data.key_count ?? "",
      key_notes: response.data.key_notes || "",
      property_condition: response.data.property_condition || "",
      damage_observations: response.data.damage_observations || "",
    });
  }

  async function loadPage() {
    setLoading(true);
    setError("");
    try {
      const response = await apiClient.get(`/inspections/${inspectionId}/`);
      setInspection(response.data);
      if (!["MOVE_IN", "MOVE_OUT"].includes(response.data.inspection_type)) {
        setError("Handover records are only available for move-in or move-out inspections.");
        setHandover(null);
        return;
      }
      try {
        await loadHandover();
      } catch (requestError) {
        if (isMissingHandover(requestError)) {
          setHandover(null);
          setForm(emptyHandover);
        } else {
          throw requestError;
        }
      }
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, "Unable to load the handover."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadPage();
  }, [activeOrg?.id, inspectionId]);

  async function saveHandover(event) {
    event.preventDefault();
    setSaving(true);
    setActionError("");
    const payload = {
      key_count: form.key_count === "" ? null : Number(form.key_count),
      key_notes: form.key_notes.trim(),
      property_condition: form.property_condition.trim(),
      damage_observations: form.damage_observations.trim(),
    };
    try {
      const response = handover
        ? await apiClient.patch(`/inspections/${inspectionId}/handover/`, payload)
        : await apiClient.post(`/inspections/${inspectionId}/handover/`, payload);
      setHandover(response.data);
      setForm({
        key_count: response.data.key_count ?? "",
        key_notes: response.data.key_notes || "",
        property_condition: response.data.property_condition || "",
        damage_observations: response.data.damage_observations || "",
      });
    } catch (requestError) {
      setActionError(getApiErrorMessage(requestError, "Unable to save the handover."));
    } finally {
      setSaving(false);
    }
  }

  async function addMeterReading(event) {
    event.preventDefault();
    if (!handover) return;
    setReadingSaving(true);
    setActionError("");
    try {
      await apiClient.post(
        `/inspections/${inspectionId}/handover/meter-readings/`,
        {
          ...readingForm,
          meter_identifier: readingForm.meter_identifier.trim(),
          unit: readingForm.unit.trim(),
          notes: readingForm.notes.trim(),
        },
      );
      setReadingForm(emptyReading);
      await loadHandover();
    } catch (requestError) {
      setActionError(getApiErrorMessage(requestError, "Unable to add meter reading."));
    } finally {
      setReadingSaving(false);
    }
  }

  async function deleteMeterReading(reading) {
    if (!window.confirm(`Remove the ${reading.meter_type_display.toLowerCase()} meter reading?`)) return;
    setActionError("");
    try {
      await apiClient.delete(
        `/inspections/${inspectionId}/handover/meter-readings/${reading.id}/`,
      );
      await loadHandover();
    } catch (requestError) {
      setActionError(getApiErrorMessage(requestError, "Unable to remove meter reading."));
    }
  }

  async function recordAcknowledgement(type, event) {
    event.preventDefault();
    if (!handover) return;
    setAckSaving(type);
    setActionError("");
    const isTenant = type === "tenant";
    const endpoint = isTenant
      ? "tenant-acknowledgement"
      : "management-acknowledgement";
    const payload = isTenant
      ? {
          acknowledged_by_name: tenantAck.acknowledged_by_name.trim(),
          notes: tenantAck.notes.trim(),
        }
      : { notes: managementNotes.trim() };
    try {
      const response = await apiClient.post(
        `/inspections/${inspectionId}/handover/${endpoint}/`,
        payload,
      );
      setHandover(response.data);
      if (isTenant) setTenantAck({ acknowledged_by_name: "", notes: "" });
      else setManagementNotes("");
    } catch (requestError) {
      setActionError(getApiErrorMessage(requestError, "Unable to record acknowledgement."));
    } finally {
      setAckSaving("");
    }
  }

  if (loading) {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-surface-200 bg-white p-6 text-sm text-surface-500">
        <LoaderCircle className="h-4 w-4 animate-spin" />
        Loading handover...
      </div>
    );
  }
  if (error || !inspection) {
    return (
      <div className="space-y-4">
        <Link to="/handovers" className="inline-flex items-center gap-2 text-sm font-semibold text-primary-800">
          <ArrowLeft className="h-4 w-4" /> Handover history
        </Link>
        <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error || "Inspection not found."}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Link to="/handovers" className="inline-flex min-h-10 items-center gap-2 text-sm font-semibold text-primary-800 hover:underline">
        <ArrowLeft className="h-4 w-4" />
        Back to handover history
      </Link>
      <section className="rounded-xl border border-surface-200 bg-white p-5 sm:p-7">
        <p className="text-xs font-semibold uppercase tracking-wider text-primary-700">
          {inspection.inspection_type_display} inspection
        </p>
        <h1 className="mt-2 text-xl font-bold text-surface-950">
          Handover · {inspection.property_name}
          {inspection.property_unit_name ? ` · ${inspection.property_unit_name}` : ""}
        </h1>
        <p className="mt-1 text-sm text-surface-500">
          {formatDate(inspection.inspection_date)}
          {inspection.tenancy_reference ? ` · ${inspection.tenancy_reference}` : ""}
        </p>
        {!inspection.tenancy && (
          <p role="alert" className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
            Link a tenancy to this inspection before creating its handover record.
          </p>
        )}
      </section>

      {actionError && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {actionError}
        </p>
      )}

      <form onSubmit={saveHandover} className="space-y-5 rounded-xl border border-surface-200 bg-white p-5 sm:p-6">
        <div>
          <h2 className="text-sm font-semibold text-surface-900">Handover record</h2>
          <p className="mt-1 text-xs text-surface-500">
            Record keys and the property’s overall condition. Area-by-area observations belong in the inspection checklist.
          </p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-surface-700">Number of keys</span>
            <input
              type="number"
              min="0"
              max="32767"
              value={form.key_count}
              onChange={(event) => setForm({ ...form, key_count: event.target.value })}
              className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-surface-700">Key handover notes</span>
            <input
              value={form.key_notes}
              onChange={(event) => setForm({ ...form, key_notes: event.target.value })}
              className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
              placeholder="Keys provided for the front door and mailbox"
            />
          </label>
        </div>
        <label className="block">
          <span className="mb-1.5 block text-xs font-medium text-surface-700">Overall property condition</span>
          <textarea
            rows={3}
            value={form.property_condition}
            onChange={(event) => setForm({ ...form, property_condition: event.target.value })}
            className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
          />
        </label>
        <label className="block">
          <span className="mb-1.5 block text-xs font-medium text-surface-700">Damage observations</span>
          <textarea
            rows={3}
            value={form.damage_observations}
            onChange={(event) => setForm({ ...form, damage_observations: event.target.value })}
            className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
          />
        </label>
        <button
          type="submit"
          disabled={saving || (!handover && !inspection.tenancy)}
          className="flex min-h-10 items-center justify-center gap-2 rounded-lg bg-primary-950 px-4 text-xs font-semibold text-white disabled:opacity-50"
        >
          {saving ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
          {saving ? "Saving..." : handover ? "Save handover details" : "Create handover record"}
        </button>
      </form>

      {handover && (
        <>
          <section className="overflow-hidden rounded-xl border border-surface-200 bg-white">
            <div className="border-b border-surface-200 px-5 py-4">
              <h2 className="text-sm font-semibold text-surface-900">Meter readings</h2>
              <p className="mt-1 text-xs text-surface-500">Record each applicable utility meter and its reading.</p>
            </div>
            {handover.meter_readings?.length ? (
              <div className="divide-y divide-surface-100">
                {handover.meter_readings.map((reading) => (
                  <div key={reading.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                    <div>
                      <p className="text-sm font-semibold text-surface-900">
                        {reading.meter_type_display}
                        {reading.meter_identifier ? ` · ${reading.meter_identifier}` : ""}
                      </p>
                      <p className="mt-1 text-xs text-surface-500">
                        {reading.reading} {reading.unit}
                        {reading.notes ? ` · ${reading.notes}` : ""}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => deleteMeterReading(reading)}
                      className="flex min-h-9 items-center gap-1.5 rounded-lg border border-rose-200 px-3 text-xs font-semibold text-rose-700"
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Remove
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <p className="px-5 py-5 text-xs text-surface-500">No meter readings recorded.</p>
            )}
            <form onSubmit={addMeterReading} className="grid gap-3 border-t border-surface-200 bg-surface-50 p-4 sm:grid-cols-2 lg:grid-cols-5">
              <label className="block">
                <span className="mb-1 block text-[11px] font-medium text-surface-600">Meter</span>
                <select
                  value={readingForm.meter_type}
                  onChange={(event) => setReadingForm({ ...readingForm, meter_type: event.target.value })}
                  className="min-h-10 w-full rounded-lg border border-surface-300 px-2 text-xs"
                >
                  {meterTypes.map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1 block text-[11px] font-medium text-surface-600">Meter ID</span>
                <input
                  value={readingForm.meter_identifier}
                  onChange={(event) => setReadingForm({ ...readingForm, meter_identifier: event.target.value })}
                  className="min-h-10 w-full rounded-lg border border-surface-300 px-2 text-xs"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-[11px] font-medium text-surface-600">Reading</span>
                <input
                  required
                  type="number"
                  min="0"
                  step="0.001"
                  value={readingForm.reading}
                  onChange={(event) => setReadingForm({ ...readingForm, reading: event.target.value })}
                  className="min-h-10 w-full rounded-lg border border-surface-300 px-2 text-xs"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-[11px] font-medium text-surface-600">Unit</span>
                <input
                  value={readingForm.unit}
                  onChange={(event) => setReadingForm({ ...readingForm, unit: event.target.value })}
                  placeholder="kWh, m³"
                  className="min-h-10 w-full rounded-lg border border-surface-300 px-2 text-xs"
                />
              </label>
              <button
                type="submit"
                disabled={readingSaving}
                className="mt-auto flex min-h-10 items-center justify-center gap-1 rounded-lg bg-primary-950 px-3 text-xs font-semibold text-white disabled:opacity-60"
              >
                {readingSaving ? "Adding..." : <><Plus className="h-3.5 w-3.5" /> Add reading</>}
              </button>
              <label className="block sm:col-span-2 lg:col-span-5">
                <span className="mb-1 block text-[11px] font-medium text-surface-600">Reading notes (optional)</span>
                <input
                  value={readingForm.notes}
                  onChange={(event) => setReadingForm({ ...readingForm, notes: event.target.value })}
                  className="min-h-10 w-full rounded-lg border border-surface-300 px-3 text-xs"
                />
              </label>
            </form>
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-xl border border-surface-200 bg-white p-5">
              <h2 className="text-sm font-semibold text-surface-900">Tenant acknowledgement</h2>
              {handover.tenant_acknowledged ? (
                <div className="mt-4 rounded-lg bg-emerald-50 p-4">
                  <p className="flex items-center gap-2 text-sm font-semibold text-emerald-800">
                    <CheckCircle2 className="h-4 w-4" /> Signed acknowledgement recorded
                  </p>
                  <dl className="mt-3 space-y-2 text-xs">
                    <div><dt className="inline text-surface-500">Tenant: </dt><dd className="inline font-medium text-surface-800">{handover.tenant_acknowledgement_name}</dd></div>
                    <div><dt className="inline text-surface-500">Recorded: </dt><dd className="inline text-surface-800">{dateTime(handover.tenant_acknowledged_at)}</dd></div>
                    <div><dt className="inline text-surface-500">Recorded by: </dt><dd className="inline text-surface-800">{handover.tenant_acknowledgement_recorded_by_name || "Unavailable"}</dd></div>
                    {handover.tenant_acknowledgement_notes && (
                      <div><dt className="inline text-surface-500">Notes: </dt><dd className="inline text-surface-800">{handover.tenant_acknowledgement_notes}</dd></div>
                    )}
                  </dl>
                </div>
              ) : (
                <form onSubmit={(event) => recordAcknowledgement("tenant", event)} className="mt-4 space-y-3">
                  <p className="text-xs leading-5 text-surface-500">Record the tenant’s signed acknowledgement and the name shown on it.</p>
                  <label className="block">
                    <span className="mb-1 block text-xs font-medium text-surface-700">Tenant name on acknowledgement</span>
                    <input
                      required
                      value={tenantAck.acknowledged_by_name}
                      onChange={(event) => setTenantAck({ ...tenantAck, acknowledged_by_name: event.target.value })}
                      className="min-h-10 w-full rounded-lg border border-surface-300 px-3 text-sm"
                    />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-xs font-medium text-surface-700">Notes (optional)</span>
                    <textarea
                      rows={2}
                      value={tenantAck.notes}
                      onChange={(event) => setTenantAck({ ...tenantAck, notes: event.target.value })}
                      className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
                    />
                  </label>
                  <button
                    type="submit"
                    disabled={ackSaving === "tenant"}
                    className="min-h-10 rounded-lg border border-primary-800 px-3 text-xs font-semibold text-primary-900 disabled:opacity-50"
                  >
                    {ackSaving === "tenant" ? "Recording..." : "Record tenant acknowledgement"}
                  </button>
                </form>
              )}
            </div>

            <div className="rounded-xl border border-surface-200 bg-white p-5">
              <h2 className="text-sm font-semibold text-surface-900">Management acknowledgement</h2>
              {handover.management_acknowledged ? (
                <div className="mt-4 rounded-lg bg-emerald-50 p-4">
                  <p className="flex items-center gap-2 text-sm font-semibold text-emerald-800">
                    <CheckCircle2 className="h-4 w-4" /> Management acknowledgement recorded
                  </p>
                  <dl className="mt-3 space-y-2 text-xs">
                    <div><dt className="inline text-surface-500">Recorded by: </dt><dd className="inline font-medium text-surface-800">{handover.management_acknowledged_by_name || "Unavailable"}</dd></div>
                    <div><dt className="inline text-surface-500">Recorded: </dt><dd className="inline text-surface-800">{dateTime(handover.management_acknowledged_at)}</dd></div>
                    {handover.management_acknowledgement_notes && (
                      <div><dt className="inline text-surface-500">Notes: </dt><dd className="inline text-surface-800">{handover.management_acknowledgement_notes}</dd></div>
                    )}
                  </dl>
                </div>
              ) : (
                <form onSubmit={(event) => recordAcknowledgement("management", event)} className="mt-4 space-y-3">
                  <p className="text-xs leading-5 text-surface-500">Confirm that management has reviewed the handover record.</p>
                  <label className="block">
                    <span className="mb-1 block text-xs font-medium text-surface-700">Notes (optional)</span>
                    <textarea
                      rows={2}
                      value={managementNotes}
                      onChange={(event) => setManagementNotes(event.target.value)}
                      className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
                    />
                  </label>
                  <button
                    type="submit"
                    disabled={ackSaving === "management"}
                    className="min-h-10 rounded-lg border border-primary-800 px-3 text-xs font-semibold text-primary-900 disabled:opacity-50"
                  >
                    {ackSaving === "management" ? "Recording..." : "Acknowledge for management"}
                  </button>
                </form>
              )}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
