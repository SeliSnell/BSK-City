import React, { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  Briefcase,
  Building2,
  CalendarDays,
  Plus,
  Search,
  UserRound,
} from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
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

const ownerTypes = [
  ["INDIVIDUAL", "Individual"],
  ["COMPANY", "Company"],
];
const feeTypes = [
  ["PERCENTAGE", "Percentage"],
  ["FIXED_AMOUNT", "Fixed amount"],
];
const assignmentStatuses = [
  ["PENDING", "Pending"],
  ["ACTIVE", "Active"],
  ["INACTIVE", "Inactive"],
  ["TERMINATED", "Terminated"],
];

const initialOwner = {
  owner_type: "INDIVIDUAL",
  full_name_or_company_name: "",
  email: "",
  phone: "",
  address: "",
  identification_reference: "",
  notes: "",
};

function PageHeader({ eyebrow, title, description, action }) {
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

function FormAlert({ children }) {
  if (!children) return null;
  return (
    <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
      {children}
    </div>
  );
}

function LoadingPanel({ children = "Loading..." }) {
  return (
    <div className="rounded-xl border border-surface-200 bg-white px-6 py-14 text-center text-sm text-surface-500">
      {children}
    </div>
  );
}

function SelectField({ label, value, onChange, options, required, placeholder }) {
  return (
    <label className="block space-y-1">
      <span className="block text-xs font-medium text-surface-700">
        {label} {required && <span className="text-rose-500">*</span>}
      </span>
      <select
        value={value}
        onChange={onChange}
        required={required}
        className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
      >
        {placeholder && <option value="">{placeholder}</option>}
        {options.map(([optionValue, optionLabel]) => (
          <option key={optionValue} value={optionValue}>{optionLabel}</option>
        ))}
      </select>
    </label>
  );
}

function StatusBadge({ value }) {
  const variant = value === "ACTIVE"
    ? "success"
    : value === "PENDING"
      ? "warning"
      : value === "TERMINATED"
        ? "danger"
        : "default";
  return <Badge variant={variant}>{getStatusLabel(value)}</Badge>;
}

function formatTarget(record) {
  const property = record.property_name || record.property_reference || "Property";
  return record.property_unit_name
    ? `${property} · ${record.property_unit_name}`
    : property;
}

export function OwnersPage() {
  const { activeOrg } = useOrganization();
  const [owners, setOwners] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadOwners() {
    setLoading(true);
    setError("");
    try {
      setOwners(await getAllRecords("/owners/"));
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load property owners."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadOwners();
  }, [activeOrg?.id]);

  const filteredOwners = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return owners;
    return owners.filter((owner) =>
      [
        owner.full_name_or_company_name,
        owner.email,
        owner.phone,
        owner.owner_type,
      ].some((value) => value?.toLowerCase().includes(query))
    );
  }, [owners, search]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Ownership"
        title="Property owners"
        description="Manage owner profiles and see how they relate to properties."
        action={
          <Link to="/owners/new">
            <Button><Plus className="h-4 w-4" /> Add owner</Button>
          </Link>
        }
      />
      <div className="max-w-md">
        <Input
          label="Search owners"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Name, email, phone, or owner type"
          icon={Search}
        />
      </div>
      <FormAlert>{error}</FormAlert>
      {loading ? (
        <LoadingPanel>Loading property owners...</LoadingPanel>
      ) : filteredOwners.length === 0 ? (
        <Card>
          <div className="flex flex-col items-center py-8 text-center">
            <UserRound className="h-8 w-8 text-surface-400" />
            <h2 className="mt-3 text-sm font-semibold text-surface-900">
              {owners.length ? "No owners match your search" : "No owners yet"}
            </h2>
            <p className="mt-1 text-sm text-surface-500">
              {owners.length
                ? "Try another name, email address, or phone number."
                : "Add an owner profile to begin recording ownership."}
            </p>
          </div>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filteredOwners.map((owner) => (
            <Link
              key={owner.id}
              to={`/owners/${owner.id}`}
              className="rounded-xl border border-surface-200 bg-white p-5 shadow-sm transition hover:border-primary-200 hover:shadow-md"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary-50 text-primary-800">
                  {owner.owner_type === "COMPANY"
                    ? <Briefcase className="h-5 w-5" />
                    : <UserRound className="h-5 w-5" />}
                </div>
                <Badge variant={owner.owner_type === "COMPANY" ? "info" : "default"}>
                  {getStatusLabel(owner.owner_type)}
                </Badge>
              </div>
              <h2 className="mt-4 font-semibold text-surface-950">
                {owner.full_name_or_company_name}
              </h2>
              <p className="mt-1 text-sm text-surface-500">{owner.email || "No email provided"}</p>
              <p className="mt-1 text-sm text-surface-500">{owner.phone || "No phone provided"}</p>
              <p className="mt-4 text-xs font-semibold text-primary-800">View owner profile</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export function OwnerFormPage() {
  const { ownerId } = useParams();
  const navigate = useNavigate();
  const isEditing = Boolean(ownerId);
  const [form, setForm] = useState(initialOwner);
  const [loading, setLoading] = useState(isEditing);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadOwner() {
      if (!isEditing) {
        setLoading(false);
        return;
      }
      setLoading(true);
      setError("");
      try {
        const owner = getResponseData(await apiClient.get(`/owners/${ownerId}/`));
        if (active) {
          setForm({
            ...initialOwner,
            ...owner,
            address: owner.address || "",
            notes: owner.notes || "",
          });
        }
      } catch (loadError) {
        if (active) setError(getApiErrorMessage(loadError, "Unable to load owner profile."));
      } finally {
        if (active) setLoading(false);
      }
    }
    loadOwner();
    return () => { active = false; };
  }, [isEditing, ownerId]);

  function updateField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const payload = {
        owner_type: form.owner_type,
        full_name_or_company_name: form.full_name_or_company_name,
        email: form.email,
        phone: form.phone,
        address: form.address,
        identification_reference: form.identification_reference,
        notes: form.notes,
      };
      const response = isEditing
        ? await apiClient.patch(`/owners/${ownerId}/`, payload)
        : await apiClient.post("/owners/", payload);
      const owner = getResponseData(response);
      navigate(`/owners/${owner.id}`, { replace: true });
    } catch (saveError) {
      setError(getApiErrorMessage(saveError, "Unable to save owner profile."));
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <LoadingPanel>Loading owner profile...</LoadingPanel>;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link
        to={isEditing ? `/owners/${ownerId}` : "/owners"}
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft className="h-4 w-4" />
        {isEditing ? "Back to owner" : "All owners"}
      </Link>
      <PageHeader
        eyebrow="Ownership"
        title={isEditing ? "Edit owner" : "Add property owner"}
        description="Owner profiles are private to your active organization."
      />
      <FormAlert>{error}</FormAlert>
      <form onSubmit={handleSubmit} className="space-y-5">
        <Card title="Owner profile" subtitle="Add the owner's contact and identification details.">
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField
              label="Owner type"
              required
              value={form.owner_type}
              onChange={(event) => updateField("owner_type", event.target.value)}
              options={ownerTypes}
            />
            <Input
              label="Full name or company name"
              required
              value={form.full_name_or_company_name}
              onChange={(event) => updateField("full_name_or_company_name", event.target.value)}
            />
            <Input
              label="Email"
              type="email"
              value={form.email}
              onChange={(event) => updateField("email", event.target.value)}
            />
            <Input
              label="Phone"
              type="tel"
              value={form.phone}
              onChange={(event) => updateField("phone", event.target.value)}
            />
            <Input
              label="Identification reference"
              value={form.identification_reference || ""}
              onChange={(event) => updateField("identification_reference", event.target.value)}
              helperText="Visible to organization administrators and property managers."
            />
            <Input
              label="Address"
              value={form.address}
              onChange={(event) => updateField("address", event.target.value)}
            />
          </div>
          <label className="mt-4 block space-y-1">
            <span className="block text-xs font-medium text-surface-700">Notes</span>
            <textarea
              rows={4}
              value={form.notes}
              onChange={(event) => updateField("notes", event.target.value)}
              className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
            />
          </label>
        </Card>
        <div className="flex justify-end gap-3">
          <Link to={isEditing ? `/owners/${ownerId}` : "/owners"}>
            <Button variant="secondary">Cancel</Button>
          </Link>
          <Button type="submit" loading={saving}>{isEditing ? "Save changes" : "Create owner"}</Button>
        </div>
      </form>
    </div>
  );
}

function OwnershipForm({ ownerId, properties, units, onCreated }) {
  const [form, setForm] = useState({
    property: "",
    property_unit: "",
    ownership_percentage: "",
    ownership_start_date: "",
    ownership_end_date: "",
    is_primary_owner: false,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const availableUnits = units.filter((unit) => unit.property === form.property);

  function updateField(field, value) {
    setForm((current) => ({
      ...current,
      [field]: value,
      ...(field === "property" ? { property_unit: "" } : {}),
    }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await apiClient.post("/owners/ownerships/", {
        property: form.property,
        property_unit: form.property_unit || null,
        owner: ownerId,
        ownership_percentage: form.ownership_percentage || null,
        ownership_start_date: form.ownership_start_date,
        ownership_end_date: form.ownership_end_date || null,
        is_primary_owner: form.is_primary_owner,
      });
      setForm({
        property: "",
        property_unit: "",
        ownership_percentage: "",
        ownership_start_date: "",
        ownership_end_date: "",
        is_primary_owner: false,
      });
      onCreated();
    } catch (saveError) {
      setError(getApiErrorMessage(saveError, "Unable to assign this owner."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card title="Assign ownership" subtitle="Joint ownership is supported; shares may be left unspecified.">
      <form onSubmit={handleSubmit} className="space-y-4">
        <FormAlert>{error}</FormAlert>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label="Property"
            required
            value={form.property}
            onChange={(event) => updateField("property", event.target.value)}
            placeholder="Select a property"
            options={properties.map((property) => [
              property.id,
              `${property.property_name} (${property.property_reference})`,
            ])}
          />
          <SelectField
            label="Unit (optional)"
            value={form.property_unit}
            onChange={(event) => updateField("property_unit", event.target.value)}
            placeholder="Whole property"
            options={availableUnits.map((unit) => [
              unit.id,
              `${unit.unit_name} (${unit.unit_reference})`,
            ])}
          />
          <Input
            label="Ownership percentage (optional)"
            type="number"
            min="0"
            max="100"
            step="0.01"
            value={form.ownership_percentage}
            onChange={(event) => updateField("ownership_percentage", event.target.value)}
          />
          <Input
            label="Ownership start date"
            type="date"
            required
            value={form.ownership_start_date}
            onChange={(event) => updateField("ownership_start_date", event.target.value)}
          />
          <Input
            label="Ownership end date (optional)"
            type="date"
            value={form.ownership_end_date}
            onChange={(event) => updateField("ownership_end_date", event.target.value)}
          />
          <label className="flex items-center gap-2 self-end pb-2 text-sm text-surface-700">
            <input
              type="checkbox"
              checked={form.is_primary_owner}
              onChange={(event) => updateField("is_primary_owner", event.target.checked)}
              className="h-4 w-4 rounded border-surface-300 text-primary-700 focus:ring-primary-600"
            />
            Primary owner
          </label>
        </div>
        <div className="flex justify-end">
          <Button type="submit" loading={saving} disabled={!properties.length}>
            Assign owner
          </Button>
        </div>
      </form>
    </Card>
  );
}

export function OwnerDetailPage() {
  const { ownerId } = useParams();
  const navigate = useNavigate();
  const { activeOrg } = useOrganization();
  const [owner, setOwner] = useState(null);
  const [ownerships, setOwnerships] = useState([]);
  const [properties, setProperties] = useState([]);
  const [units, setUnits] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");

  async function loadOwner() {
    setLoading(true);
    setError("");
    try {
      const [ownerResponse, ownershipRecords, propertyRecords, unitRecords] = await Promise.all([
        apiClient.get(`/owners/${ownerId}/`),
        getAllRecords(`/owners/ownerships/?owner=${ownerId}`),
        getAllRecords("/properties/"),
        getAllRecords("/units/"),
      ]);
      setOwner(getResponseData(ownerResponse));
      setOwnerships(ownershipRecords);
      setProperties(propertyRecords);
      setUnits(unitRecords);
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load owner details."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadOwner();
  }, [ownerId, activeOrg?.id]);

  async function deleteOwner() {
    if (!window.confirm("Delete this owner profile? This action is recorded as a soft delete.")) return;
    setActionError("");
    try {
      await apiClient.delete(`/owners/${ownerId}/`);
      navigate("/owners", { replace: true });
    } catch (deleteError) {
      setActionError(getApiErrorMessage(deleteError, "Unable to delete owner profile."));
    }
  }

  async function deleteOwnership(ownershipId) {
    setActionError("");
    try {
      await apiClient.delete(`/owners/ownerships/${ownershipId}/`);
      setOwnerships((current) => current.filter((record) => record.id !== ownershipId));
    } catch (deleteError) {
      setActionError(getApiErrorMessage(deleteError, "Unable to remove ownership."));
    }
  }

  if (loading) return <LoadingPanel>Loading owner profile...</LoadingPanel>;
  if (error) {
    return (
      <div className="space-y-4">
        <FormAlert>{error}</FormAlert>
        <Button variant="secondary" onClick={loadOwner}>Try again</Button>
      </div>
    );
  }
  if (!owner) return <FormAlert>Owner profile could not be found.</FormAlert>;

  return (
    <div className="space-y-6">
      <Link
        to="/owners"
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft className="h-4 w-4" /> All owners
      </Link>
      <div className="rounded-2xl bg-primary-950 px-6 py-7 text-white sm:px-8">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-200">
              {getStatusLabel(owner.owner_type)}
            </p>
            <h1 className="mt-2 text-2xl font-bold tracking-tight">
              {owner.full_name_or_company_name}
            </h1>
            <p className="mt-2 text-sm text-primary-100">
              {[owner.email, owner.phone].filter(Boolean).join(" · ") || "No contact details provided"}
            </p>
          </div>
          <div className="flex gap-2">
            <Link to={`/owners/${owner.id}/edit`}>
              <Button variant="accent">Edit profile</Button>
            </Link>
            <Button variant="secondary" onClick={deleteOwner}>Delete</Button>
          </div>
        </div>
      </div>
      <FormAlert>{actionError}</FormAlert>
      <Card title="Contact details" subtitle="Owner details are scoped to your active organization.">
        <dl className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[
            ["Email", owner.email || "Not provided"],
            ["Phone", owner.phone || "Not provided"],
            ["Address", owner.address || "Not provided"],
            ["Identification reference", owner.identification_reference || "Not available"],
            ["Notes", owner.notes || "No notes"],
          ].map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs font-medium text-surface-500">{label}</dt>
              <dd className="mt-1 break-words text-sm font-medium text-surface-900">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>
      <div className="space-y-4">
        <h2 className="text-lg font-semibold text-surface-950">Ownership records</h2>
        {ownerships.length === 0 ? (
          <Card>
            <p className="text-sm text-surface-500">This owner is not linked to any property yet.</p>
          </Card>
        ) : (
          <div className="space-y-3">
            {ownerships.map((record) => (
              <Card key={record.id} className="p-5">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <p className="font-semibold text-surface-950">{formatTarget(record)}</p>
                    <p className="mt-1 text-sm text-surface-500">
                      {record.ownership_percentage == null
                        ? "Share not specified"
                        : `${record.ownership_percentage}% ownership`}
                      {" · "}
                      {record.ownership_start_date} – {record.ownership_end_date || "Ongoing"}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    {record.is_primary_owner && <Badge variant="primary">Primary owner</Badge>}
                    <button
                      type="button"
                      onClick={() => deleteOwnership(record.id)}
                      className="text-xs font-semibold text-rose-700 hover:text-rose-900"
                    >
                      Remove
                    </button>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
      <OwnershipForm
        ownerId={owner.id}
        properties={properties}
        units={units}
        onCreated={loadOwner}
      />
    </div>
  );
}

export function ManagementAssignmentsPage() {
  const { activeOrg } = useOrganization();
  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadAssignments() {
    setLoading(true);
    setError("");
    try {
      setAssignments(await getAllRecords("/owners/management-assignments/"));
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load management assignments."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAssignments();
  }, [activeOrg?.id]);

  async function deleteAssignment(assignmentId) {
    if (!window.confirm("End and remove this management assignment?")) return;
    setError("");
    try {
      await apiClient.delete(`/owners/management-assignments/${assignmentId}/`);
      setAssignments((current) => current.filter((record) => record.id !== assignmentId));
    } catch (deleteError) {
      setError(getApiErrorMessage(deleteError, "Unable to remove management assignment."));
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Management"
        title="Management assignments"
        description={`Properties managed by ${activeOrg?.name || "your active organization"}.`}
        action={
          <Link to="/management-assignments/new">
            <Button><Plus className="h-4 w-4" /> Assign management</Button>
          </Link>
        }
      />
      <FormAlert>{error}</FormAlert>
      {loading ? (
        <LoadingPanel>Loading management assignments...</LoadingPanel>
      ) : assignments.length === 0 ? (
        <Card>
          <div className="flex flex-col items-center py-8 text-center">
            <Building2 className="h-8 w-8 text-surface-400" />
            <h2 className="mt-3 text-sm font-semibold text-surface-900">No management assignments</h2>
            <p className="mt-1 text-sm text-surface-500">
              Assign your organization to manage a property or an individual unit.
            </p>
          </div>
        </Card>
      ) : (
        <div className="overflow-hidden rounded-xl border border-surface-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-surface-200 text-left text-sm">
              <thead className="bg-surface-50 text-xs font-semibold uppercase tracking-wide text-surface-500">
                <tr>
                  <th className="px-5 py-3">Property / unit</th>
                  <th className="px-5 py-3">Management period</th>
                  <th className="px-5 py-3">Fee</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100">
                {assignments.map((assignment) => (
                  <tr key={assignment.id}>
                    <td className="px-5 py-4">
                      <p className="font-medium text-surface-900">{formatTarget(assignment)}</p>
                      <p className="mt-1 text-xs text-surface-500">
                        {assignment.property_reference}
                        {assignment.property_organization_id !== assignment.organization_id
                          ? " · External property"
                          : ""}
                      </p>
                    </td>
                    <td className="px-5 py-4 text-surface-600">
                      <span className="inline-flex items-center gap-1">
                        <CalendarDays className="h-3.5 w-3.5" />
                        {assignment.management_start_date} – {assignment.management_end_date || "Ongoing"}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-surface-600">
                      {assignment.management_fee_type === "PERCENTAGE"
                        ? `${assignment.management_fee_value}%`
                        : `${activeOrg?.currency || "GHS"} ${assignment.management_fee_value}`}
                    </td>
                    <td className="px-5 py-4"><StatusBadge value={assignment.status} /></td>
                    <td className="px-5 py-4 text-right">
                      <Link
                        to={`/management-assignments/${assignment.id}/edit`}
                        className="mr-3 text-xs font-semibold text-primary-800 hover:underline"
                      >
                        Edit
                      </Link>
                      <button
                        type="button"
                        onClick={() => deleteAssignment(assignment.id)}
                        className="text-xs font-semibold text-rose-700 hover:underline"
                      >
                        Remove
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export function ManagementAssignmentFormPage() {
  const { assignmentId } = useParams();
  const navigate = useNavigate();
  const { activeOrg } = useOrganization();
  const isEditing = Boolean(assignmentId);
  const [form, setForm] = useState({
    property: "",
    property_unit: "",
    management_start_date: "",
    management_end_date: "",
    management_fee_type: "PERCENTAGE",
    management_fee_value: "",
    status: "ACTIVE",
  });
  const [properties, setProperties] = useState([]);
  const [units, setUnits] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadForm() {
      setLoading(true);
      setError("");
      try {
        const [propertyRecords, unitRecords, assignmentResponse] = await Promise.all([
          getAllRecords("/properties/"),
          getAllRecords("/units/"),
          isEditing
            ? apiClient.get(`/owners/management-assignments/${assignmentId}/`)
            : Promise.resolve(null),
        ]);
        if (!active) return;
        setProperties(propertyRecords);
        setUnits(unitRecords);
        if (assignmentResponse) {
          const assignment = getResponseData(assignmentResponse);
          setForm({
            property: assignment.property,
            property_unit: assignment.property_unit || "",
            management_start_date: assignment.management_start_date,
            management_end_date: assignment.management_end_date || "",
            management_fee_type: assignment.management_fee_type,
            management_fee_value: assignment.management_fee_value,
            status: assignment.status,
          });
        }
      } catch (loadError) {
        if (active) setError(getApiErrorMessage(loadError, "Unable to load assignment form."));
      } finally {
        if (active) setLoading(false);
      }
    }
    loadForm();
    return () => { active = false; };
  }, [activeOrg?.id, assignmentId, isEditing]);

  function updateField(field, value) {
    setForm((current) => ({
      ...current,
      [field]: value,
      ...(field === "property" ? { property_unit: "" } : {}),
    }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const payload = {
        property: form.property,
        property_unit: form.property_unit || null,
        management_start_date: form.management_start_date,
        management_end_date: form.management_end_date || null,
        management_fee_type: form.management_fee_type,
        management_fee_value: form.management_fee_value,
        status: form.status,
      };
      const response = isEditing
        ? await apiClient.patch(`/owners/management-assignments/${assignmentId}/`, payload)
        : await apiClient.post("/owners/management-assignments/", payload);
      const assignment = getResponseData(response);
      navigate("/management-assignments", { replace: true, state: { savedId: assignment.id } });
    } catch (saveError) {
      setError(getApiErrorMessage(saveError, "Unable to save management assignment."));
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <LoadingPanel>Loading management assignment...</LoadingPanel>;

  const selectedProperty = properties.find((property) => property.id === form.property);
  const matchingUnits = units.filter((unit) => unit.property === form.property);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link
        to="/management-assignments"
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft className="h-4 w-4" /> All management assignments
      </Link>
      <PageHeader
        eyebrow="Management"
        title={isEditing ? "Edit management assignment" : "Assign management"}
        description={`The assignment is created under ${activeOrg?.name || "your active organization"}.`}
      />
      <FormAlert>{error}</FormAlert>
      <form onSubmit={handleSubmit} className="space-y-5">
        <Card
          title="Managed property"
          subtitle="The managing organization may differ from the organization that registered the property."
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1">
              <span className="block text-xs font-medium text-surface-700">
                Property <span className="text-rose-500">*</span>
              </span>
              <input
                list="management-property-options"
                required
                value={form.property}
                onChange={(event) => updateField("property", event.target.value)}
                placeholder="Select a property or enter its ID"
                className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
              />
              <datalist id="management-property-options">
                {properties.map((property) => (
                  <option
                    key={property.id}
                    value={property.id}
                    label={`${property.property_name} (${property.property_reference})`}
                  />
                ))}
              </datalist>
              <span className="block text-[11px] text-surface-500">
                For an external property, enter its property ID.
              </span>
            </label>
            <label className="block space-y-1">
              <span className="block text-xs font-medium text-surface-700">Unit (optional)</span>
              <input
                list="management-unit-options"
                value={form.property_unit}
                onChange={(event) => updateField("property_unit", event.target.value)}
                placeholder="Whole property or enter unit ID"
                className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
              />
              <datalist id="management-unit-options">
                {matchingUnits.map((unit) => (
                  <option
                    key={unit.id}
                    value={unit.id}
                    label={`${unit.unit_name} (${unit.unit_reference})`}
                  />
                ))}
              </datalist>
            </label>
            {selectedProperty && (
              <p className="text-xs text-surface-500 sm:col-span-2">
                Selected: {selectedProperty.property_name} ({selectedProperty.property_reference})
              </p>
            )}
          </div>
        </Card>
        <Card title="Terms" subtitle="Record the effective dates, fee, and current assignment status.">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Management start date"
              type="date"
              required
              value={form.management_start_date}
              onChange={(event) => updateField("management_start_date", event.target.value)}
            />
            <Input
              label="Management end date (optional)"
              type="date"
              value={form.management_end_date}
              onChange={(event) => updateField("management_end_date", event.target.value)}
            />
            <SelectField
              label="Fee type"
              required
              value={form.management_fee_type}
              onChange={(event) => updateField("management_fee_type", event.target.value)}
              options={feeTypes}
            />
            <Input
              label={form.management_fee_type === "PERCENTAGE" ? "Fee percentage" : "Fixed fee amount"}
              type="number"
              min="0"
              max={form.management_fee_type === "PERCENTAGE" ? "100" : undefined}
              step="0.01"
              required
              value={form.management_fee_value}
              onChange={(event) => updateField("management_fee_value", event.target.value)}
              helperText={form.management_fee_type === "FIXED_AMOUNT"
                ? `Amount in ${activeOrg?.currency || "GHS"}.`
                : "Percentage must be between 0 and 100."}
            />
            <SelectField
              label="Status"
              required
              value={form.status}
              onChange={(event) => updateField("status", event.target.value)}
              options={assignmentStatuses}
            />
          </div>
        </Card>
        <div className="flex justify-end gap-3">
          <Link to="/management-assignments">
            <Button variant="secondary">Cancel</Button>
          </Link>
          <Button type="submit" loading={saving}>
            {isEditing ? "Save changes" : "Create assignment"}
          </Button>
        </div>
      </form>
    </div>
  );
}
