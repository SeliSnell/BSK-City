import React, { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  Mail,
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

const tenantStatuses = [
  ["ACTIVE", "Active"],
  ["INACTIVE", "Inactive"],
  ["FORMER", "Former"],
];

const initialForm = {
  tenant_reference: "",
  first_name: "",
  last_name: "",
  user: "",
  email: "",
  phone: "",
  alternative_phone: "",
  emergency_contact_name: "",
  emergency_contact_phone: "",
  address: "",
  status: "ACTIVE",
};

function PageHeader({ title, description, action }) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-700">
          Residents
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

function tenantName(tenant) {
  return `${tenant.first_name} ${tenant.last_name}`.trim();
}

function StatusBadge({ value }) {
  const variant = value === "ACTIVE"
    ? "success"
    : value === "FORMER"
      ? "default"
      : "warning";
  return <Badge variant={variant}>{getStatusLabel(value)}</Badge>;
}

export function TenantsPage() {
  const { activeOrg } = useOrganization();
  const [tenants, setTenants] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadTenants() {
    setLoading(true);
    setError("");
    try {
      const endpoint = statusFilter
        ? `/tenants/?status=${encodeURIComponent(statusFilter)}`
        : "/tenants/";
      setTenants(await getAllRecords(endpoint));
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load tenants."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadTenants();
  }, [activeOrg?.id, statusFilter]);

  const filteredTenants = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return tenants;
    return tenants.filter((tenant) =>
      [
        tenant.tenant_reference,
        tenant.first_name,
        tenant.last_name,
        tenant.email,
        tenant.phone,
      ].some((value) => value?.toLowerCase().includes(query))
    );
  }, [tenants, search]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tenants"
        description="Manage tenant profiles for your organization. Profiles can be created before a tenant has a login."
        action={
          <Link to="/tenants/new">
            <Button><Plus className="h-4 w-4" /> Add tenant</Button>
          </Link>
        }
      />
      <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_220px]">
        <Input
          label="Search tenants"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Name, tenant reference, email, or phone"
          icon={Search}
        />
        <SelectField
          label="Status"
          value={statusFilter}
          onChange={(event) => setStatusFilter(event.target.value)}
          placeholder="All statuses"
          options={tenantStatuses}
        />
      </div>
      <Alert>{error}</Alert>
      {loading ? (
        <LoadingPanel>Loading tenants...</LoadingPanel>
      ) : filteredTenants.length === 0 ? (
        <Card>
          <div className="flex flex-col items-center py-8 text-center">
            <UserRound className="h-8 w-8 text-surface-400" />
            <h2 className="mt-3 text-sm font-semibold text-surface-900">
              {tenants.length ? "No tenants match your search" : "No tenants yet"}
            </h2>
            <p className="mt-1 text-sm text-surface-500">
              {tenants.length
                ? "Try a different search or status filter."
                : "Create a tenant profile to start managing residents."}
            </p>
          </div>
        </Card>
      ) : (
        <div className="overflow-hidden rounded-xl border border-surface-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-surface-200 text-left text-sm">
              <thead className="bg-surface-50 text-xs font-semibold uppercase tracking-wide text-surface-500">
                <tr>
                  <th className="px-5 py-3">Tenant</th>
                  <th className="px-5 py-3">Contact</th>
                  <th className="px-5 py-3">Emergency contact</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3"><span className="sr-only">Action</span></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100">
                {filteredTenants.map((tenant) => (
                  <tr key={tenant.id}>
                    <td className="px-5 py-4">
                      <p className="font-medium text-surface-900">{tenantName(tenant)}</p>
                      <p className="mt-1 text-xs text-surface-500">{tenant.tenant_reference}</p>
                    </td>
                    <td className="px-5 py-4 text-surface-600">
                      <p>{tenant.email || "No email"}</p>
                      <p className="mt-1 text-xs">{tenant.phone || "No phone"}</p>
                    </td>
                    <td className="px-5 py-4 text-surface-600">
                      <p>{tenant.emergency_contact_name || "Not provided"}</p>
                      <p className="mt-1 text-xs">{tenant.emergency_contact_phone || ""}</p>
                    </td>
                    <td className="px-5 py-4"><StatusBadge value={tenant.status} /></td>
                    <td className="px-5 py-4 text-right">
                      <Link
                        to={`/tenants/${tenant.id}`}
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
            Showing {filteredTenants.length} tenant{filteredTenants.length === 1 ? "" : "s"}
          </div>
        </div>
      )}
    </div>
  );
}

export function TenantFormPage() {
  const { tenantId } = useParams();
  const navigate = useNavigate();
  const { activeOrg } = useOrganization();
  const isEditing = Boolean(tenantId);
  const [form, setForm] = useState(initialForm);
  const [photo, setPhoto] = useState(null);
  const [loading, setLoading] = useState(isEditing);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadTenant() {
      if (!isEditing) {
        setLoading(false);
        return;
      }
      setLoading(true);
      setError("");
      try {
        const tenant = getResponseData(await apiClient.get(`/tenants/${tenantId}/`));
        if (active) {
          setForm({
            ...initialForm,
            ...tenant,
            user: tenant.user || "",
            address: tenant.address || "",
          });
        }
      } catch (loadError) {
        if (active) setError(getApiErrorMessage(loadError, "Unable to load tenant profile."));
      } finally {
        if (active) setLoading(false);
      }
    }
    loadTenant();
    return () => { active = false; };
  }, [activeOrg?.id, isEditing, tenantId]);

  function updateField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      let payload = {
        ...form,
        user: form.user || null,
      };
      if (photo) {
        const formData = new FormData();
        Object.entries(payload).forEach(([key, value]) => {
          if (value !== undefined && value !== null) formData.append(key, value);
        });
        formData.append("profile_photo_upload", photo);
        payload = formData;
      }
      const requestConfig = payload instanceof FormData
        ? { headers: { "Content-Type": "multipart/form-data" } }
        : undefined;
      const response = isEditing
        ? await apiClient.patch(`/tenants/${tenantId}/`, payload, requestConfig)
        : await apiClient.post("/tenants/", payload, requestConfig);
      const tenant = getResponseData(response);
      navigate(`/tenants/${tenant.id}`, { replace: true });
    } catch (saveError) {
      setError(getApiErrorMessage(saveError, "Unable to save tenant profile."));
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <LoadingPanel>Loading tenant profile...</LoadingPanel>;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link
        to={isEditing ? `/tenants/${tenantId}` : "/tenants"}
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft className="h-4 w-4" />
        {isEditing ? "Back to tenant" : "All tenants"}
      </Link>
      <PageHeader
        title={isEditing ? "Edit tenant" : "Add tenant"}
        description="A tenant profile does not require a login account or tenancy to be created first."
      />
      <Alert>{error}</Alert>
      <form onSubmit={handleSubmit} className="space-y-5">
        <Card title="Tenant profile" subtitle="Identity, contact details, and resident status.">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Tenant reference"
              required
              value={form.tenant_reference}
              onChange={(event) => updateField("tenant_reference", event.target.value)}
              placeholder="e.g. TEN-2026-001"
            />
            <SelectField
              label="Status"
              required
              value={form.status}
              onChange={(event) => updateField("status", event.target.value)}
              options={tenantStatuses}
            />
            <Input
              label="First name"
              required
              value={form.first_name}
              onChange={(event) => updateField("first_name", event.target.value)}
            />
            <Input
              label="Last name"
              required
              value={form.last_name}
              onChange={(event) => updateField("last_name", event.target.value)}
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
              label="Alternative phone"
              type="tel"
              value={form.alternative_phone}
              onChange={(event) => updateField("alternative_phone", event.target.value)}
            />
            <Input
              label="Link existing organization user (optional)"
              value={form.user}
              onChange={(event) => updateField("user", event.target.value)}
              helperText="Leave blank if the tenant has not activated an account."
            />
            <Input
              label="Profile photo"
              type="file"
              accept="image/*"
              onChange={(event) => setPhoto(event.target.files?.[0] || null)}
            />
            <Input
              label="Address"
              value={form.address}
              onChange={(event) => updateField("address", event.target.value)}
            />
          </div>
        </Card>
        <Card title="Emergency contact" subtitle="A person to contact when the tenant cannot be reached.">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Contact name"
              value={form.emergency_contact_name}
              onChange={(event) => updateField("emergency_contact_name", event.target.value)}
            />
            <Input
              label="Contact phone"
              type="tel"
              value={form.emergency_contact_phone}
              onChange={(event) => updateField("emergency_contact_phone", event.target.value)}
            />
          </div>
        </Card>
        <div className="flex justify-end gap-3">
          <Link to={isEditing ? `/tenants/${tenantId}` : "/tenants"}>
            <Button variant="secondary">Cancel</Button>
          </Link>
          <Button type="submit" loading={saving}>
            {isEditing ? "Save changes" : "Create tenant"}
          </Button>
        </div>
      </form>
    </div>
  );
}

const emptyOccupant = {
  full_name: "",
  relationship: "",
  contact_number: "",
  is_primary_contact: false,
  is_authorized_occupant: true,
  notes: "",
};

function TenantOccupantsPanel({ tenancy }) {
  const [occupants, setOccupants] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(emptyOccupant);

  async function loadOccupants() {
    setLoading(true);
    setError("");
    try {
      setOccupants(await getAllRecords(`/occupants/?tenancy=${tenancy.id}`));
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load household occupants."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadOccupants();
  }, [tenancy.id]);

  function startEdit(occupant) {
    setEditingId(occupant.id);
    setForm({
      full_name: occupant.full_name,
      relationship: occupant.relationship,
      contact_number: occupant.contact_number || "",
      is_primary_contact: occupant.is_primary_contact,
      is_authorized_occupant: occupant.is_authorized_occupant,
      notes: occupant.notes || "",
    });
    setShowForm(true);
    setError("");
  }

  function resetForm() {
    setEditingId(null);
    setForm(emptyOccupant);
    setShowForm(false);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      if (editingId) {
        await apiClient.patch(`/occupants/${editingId}/`, form);
      } else {
        await apiClient.post("/occupants/", {
          ...form,
          tenancy: tenancy.id,
        });
      }
      resetForm();
      await loadOccupants();
    } catch (saveError) {
      setError(getApiErrorMessage(saveError, "Unable to save household occupant."));
    } finally {
      setSaving(false);
    }
  }

  async function deleteOccupant(occupant) {
    if (!window.confirm(`Remove ${occupant.full_name} from this tenancy?`)) return;
    setError("");
    try {
      await apiClient.delete(`/occupants/${occupant.id}/`);
      setOccupants((current) => current.filter((item) => item.id !== occupant.id));
      if (editingId === occupant.id) resetForm();
    } catch (deleteError) {
      setError(getApiErrorMessage(deleteError, "Unable to remove household occupant."));
    }
  }

  return (
    <Card
      title={`Household · ${tenancy.agreement_reference}`}
      subtitle={`${tenancy.property_name}${tenancy.property_unit_name ? ` · ${tenancy.property_unit_name}` : ""} · ${getStatusLabel(tenancy.status)}`}
      headerAction={
        <Button
          size="sm"
          variant={showForm ? "secondary" : "primary"}
          onClick={() => {
            if (showForm) resetForm();
            else {
              setEditingId(null);
              setForm(emptyOccupant);
              setShowForm(true);
              setError("");
            }
          }}
        >
          <Plus className="h-4 w-4" />
          {showForm ? "Cancel" : "Add occupant"}
        </Button>
      }
    >
      <div className="space-y-4">
        <Alert>{error}</Alert>
        {loading ? (
          <p className="text-sm text-surface-500">Loading occupants...</p>
        ) : occupants.length === 0 ? (
          <p className="text-sm text-surface-500">No additional occupants are recorded for this tenancy.</p>
        ) : (
          <div className="divide-y divide-surface-100">
            {occupants.map((occupant) => (
              <div
                key={occupant.id}
                className="flex flex-col gap-3 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-start sm:justify-between"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-medium text-surface-900">{occupant.full_name}</p>
                    {occupant.is_primary_contact && <Badge variant="primary">Primary contact</Badge>}
                    <Badge variant={occupant.is_authorized_occupant ? "success" : "warning"}>
                      {occupant.is_authorized_occupant ? "Authorized" : "Not authorized"}
                    </Badge>
                  </div>
                  <p className="mt-1 text-sm text-surface-500">
                    {occupant.relationship}
                    {occupant.contact_number ? ` · ${occupant.contact_number}` : ""}
                  </p>
                  {occupant.notes && (
                    <p className="mt-1 whitespace-pre-wrap text-xs text-surface-500">{occupant.notes}</p>
                  )}
                </div>
                <div className="flex shrink-0 gap-3">
                  <button
                    type="button"
                    onClick={() => startEdit(occupant)}
                    className="text-xs font-semibold text-primary-800 hover:underline"
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => deleteOccupant(occupant)}
                    className="text-xs font-semibold text-rose-700 hover:underline"
                  >
                    Remove
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {showForm && (
          <form onSubmit={handleSubmit} className="space-y-4 rounded-lg bg-surface-50 p-4">
            <p className="text-sm font-semibold text-surface-900">
              {editingId ? "Edit occupant" : "Add household member"}
            </p>
            <div className="grid gap-4 sm:grid-cols-2">
              <Input
                label="Full name"
                required
                value={form.full_name}
                onChange={(event) => setForm((current) => ({
                  ...current,
                  full_name: event.target.value,
                }))}
              />
              <Input
                label="Relationship"
                required
                value={form.relationship}
                onChange={(event) => setForm((current) => ({
                  ...current,
                  relationship: event.target.value,
                }))}
                placeholder="e.g. Co-tenant, spouse, child, representative"
              />
              <Input
                label="Contact number (optional)"
                type="tel"
                value={form.contact_number}
                onChange={(event) => setForm((current) => ({
                  ...current,
                  contact_number: event.target.value,
                }))}
              />
              <label className="flex items-center gap-2 self-end pb-2 text-sm text-surface-700">
                <input
                  type="checkbox"
                  checked={form.is_primary_contact}
                  onChange={(event) => setForm((current) => ({
                    ...current,
                    is_primary_contact: event.target.checked,
                  }))}
                  className="h-4 w-4 rounded border-surface-300 text-primary-700 focus:ring-primary-600"
                />
                Primary household contact
              </label>
              <label className="flex items-center gap-2 text-sm text-surface-700">
                <input
                  type="checkbox"
                  checked={form.is_authorized_occupant}
                  onChange={(event) => setForm((current) => ({
                    ...current,
                    is_authorized_occupant: event.target.checked,
                  }))}
                  className="h-4 w-4 rounded border-surface-300 text-primary-700 focus:ring-primary-600"
                />
                Authorized occupant
              </label>
            </div>
            <label className="block space-y-1">
              <span className="block text-xs font-medium text-surface-700">Notes</span>
              <textarea
                rows={3}
                value={form.notes}
                onChange={(event) => setForm((current) => ({
                  ...current,
                  notes: event.target.value,
                }))}
                className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
              />
            </label>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={resetForm}>Cancel</Button>
              <Button type="submit" loading={saving}>
                {editingId ? "Save occupant" : "Add occupant"}
              </Button>
            </div>
          </form>
        )}
      </div>
    </Card>
  );
}

export function TenantDetailPage() {
  const { tenantId } = useParams();
  const navigate = useNavigate();
  const { activeOrg } = useOrganization();
  const [tenant, setTenant] = useState(null);
  const [tenancies, setTenancies] = useState([]);
  const [photoUrl, setPhotoUrl] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [actionSuccess, setActionSuccess] = useState("");
  const [inviting, setInviting] = useState(false);

  async function loadTenant() {
    setLoading(true);
    setError("");
    try {
      const [tenantResponse, tenanciesResponse] = await Promise.all([
        apiClient.get(`/tenants/${tenantId}/`),
        apiClient.get(`/tenants/${tenantId}/tenancies/`),
      ]);
      setTenant(getResponseData(tenantResponse));
      setTenancies(getResponseData(tenanciesResponse) || []);
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load tenant details."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadTenant();
  }, [activeOrg?.id, tenantId]);

  useEffect(() => {
    let objectUrl;
    let active = true;
    async function loadPhoto() {
      setPhotoUrl("");
      if (!tenant?.profile_photo) return;
      try {
        const blob = await apiClient.get(`/tenants/${tenant.id}/photo/`, {
          responseType: "blob",
        });
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setPhotoUrl(objectUrl);
      } catch {
        if (active) setActionError("Unable to load the private tenant photo.");
      }
    }
    loadPhoto();
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [tenant?.id, tenant?.profile_photo]);

  async function deleteTenant() {
    if (!window.confirm("Delete this tenant profile? This action is recorded as a soft delete.")) return;
    setActionError("");
    try {
      await apiClient.delete(`/tenants/${tenantId}/`);
      navigate("/tenants", { replace: true });
    } catch (deleteError) {
      setActionError(getApiErrorMessage(deleteError, "Unable to delete tenant profile."));
    }
  }

  async function sendInvitation() {
    setActionError("");
    setActionSuccess("");
    setInviting(true);
    try {
      const response = await apiClient.post(`/tenants/${tenantId}/invite/`);
      const updatedTenant = getResponseData(response);
      setTenant(updatedTenant);
      setActionSuccess(`Activation invitation sent to ${updatedTenant.email || tenant.email}.`);
    } catch (inviteError) {
      setActionError(getApiErrorMessage(inviteError, "Unable to send resident invitation."));
    } finally {
      setInviting(false);
    }
  }

  if (loading) return <LoadingPanel>Loading tenant details...</LoadingPanel>;
  if (error) {
    return (
      <div className="space-y-4">
        <Alert>{error}</Alert>
        <Button variant="secondary" onClick={loadTenant}>Try again</Button>
      </div>
    );
  }
  if (!tenant) return <Alert>Tenant profile could not be found.</Alert>;

  return (
    <div className="space-y-6">
      <Link
        to="/tenants"
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft className="h-4 w-4" /> All tenants
      </Link>
      <div className="rounded-2xl bg-primary-950 px-6 py-7 text-white sm:px-8">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-center gap-4">
            {photoUrl ? (
              <img src={photoUrl} alt="" className="h-16 w-16 rounded-full object-cover" />
            ) : (
              <div className="flex h-16 w-16 items-center justify-center rounded-full bg-primary-800 text-xl font-semibold">
                {tenant.first_name?.charAt(0)}
              </div>
            )}
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-200">
                {tenant.tenant_reference}
              </p>
              <h1 className="mt-1 text-2xl font-bold tracking-tight">
                {tenant.first_name} {tenant.last_name}
              </h1>
              <p className="mt-2 text-sm text-primary-100">
                {[tenant.email, tenant.phone].filter(Boolean).join(" · ") || "No contact details provided"}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <StatusBadge value={tenant.status} />
            {(tenant.account_status === "NOT_INVITED" || tenant.account_status === "INVITED") && (
              <Button variant="accent" onClick={sendInvitation} loading={inviting}>
                <Mail className="h-4 w-4" />
                {tenant.account_status === "INVITED" ? "Resend invitation" : "Invite to portal"}
              </Button>
            )}
            <Link to={`/tenants/${tenant.id}/edit`}>
              <Button variant="accent">Edit profile</Button>
            </Link>
            <Button variant="secondary" onClick={deleteTenant}>Delete</Button>
          </div>
        </div>
      </div>
      <Alert>{actionError}</Alert>
      {actionSuccess && (
        <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {actionSuccess}
        </p>
      )}
      <Card title="Tenant details" subtitle="Profile information for this organization.">
        <dl className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[
            ["Email", tenant.email || "Not provided"],
            ["Phone", tenant.phone || "Not provided"],
            ["Alternative phone", tenant.alternative_phone || "Not provided"],
            ["Address", tenant.address || "Not provided"],
            ["Linked account", tenant.user_email || "No login account linked"],
            ["Resident account", {
              NOT_INVITED: "Not invited",
              INVITED: "Invitation pending",
              ACTIVE: "Activated",
              LINKED: "Existing account linked",
            }[tenant.account_status] || "Unknown"],
            ["Emergency contact", tenant.emergency_contact_name || "Not provided"],
            ["Emergency phone", tenant.emergency_contact_phone || "Not provided"],
          ].map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs font-medium text-surface-500">{label}</dt>
              <dd className="mt-1 break-words text-sm font-medium text-surface-900">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>
      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-semibold text-surface-950">Household and occupants</h2>
          <p className="mt-1 text-sm text-surface-500">
            Add co-tenants, household members, and authorized representatives to an existing tenancy.
            Household members do not need separate rental agreements.
          </p>
        </div>
        {tenancies.length === 0 ? (
          <Card>
            <p className="text-sm text-surface-600">
              This tenant has no tenancy records yet. Occupants can be added here after a tenancy is created.
            </p>
          </Card>
        ) : (
          tenancies.map((tenancy) => (
            <TenantOccupantsPanel key={tenancy.id} tenancy={tenancy} />
          ))
        )}
      </section>
    </div>
  );
}
