import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  CheckCircle,
  ChevronDown,
  Clock,
  FileText,
  Plus,
  Search,
  Upload,
  XCircle,
} from "lucide-react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import apiClient from "../../api/client";
import { Badge } from "../../components/common/Badge";
import { Button } from "../../components/common/Button";
import { Card } from "../../components/common/Card";
import { Input } from "../../components/common/Input";
import { useOrganization } from "../../contexts/OrganizationContext";
import {
  getAllRecords,
  getApiErrorMessage,
  getResponseData,
  getStatusLabel,
} from "../../utils/propertyData";
import { formatCurrency, formatDate, formatDateTime } from "../../utils/formatters";

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const TENANCY_STATUSES = [
  ["DRAFT", "Draft"],
  ["PENDING_APPROVAL", "Pending Approval"],
  ["PENDING_ACTIVATION", "Pending Activation"],
  ["ACTIVE", "Active"],
  ["EXPIRED", "Expired"],
  ["TERMINATED", "Terminated"],
  ["CANCELLED", "Cancelled"],
];

const TENANCY_TYPES = [
  ["RESIDENTIAL", "Residential"],
  ["COMMERCIAL", "Commercial"],
  ["OTHER", "Other"],
];

const PAYMENT_FREQUENCIES = [
  ["DAILY", "Daily"],
  ["WEEKLY", "Weekly"],
  ["MONTHLY", "Monthly"],
  ["QUARTERLY", "Quarterly"],
  ["HALF_YEARLY", "Half-yearly"],
  ["YEARLY", "Yearly"],
  ["CUSTOM", "Custom"],
];

const DOCUMENT_TYPES = [
  ["SIGNED_AGREEMENT", "Signed agreement"],
  ["ID_DOCUMENT", "Identity document"],
  ["INSPECTION_REPORT", "Inspection report"],
  ["HANDOVER_DOCUMENT", "Handover document"],
  ["OTHER", "Other"],
];

const initialForm = {
  property: "",
  property_unit: "",
  tenant: "",
  agreement_reference: "",
  tenancy_type: "RESIDENTIAL",
  start_date: "",
  end_date: "",
  rent_amount: "",
  currency: "GHS",
  payment_frequency: "MONTHLY",
  payment_due_day: "1",
  security_deposit: "0",
  notes: "",
};

// ---------------------------------------------------------------------------
// Local helpers
// ---------------------------------------------------------------------------

function statusVariant(status) {
  if (status === "ACTIVE") return "success";
  if (status === "PENDING_APPROVAL" || status === "PENDING_ACTIVATION") return "warning";
  if (status === "DRAFT") return "info";
  if (status === "EXPIRED" || status === "TERMINATED" || status === "CANCELLED") return "default";
  return "default";
}

function StatusBadge({ value }) {
  return <Badge variant={statusVariant(value)}>{getStatusLabel(value)}</Badge>;
}

function PageHeader({ eyebrow = "Leases", title, description, action }) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-700">
          {eyebrow}
        </p>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-surface-950">{title}</h1>
        {description && <p className="mt-1 text-sm text-surface-500">{description}</p>}
      </div>
      {action}
    </div>
  );
}

function Alert({ children }) {
  if (!children) return null;
  return (
    <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
      {children}
    </div>
  );
}

function FormAlert({ children }) {
  if (!children) return null;
  return (
    <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
      {children}
    </div>
  );
}

function LoadingPanel({ children = "Loading…" }) {
  return (
    <div className="rounded-xl border border-surface-200 bg-white px-6 py-14 text-center text-sm text-surface-500">
      {children}
    </div>
  );
}

function SelectField({ label, value, onChange, options, required, placeholder, disabled }) {
  return (
    <label className="block space-y-1">
      <span className="block text-xs font-medium text-surface-700">
        {label} {required && <span className="text-rose-500">*</span>}
      </span>
      <div className="relative">
        <select
          value={value}
          onChange={onChange}
          required={required}
          disabled={disabled}
          className="w-full appearance-none rounded-lg border border-surface-300 bg-white px-3 py-2 pr-9 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100 disabled:bg-surface-50 disabled:text-surface-400"
        >
          {placeholder !== undefined && <option value="">{placeholder}</option>}
          {options.map(([v, l]) => (
            <option key={v} value={v}>{l}</option>
          ))}
        </select>
        <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
      </div>
    </label>
  );
}

function tenancySummary(tenancy) {
  const parts = [tenancy.property_name];
  if (tenancy.property_unit_name) parts.push(tenancy.property_unit_name);
  return parts.join(" · ");
}

// ---------------------------------------------------------------------------
// TenanciesPage — list
// ---------------------------------------------------------------------------

export function TenanciesPage() {
  const { activeOrg } = useOrganization();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [tenancies, setTenancies] = useState([]);
  const [search, setSearch] = useState("");
  const statusFilter = searchParams.get("status") || "";
  const endsAfter = searchParams.get("ends_after") || "";
  const endsBefore = searchParams.get("ends_before") || "";
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadTenancies() {
    setLoading(true);
    setError("");
    try {
      const endpoint = statusFilter
        ? `/tenancies/?status=${encodeURIComponent(statusFilter)}`
        : "/tenancies/";
      setTenancies(await getAllRecords(endpoint));
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load tenancies."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadTenancies();
  }, [activeOrg?.id, statusFilter]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return tenancies.filter((t) => {
      const matchesSearch =
        !q ||
        [
          t.agreement_reference,
          t.tenant_name,
          t.tenant_reference,
          t.property_name,
          t.property_reference,
          t.property_unit_name,
        ].some((v) => v?.toLowerCase().includes(q));
      const matchesEndDate =
        (!endsAfter || (t.end_date && t.end_date >= endsAfter)) &&
        (!endsBefore || (t.end_date && t.end_date <= endsBefore));
      return matchesSearch && matchesEndDate;
    });
  }, [tenancies, search, endsAfter, endsBefore]);

  function updateFilter(name, value) {
    const nextParams = new URLSearchParams(searchParams);
    if (value) nextParams.set(name, value);
    else nextParams.delete(name);
    setSearchParams(nextParams, { replace: true });
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tenancies"
        description="Manage lease agreements, rent terms, and the full tenancy lifecycle."
        action={
          <Link to="/tenancies/new">
            <Button><Plus className="h-4 w-4" /> New tenancy</Button>
          </Link>
        }
      />

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Input
          label="Search tenancies"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Agreement ref, tenant, property…"
          icon={Search}
        />
        <SelectField
          label="Status"
          value={statusFilter}
          onChange={(e) => updateFilter("status", e.target.value)}
          placeholder="All statuses"
          options={TENANCY_STATUSES}
        />
        <label className="block space-y-1">
          <span className="block text-xs font-medium text-surface-700">Ending on or after</span>
          <input
            type="date"
            value={endsAfter}
            onChange={(e) => updateFilter("ends_after", e.target.value)}
            className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
          />
        </label>
        <label className="block space-y-1">
          <span className="block text-xs font-medium text-surface-700">Ending on or before</span>
          <input
            type="date"
            value={endsBefore}
            onChange={(e) => updateFilter("ends_before", e.target.value)}
            className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
          />
        </label>
      </div>

      <Alert>{error}</Alert>

      {loading ? (
        <LoadingPanel>Loading tenancies…</LoadingPanel>
      ) : filtered.length === 0 ? (
        <Card>
          <div className="flex flex-col items-center py-10 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary-50 text-primary-700">
              <FileText className="h-5 w-5" />
            </div>
            <h2 className="mt-4 text-sm font-semibold text-surface-900">
              {tenancies.length ? "No tenancies match your search" : "No tenancies yet"}
            </h2>
            <p className="mt-1 max-w-md text-sm text-surface-500">
              {tenancies.length
                ? "Try adjusting the search or status filter."
                : "Create the first tenancy record to start tracking lease agreements."}
            </p>
            {!tenancies.length && (
              <div className="mt-5">
                <Button onClick={() => navigate("/tenancies/new")}>
                  <Plus className="h-4 w-4" /> New tenancy
                </Button>
              </div>
            )}
          </div>
        </Card>
      ) : (
        <div className="overflow-hidden rounded-xl border border-surface-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-surface-200 text-left text-sm">
              <thead className="bg-surface-50 text-xs font-semibold uppercase tracking-wide text-surface-500">
                <tr>
                  <th className="px-5 py-3">Agreement</th>
                  <th className="px-5 py-3">Tenant</th>
                  <th className="px-5 py-3">Property</th>
                  <th className="px-5 py-3">Rent</th>
                  <th className="px-5 py-3">Period</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3"><span className="sr-only">Action</span></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100">
                {filtered.map((t) => (
                  <tr key={t.id} className="hover:bg-surface-50">
                    <td className="px-5 py-4">
                      <p className="font-medium text-surface-900">{t.agreement_reference}</p>
                      <p className="mt-0.5 text-xs text-surface-500">{getStatusLabel(t.tenancy_type)}</p>
                    </td>
                    <td className="px-5 py-4">
                      <p className="text-surface-900">{t.tenant_name}</p>
                      <p className="mt-0.5 text-xs text-surface-500">{t.tenant_reference}</p>
                    </td>
                    <td className="px-5 py-4 text-surface-600">
                      <p>{t.property_name}</p>
                      {t.property_unit_name && (
                        <p className="mt-0.5 text-xs">{t.property_unit_name}</p>
                      )}
                    </td>
                    <td className="px-5 py-4 font-medium text-surface-900">
                      {formatCurrency(t.rent_amount, t.currency)}
                      <p className="mt-0.5 text-xs font-normal text-surface-500">
                        {getStatusLabel(t.payment_frequency)}
                      </p>
                    </td>
                    <td className="px-5 py-4 text-surface-600">
                      <p>{formatDate(t.start_date)}</p>
                      <p className="mt-0.5 text-xs">{t.end_date ? formatDate(t.end_date) : "Open-ended"}</p>
                    </td>
                    <td className="px-5 py-4"><StatusBadge value={t.status} /></td>
                    <td className="px-5 py-4 text-right">
                      <Link
                        to={`/tenancies/${t.id}`}
                        className="text-xs font-semibold text-primary-800 hover:underline"
                      >
                        View
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="border-t border-surface-100 px-5 py-3 text-right text-xs text-surface-500">
            Showing {filtered.length} of {tenancies.length} tenancies
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// TenancyFormPage — create / edit
// ---------------------------------------------------------------------------

export function TenancyFormPage() {
  const { tenancyId } = useParams();
  const navigate = useNavigate();
  const { activeOrg } = useOrganization();
  const isEditing = Boolean(tenancyId);

  const [form, setForm] = useState(initialForm);
  const [properties, setProperties] = useState([]);
  const [units, setUnits] = useState([]);
  const [tenants, setTenants] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  // Available units for the currently selected property
  const availableUnits = units.filter((u) => u.property === form.property);

  useEffect(() => {
    let active = true;
    async function loadFormData() {
      setLoading(true);
      setError("");
      try {
        const [propertyRecords, unitRecords, tenantRecords, tenancyResponse] = await Promise.all([
          getAllRecords("/properties/"),
          getAllRecords("/units/"),
          getAllRecords("/tenants/"),
          isEditing ? apiClient.get(`/tenancies/${tenancyId}/`) : Promise.resolve(null),
        ]);
        if (!active) return;
        setProperties(propertyRecords);
        setUnits(unitRecords);
        setTenants(tenantRecords);
        if (tenancyResponse) {
          const t = getResponseData(tenancyResponse);
          setForm({
            property: t.property || "",
            property_unit: t.property_unit || "",
            tenant: t.tenant || "",
            agreement_reference: t.agreement_reference || "",
            tenancy_type: t.tenancy_type || "RESIDENTIAL",
            start_date: t.start_date || "",
            end_date: t.end_date || "",
            rent_amount: t.rent_amount || "",
            currency: t.currency || "GHS",
            payment_frequency: t.payment_frequency || "MONTHLY",
            payment_due_day: String(t.payment_due_day ?? 1),
            security_deposit: t.security_deposit || "0",
            notes: t.notes || "",
          });
        }
      } catch (err) {
        if (active) setError(getApiErrorMessage(err, "Unable to load tenancy form."));
      } finally {
        if (active) setLoading(false);
      }
    }
    loadFormData();
    return () => { active = false; };
  }, [activeOrg?.id, isEditing, tenancyId]);

  function set(field, value) {
    setForm((prev) => ({
      ...prev,
      [field]: value,
      // Clear unit when property changes
      ...(field === "property" ? { property_unit: "" } : {}),
    }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    const payload = {
      property: form.property,
      property_unit: form.property_unit || null,
      tenant: form.tenant,
      agreement_reference: form.agreement_reference,
      tenancy_type: form.tenancy_type,
      start_date: form.start_date,
      end_date: form.end_date || null,
      rent_amount: form.rent_amount,
      currency: form.currency,
      payment_frequency: form.payment_frequency,
      payment_due_day: Number(form.payment_due_day),
      security_deposit: form.security_deposit || "0",
      notes: form.notes,
    };
    try {
      const response = isEditing
        ? await apiClient.patch(`/tenancies/${tenancyId}/`, payload)
        : await apiClient.post("/tenancies/", payload);
      const tenancy = getResponseData(response);
      navigate(`/tenancies/${tenancy.id}`, { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to save tenancy."));
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <LoadingPanel>Loading tenancy form…</LoadingPanel>;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link
        to={isEditing ? `/tenancies/${tenancyId}` : "/tenancies"}
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft className="h-4 w-4" />
        {isEditing ? "Back to tenancy" : "All tenancies"}
      </Link>

      <PageHeader
        title={isEditing ? "Edit tenancy" : "New tenancy"}
        description="A tenancy in Draft status is safe to create before all terms are confirmed."
      />

      <FormAlert>{error}</FormAlert>

      <form onSubmit={handleSubmit} className="space-y-5">
        {/* Parties */}
        <Card title="Parties" subtitle="The tenant and the property or unit being leased.">
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField
              label="Tenant"
              required
              value={form.tenant}
              onChange={(e) => set("tenant", e.target.value)}
              placeholder="Select a tenant"
              options={tenants.map((t) => [
                t.id,
                `${t.first_name} ${t.last_name} (${t.tenant_reference})`,
              ])}
            />
            <SelectField
              label="Property"
              required
              value={form.property}
              onChange={(e) => set("property", e.target.value)}
              placeholder="Select a property"
              options={properties.map((p) => [
                p.id,
                `${p.property_name} (${p.property_reference})`,
              ])}
            />
            <SelectField
              label="Unit (optional)"
              value={form.property_unit}
              onChange={(e) => set("property_unit", e.target.value)}
              placeholder={form.property ? "Whole property" : "Select a property first"}
              disabled={!form.property}
              options={availableUnits.map((u) => [
                u.id,
                `${u.unit_name} (${u.unit_reference})`,
              ])}
            />
            <Input
              label="Agreement reference"
              required
              value={form.agreement_reference}
              onChange={(e) => set("agreement_reference", e.target.value)}
              placeholder="e.g. LEASE-2026-001"
            />
          </div>
        </Card>

        {/* Terms */}
        <Card title="Lease terms" subtitle="Dates, rent amount, and payment schedule.">
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField
              label="Tenancy type"
              value={form.tenancy_type}
              onChange={(e) => set("tenancy_type", e.target.value)}
              options={TENANCY_TYPES}
            />
            <SelectField
              label="Payment frequency"
              value={form.payment_frequency}
              onChange={(e) => set("payment_frequency", e.target.value)}
              options={PAYMENT_FREQUENCIES}
            />
            <Input
              label="Start date"
              type="date"
              required
              value={form.start_date}
              onChange={(e) => set("start_date", e.target.value)}
            />
            <Input
              label="End date (leave blank for open-ended)"
              type="date"
              value={form.end_date}
              onChange={(e) => set("end_date", e.target.value)}
            />
            <Input
              label="Rent amount"
              required
              type="number"
              min="0"
              step="0.01"
              value={form.rent_amount}
              onChange={(e) => set("rent_amount", e.target.value)}
              placeholder="e.g. 2500.00"
            />
            <Input
              label="Currency"
              value={form.currency}
              onChange={(e) => set("currency", e.target.value)}
              placeholder="GHS"
            />
            <Input
              label="Payment due day (1–31)"
              type="number"
              min="1"
              max="31"
              value={form.payment_due_day}
              onChange={(e) => set("payment_due_day", e.target.value)}
            />
            <Input
              label="Security deposit"
              type="number"
              min="0"
              step="0.01"
              value={form.security_deposit}
              onChange={(e) => set("security_deposit", e.target.value)}
            />
          </div>
        </Card>

        {/* Notes */}
        <Card title="Notes" subtitle="Internal notes — not visible to the tenant.">
          <label className="block space-y-1">
            <span className="sr-only">Notes</span>
            <textarea
              rows={4}
              value={form.notes}
              onChange={(e) => set("notes", e.target.value)}
              placeholder="Any internal comments about this tenancy…"
              className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
            />
          </label>
        </Card>

        <div className="flex justify-end gap-3">
          <Link to={isEditing ? `/tenancies/${tenancyId}` : "/tenancies"}>
            <Button variant="secondary">Cancel</Button>
          </Link>
          <Button type="submit" loading={saving}>
            {isEditing ? "Save changes" : "Create tenancy"}
          </Button>
        </div>
      </form>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Lifecycle action buttons (submit / approve / activate / terminate / cancel)
// ---------------------------------------------------------------------------

function LifecycleActions({ tenancy, onRefresh }) {
  const [busy, setBusy] = useState(false);
  const [reason, setReason] = useState("");
  const [terminationDate, setTerminationDate] = useState("");
  const [showTerminate, setShowTerminate] = useState(false);
  const [showCancel, setShowCancel] = useState(false);
  const [actionError, setActionError] = useState("");

  const transitions = tenancy.available_transitions || [];
  if (!transitions.length) return null;

  async function runAction(url, body = {}) {
    setBusy(true);
    setActionError("");
    try {
      await apiClient.post(url, body);
      onRefresh();
    } catch (err) {
      setActionError(getApiErrorMessage(err, "Unable to perform this action."));
    } finally {
      setBusy(false);
    }
  }

  const hasAction = (name) => transitions.some((t) => t.action === name);

  return (
    <Card title="Lifecycle actions" subtitle="Advance or close out this tenancy.">
      <div className="space-y-4">
        <FormAlert>{actionError}</FormAlert>

        <div className="flex flex-wrap gap-2">
          {hasAction("submit") && (
            <Button
              loading={busy}
              onClick={() => runAction(`/tenancies/${tenancy.id}/submit/`)}
            >
              <CheckCircle className="h-4 w-4" /> Submit for approval
            </Button>
          )}
          {hasAction("approve") && (
            <Button
              loading={busy}
              onClick={() => runAction(`/tenancies/${tenancy.id}/approve/`)}
            >
              <CheckCircle className="h-4 w-4" /> Approve
            </Button>
          )}
          {hasAction("activate") && (
            <Button
              loading={busy}
              onClick={() => runAction(`/tenancies/${tenancy.id}/activate/`)}
            >
              <CheckCircle className="h-4 w-4" /> Activate
            </Button>
          )}
          {hasAction("mark-expired") && (
            <Button
              variant="secondary"
              loading={busy}
              onClick={() => runAction(`/tenancies/${tenancy.id}/mark-expired/`)}
            >
              Mark as expired
            </Button>
          )}
          {hasAction("terminate") && !showTerminate && (
            <Button
              variant="danger"
              onClick={() => { setShowTerminate(true); setShowCancel(false); }}
            >
              <XCircle className="h-4 w-4" /> Terminate
            </Button>
          )}
          {hasAction("cancel") && !showCancel && (
            <Button
              variant="secondary"
              onClick={() => { setShowCancel(true); setShowTerminate(false); }}
            >
              <XCircle className="h-4 w-4" /> Cancel
            </Button>
          )}
        </div>

        {/* Terminate form */}
        {showTerminate && (
          <form
            className="rounded-lg bg-rose-50 p-4 space-y-3 border border-rose-200"
            onSubmit={(e) => {
              e.preventDefault();
              runAction(`/tenancies/${tenancy.id}/terminate/`, {
                reason,
                termination_date: terminationDate || undefined,
              }).then(() => { setShowTerminate(false); setReason(""); setTerminationDate(""); });
            }}
          >
            <p className="text-sm font-semibold text-rose-800">Terminate tenancy</p>
            <div className="grid gap-3 sm:grid-cols-2">
              <Input
                label="Termination date (defaults to today)"
                type="date"
                value={terminationDate}
                onChange={(e) => setTerminationDate(e.target.value)}
              />
              <label className="block space-y-1">
                <span className="block text-xs font-medium text-surface-700">
                  Reason <span className="text-rose-500">*</span>
                </span>
                <textarea
                  required
                  rows={2}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="State why the tenancy is being terminated…"
                  className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
                />
              </label>
            </div>
            <div className="flex gap-2 justify-end">
              <Button variant="secondary" onClick={() => setShowTerminate(false)}>Cancel</Button>
              <Button type="submit" variant="danger" loading={busy}>Confirm termination</Button>
            </div>
          </form>
        )}

        {/* Cancel form */}
        {showCancel && (
          <form
            className="rounded-lg bg-surface-50 p-4 space-y-3 border border-surface-200"
            onSubmit={(e) => {
              e.preventDefault();
              runAction(`/tenancies/${tenancy.id}/cancel/`, {
                reason,
                termination_date: terminationDate || undefined,
              }).then(() => { setShowCancel(false); setReason(""); setTerminationDate(""); });
            }}
          >
            <p className="text-sm font-semibold text-surface-900">Cancel tenancy</p>
            <div className="grid gap-3 sm:grid-cols-2">
              <Input
                label="Cancellation date (defaults to today)"
                type="date"
                value={terminationDate}
                onChange={(e) => setTerminationDate(e.target.value)}
              />
              <label className="block space-y-1">
                <span className="block text-xs font-medium text-surface-700">
                  Reason <span className="text-rose-500">*</span>
                </span>
                <textarea
                  required
                  rows={2}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="State why the tenancy is being cancelled…"
                  className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
                />
              </label>
            </div>
            <div className="flex gap-2 justify-end">
              <Button variant="secondary" onClick={() => setShowCancel(false)}>Back</Button>
              <Button type="submit" loading={busy}>Confirm cancellation</Button>
            </div>
          </form>
        )}
      </div>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Event timeline panel
// ---------------------------------------------------------------------------

function EventTimeline({ tenancyId }) {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const records = await getAllRecords(`/tenancies/${tenancyId}/events/`);
        if (active) setEvents(records);
      } catch (err) {
        if (active) setError(getApiErrorMessage(err, "Unable to load event history."));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => { active = false; };
  }, [tenancyId]);

  function eventIcon(type) {
    if (type === "ACTIVATED" || type === "APPROVED") return "success";
    if (type === "TERMINATED" || type === "CANCELLED" || type === "EXPIRED") return "danger";
    if (type === "SUBMITTED_FOR_APPROVAL") return "warning";
    return "info";
  }

  function eventBadgeVariant(type) {
    if (type === "ACTIVATED") return "success";
    if (type === "TERMINATED" || type === "CANCELLED" || type === "EXPIRED") return "danger";
    if (type === "SUBMITTED_FOR_APPROVAL" || type === "APPROVED") return "warning";
    return "default";
  }

  return (
    <Card title="Event history" subtitle="Immutable audit log of every lifecycle and term change.">
      <Alert>{error}</Alert>
      {loading ? (
        <p className="text-sm text-surface-500">Loading event history…</p>
      ) : events.length === 0 ? (
        <p className="text-sm text-surface-500">No events recorded for this tenancy yet.</p>
      ) : (
        <ol className="space-y-0">
          {events.map((ev, idx) => (
            <li key={ev.id} className="relative flex gap-4">
              {/* Vertical connector line */}
              {idx < events.length - 1 && (
                <span
                  className="absolute left-[11px] top-6 h-full w-0.5 bg-surface-200"
                  aria-hidden="true"
                />
              )}
              {/* Dot */}
              <span className={`relative mt-1 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border-2 ${
                eventIcon(ev.event_type) === "success"
                  ? "border-emerald-400 bg-emerald-50"
                  : eventIcon(ev.event_type) === "danger"
                    ? "border-rose-400 bg-rose-50"
                    : eventIcon(ev.event_type) === "warning"
                      ? "border-amber-400 bg-amber-50"
                      : "border-sky-300 bg-sky-50"
              }`}>
                <span className={`h-2 w-2 rounded-full ${
                  eventIcon(ev.event_type) === "success" ? "bg-emerald-500"
                  : eventIcon(ev.event_type) === "danger" ? "bg-rose-500"
                  : eventIcon(ev.event_type) === "warning" ? "bg-amber-500"
                  : "bg-sky-400"
                }`} />
              </span>
              {/* Content */}
              <div className="pb-5 flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant={eventBadgeVariant(ev.event_type)}>
                    {ev.event_type_display}
                  </Badge>
                  <span className="text-xs text-surface-500 flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {formatDateTime(ev.created_at)}
                  </span>
                  {ev.actor_email && (
                    <span className="text-xs text-surface-500">by {ev.actor_email}</span>
                  )}
                </div>
                {ev.description && (
                  <p className="mt-1 text-sm text-surface-700">{ev.description}</p>
                )}
                {ev.changes && Object.keys(ev.changes).length > 0 && (
                  <div className="mt-2 space-y-1">
                    {Object.entries(ev.changes).map(([field, change]) => (
                      <p key={field} className="text-xs text-surface-500">
                        <span className="font-medium text-surface-700">{getStatusLabel(field)}:</span>{" "}
                        <span className="line-through text-rose-600">{change.from ?? "—"}</span>
                        {" → "}
                        <span className="text-emerald-700">{change.to ?? "—"}</span>
                      </p>
                    ))}
                  </div>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Documents panel
// ---------------------------------------------------------------------------

function DocumentsPanel({ tenancyId }) {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState("");
  const [docType, setDocType] = useState("SIGNED_AGREEMENT");
  const [description, setDescription] = useState("");
  const fileRef = useRef(null);

  async function loadDocuments() {
    setLoading(true);
    setError("");
    try {
      setDocuments(await getAllRecords(`/tenancy-documents/?tenancy=${tenancyId}`));
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load tenancy documents."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDocuments();
  }, [tenancyId]);

  function resetForm() {
    setShowForm(false);
    setDocType("SIGNED_AGREEMENT");
    setDescription("");
    if (fileRef.current) fileRef.current.value = "";
  }

  async function handleUpload(e) {
    e.preventDefault();
    const file = fileRef.current?.files?.[0];
    if (!file) {
      setError("Please select a file to upload.");
      return;
    }
    setUploading(true);
    setError("");
    const fd = new FormData();
    fd.append("tenancy", tenancyId);
    fd.append("document_type", docType);
    fd.append("description", description);
    fd.append("file", file);
    try {
      await apiClient.post("/tenancy-documents/", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      resetForm();
      await loadDocuments();
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to upload document."));
    } finally {
      setUploading(false);
    }
  }

  async function downloadDocument(doc) {
    try {
      const blob = await apiClient.get(
        `/tenancy-documents/${doc.id}/download/`,
        { responseType: "blob" }
      );
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = doc.original_filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to download document."));
    }
  }

  async function deleteDocument(doc) {
    if (!window.confirm(`Remove "${doc.original_filename}" from this tenancy?`)) return;
    setError("");
    try {
      await apiClient.delete(`/tenancy-documents/${doc.id}/`);
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id));
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to remove document."));
    }
  }

  return (
    <Card
      title="Documents"
      subtitle="Signed agreements, identity documents, inspection reports, and handover records."
      headerAction={
        <Button
          size="sm"
          variant={showForm ? "secondary" : "primary"}
          onClick={() => (showForm ? resetForm() : setShowForm(true))}
        >
          <Upload className="h-4 w-4" />
          {showForm ? "Cancel" : "Upload"}
        </Button>
      }
    >
      <div className="space-y-4">
        <Alert>{error}</Alert>

        {showForm && (
          <form
            onSubmit={handleUpload}
            className="rounded-lg bg-surface-50 p-4 space-y-4 border border-surface-200"
          >
            <p className="text-sm font-semibold text-surface-900">Upload document</p>
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField
                label="Document type"
                required
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
                options={DOCUMENT_TYPES}
              />
              <Input
                label="Description (optional)"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Brief description of this document"
              />
              <div className="sm:col-span-2">
                <label className="block space-y-1">
                  <span className="block text-xs font-medium text-surface-700">
                    File <span className="text-rose-500">*</span>
                  </span>
                  <input
                    ref={fileRef}
                    type="file"
                    required
                    accept=".pdf,.jpg,.jpeg,.png,.webp"
                    className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-700 outline-none focus:border-primary-600 file:mr-3 file:rounded file:border-0 file:bg-primary-50 file:px-3 file:py-1 file:text-xs file:font-medium file:text-primary-800"
                  />
                  <p className="text-[11px] text-surface-500">
                    PDF, JPEG, PNG or WebP · max 10 MB
                  </p>
                </label>
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={resetForm}>Cancel</Button>
              <Button type="submit" loading={uploading}>Upload document</Button>
            </div>
          </form>
        )}

        {loading ? (
          <p className="text-sm text-surface-500">Loading documents…</p>
        ) : documents.length === 0 ? (
          <p className="text-sm text-surface-500">
            No documents attached to this tenancy yet.
          </p>
        ) : (
          <div className="divide-y divide-surface-100">
            {documents.map((doc) => (
              <div
                key={doc.id}
                className="flex flex-col gap-3 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="truncate font-medium text-surface-900">{doc.original_filename}</p>
                    <Badge variant="default">{doc.document_type_display}</Badge>
                  </div>
                  {doc.description && (
                    <p className="mt-0.5 text-sm text-surface-500">{doc.description}</p>
                  )}
                  <p className="mt-0.5 text-xs text-surface-400">
                    {formatDateTime(doc.created_at)}
                    {doc.uploaded_by_email ? ` · ${doc.uploaded_by_email}` : ""}
                  </p>
                </div>
                <div className="flex shrink-0 gap-3">
                  <button
                    type="button"
                    onClick={() => downloadDocument(doc)}
                    className="text-xs font-semibold text-primary-800 hover:underline"
                  >
                    Download
                  </button>
                  <button
                    type="button"
                    onClick={() => deleteDocument(doc)}
                    className="text-xs font-semibold text-rose-700 hover:underline"
                  >
                    Remove
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// TenancyDetailPage
// ---------------------------------------------------------------------------

export function TenancyDetailPage() {
  const { tenancyId } = useParams();
  const navigate = useNavigate();
  const { activeOrg } = useOrganization();
  const [tenancy, setTenancy] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");

  async function loadTenancy() {
    setLoading(true);
    setError("");
    try {
      const response = await apiClient.get(`/tenancies/${tenancyId}/`);
      setTenancy(getResponseData(response));
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load tenancy details."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadTenancy();
  }, [activeOrg?.id, tenancyId]);

  async function deleteTenancy() {
    if (!window.confirm("Delete this tenancy record? This cannot be undone.")) return;
    setActionError("");
    try {
      await apiClient.delete(`/tenancies/${tenancyId}/`);
      navigate("/tenancies", { replace: true });
    } catch (err) {
      setActionError(getApiErrorMessage(err, "Unable to delete this tenancy."));
    }
  }

  if (loading) return <LoadingPanel>Loading tenancy details…</LoadingPanel>;
  if (error) {
    return (
      <div className="space-y-4">
        <Alert>{error}</Alert>
        <Button variant="secondary" onClick={loadTenancy}>Try again</Button>
      </div>
    );
  }
  if (!tenancy) return <Alert>Tenancy could not be found.</Alert>;

  const isTerminal = ["EXPIRED", "TERMINATED", "CANCELLED"].includes(tenancy.status);

  return (
    <div className="space-y-6">
      {/* Back link */}
      <Link
        to="/tenancies"
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft className="h-4 w-4" /> All tenancies
      </Link>

      {/* Hero banner */}
      <div className="rounded-2xl bg-primary-950 px-6 py-7 text-white sm:px-8">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-200">
              {tenancy.agreement_reference} · {getStatusLabel(tenancy.tenancy_type)}
            </p>
            <h1 className="mt-2 text-2xl font-bold tracking-tight">
              {tenancySummary(tenancy)}
            </h1>
            <p className="mt-2 text-sm text-primary-100">
              {tenancy.tenant_name}
              {tenancy.tenant_reference ? ` · ${tenancy.tenant_reference}` : ""}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge value={tenancy.status} />
            {!isTerminal && (
              <Link to={`/tenancies/${tenancy.id}/edit`}>
                <Button variant="accent">Edit</Button>
              </Link>
            )}
            {tenancy.status === "DRAFT" && (
              <Button variant="secondary" onClick={deleteTenancy}>Delete</Button>
            )}
          </div>
        </div>
      </div>

      <Alert>{actionError}</Alert>

      {/* Stats row */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Rent", formatCurrency(tenancy.rent_amount, tenancy.currency)],
          ["Frequency", getStatusLabel(tenancy.payment_frequency)],
          ["Security deposit", formatCurrency(tenancy.security_deposit, tenancy.currency)],
          ["Due day", tenancy.payment_due_day ? `Day ${tenancy.payment_due_day}` : "—"],
        ].map(([label, value]) => (
          <Card key={label} className="p-5">
            <p className="text-xs font-medium text-surface-500">{label}</p>
            <p className="mt-2 text-lg font-semibold text-surface-950">{value}</p>
          </Card>
        ))}
      </div>

      {/* Lease details */}
      <Card title="Lease details" subtitle="Agreement terms for this tenancy.">
        <dl className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[
            ["Property", tenancy.property_name || "—"],
            ["Unit", tenancy.property_unit_name || "Whole property"],
            ["Start date", formatDate(tenancy.start_date)],
            ["End date", tenancy.end_date ? formatDate(tenancy.end_date) : "Open-ended"],
            ["Currency", tenancy.currency],
            ["Created by", tenancy.created_by_email || "—"],
            ...(isTerminal
              ? [
                  ["Termination date", formatDate(tenancy.termination_date)],
                  ["Termination reason", tenancy.termination_reason || "—"],
                ]
              : []),
          ].map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs font-medium text-surface-500">{label}</dt>
              <dd className="mt-1 break-words text-sm font-medium text-surface-900">{value}</dd>
            </div>
          ))}
        </dl>
        {tenancy.notes && (
          <div className="mt-5 border-t border-surface-100 pt-5">
            <dt className="text-xs font-medium text-surface-500">Notes</dt>
            <dd className="mt-1 whitespace-pre-wrap text-sm text-surface-700">{tenancy.notes}</dd>
          </div>
        )}
      </Card>

      {/* Lifecycle actions */}
      <LifecycleActions tenancy={tenancy} onRefresh={loadTenancy} />

      {/* Documents */}
      <DocumentsPanel tenancyId={tenancy.id} />

      {/* Event history */}
      <EventTimeline tenancyId={tenancy.id} />
    </div>
  );
}
