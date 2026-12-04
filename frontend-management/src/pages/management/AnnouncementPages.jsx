import React, { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  BellRing,
  CalendarClock,
  Megaphone,
  Plus,
  Send,
} from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import apiClient from "../../api/client";
import { Badge } from "../../components/common/Badge";
import { Button } from "../../components/common/Button";
import { Card } from "../../components/common/Card";
import { Input } from "../../components/common/Input";
import {
  getAllRecords,
  getApiErrorMessage,
  getResponseData,
  getStatusLabel,
} from "../../utils/propertyData";

const announcementTypes = [
  ["GENERAL", "General"],
  ["WATER", "Water"],
  ["SECURITY", "Security"],
  ["MAINTENANCE", "Maintenance"],
  ["COMMUNITY", "Community"],
  ["UTILITY", "Utility"],
];

const audienceTypes = [
  ["ALL_RESIDENTS", "All residents"],
  ["ESTATE", "Specific estate"],
  ["BUILDING", "Specific building"],
  ["PROPERTY", "Specific property"],
  ["SELECTED_TENANTS", "Selected residents"],
];

const emptyAnnouncement = {
  title: "",
  body: "",
  announcement_type: "GENERAL",
  audience_type: "ALL_RESIDENTS",
  estate_id: "",
  building_id: "",
  property_id: "",
  tenant_ids: [],
};

function SelectField({ label, value, onChange, options, required = false, hint }) {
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
        {options.map(([optionValue, optionLabel]) => (
          <option key={optionValue} value={optionValue}>{optionLabel}</option>
        ))}
      </select>
      {hint && <span className="block text-[11px] text-surface-500">{hint}</span>}
    </label>
  );
}

function statusVariant(status) {
  if (status === "PUBLISHED") return "success";
  if (status === "SCHEDULED") return "info";
  return "warning";
}

function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function localDateString(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function localDateTimeValue(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

function AnnouncementListPage() {
  const [announcements, setAnnouncements] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadAnnouncements() {
    setLoading(true);
    setError("");
    try {
      setAnnouncements(await getAllRecords("/communications/announcements/"));
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load announcements."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAnnouncements();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-700">
            Resident communications
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-surface-950">
            Announcements
          </h1>
          <p className="mt-1 text-sm text-surface-500">
            Share updates with residents across your organization.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={loadAnnouncements} disabled={loading}>
            Refresh
          </Button>
          <Link
            to="/announcements/new"
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-primary-950 px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-primary-900"
          >
            <Plus aria-hidden="true" className="h-4 w-4" />
            Create announcement
          </Link>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <p>{error}</p>
          <button type="button" onClick={loadAnnouncements} className="mt-2 font-semibold underline">
            Try again
          </button>
        </div>
      )}

      {loading ? (
        <div role="status" className="rounded-xl border border-surface-200 bg-white px-6 py-14 text-center text-sm text-surface-500">
          Loading announcements...
        </div>
      ) : error && announcements.length === 0 ? null : announcements.length === 0 ? (
        <Card>
          <div className="flex flex-col items-center px-6 py-12 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary-50 text-primary-700">
              <Megaphone aria-hidden="true" className="h-5 w-5" />
            </div>
            <h2 className="mt-4 text-sm font-semibold text-surface-900">No announcements yet</h2>
            <p className="mt-1 max-w-md text-sm text-surface-500">
              Create a draft, publish an update now, or schedule it for later.
            </p>
            <Link
              to="/announcements/new"
              className="mt-5 inline-flex min-h-10 items-center gap-2 rounded-lg bg-primary-950 px-4 text-sm font-medium text-white hover:bg-primary-900"
            >
              <Plus aria-hidden="true" className="h-4 w-4" />
              Create announcement
            </Link>
          </div>
        </Card>
      ) : (
        <div className="space-y-3">
          {announcements.map((announcement) => {
            const target = announcement.audience_type_display
              || getStatusLabel(announcement.audience_type);
            const targetName = announcement.estate_name
              || announcement.building_name
              || announcement.property_name;
            const editLink = announcement.status !== "PUBLISHED"
              ? `/announcements/${announcement.id}/edit`
              : null;

            return (
              <Card key={announcement.id} className="overflow-visible">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-semibold text-surface-950">
                        {announcement.title}
                      </h2>
                      <Badge variant={statusVariant(announcement.status)}>
                        {announcement.status_display || getStatusLabel(announcement.status)}
                      </Badge>
                    </div>
                    <p className="mt-2 line-clamp-3 whitespace-pre-wrap text-sm leading-6 text-surface-600">
                      {announcement.body}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-surface-500">
                      <span>
                        {announcement.announcement_type_display
                          || getStatusLabel(announcement.announcement_type)}
                      </span>
                      <span>
                        Audience: {target}{targetName ? ` — ${targetName}` : ""}
                      </span>
                      {announcement.targeted_tenants?.length > 0 && (
                        <span>{announcement.targeted_tenants.length} selected resident(s)</span>
                      )}
                      {announcement.scheduled_at && (
                        <span className="inline-flex items-center gap-1">
                          <CalendarClock aria-hidden="true" className="h-3.5 w-3.5" />
                          {formatDate(announcement.scheduled_at)}
                        </span>
                      )}
                      {announcement.published_at && (
                        <span>Published {formatDate(announcement.published_at)}</span>
                      )}
                    </div>
                  </div>
                  {editLink && (
                    <Link
                      to={editLink}
                      className="inline-flex min-h-9 shrink-0 items-center justify-center rounded-lg border border-surface-300 px-3 text-sm font-medium text-surface-700 hover:bg-surface-50"
                    >
                      {announcement.status === "SCHEDULED" ? "Edit schedule" : "Edit draft"}
                    </Link>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}

function AnnouncementFormPage() {
  const { announcementId } = useParams();
  const navigate = useNavigate();
  const isEditing = Boolean(announcementId);
  const [form, setForm] = useState(emptyAnnouncement);
  const [publishMode, setPublishMode] = useState("draft");
  const [existingScheduled, setExistingScheduled] = useState(false);
  const [scheduledAt, setScheduledAt] = useState("");
  const [estates, setEstates] = useState([]);
  const [buildings, setBuildings] = useState([]);
  const [properties, setProperties] = useState([]);
  const [eligibleTenants, setEligibleTenants] = useState([]);
  const [tenantSearch, setTenantSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [formLoadError, setFormLoadError] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [savedDraftId, setSavedDraftId] = useState("");

  useEffect(() => {
    let active = true;

    async function loadForm() {
      setLoading(true);
      setError("");
      setFormLoadError(false);
      setExistingScheduled(false);
      try {
        const [
          estateRecords,
          buildingRecords,
          propertyRecords,
          tenantRecords,
          tenancyRecords,
          announcementResponse,
        ] = await Promise.all([
          getAllRecords("/estates/"),
          getAllRecords("/buildings/"),
          getAllRecords("/properties/"),
          getAllRecords("/tenants/?status=ACTIVE"),
          getAllRecords("/tenancies/?status=ACTIVE"),
          isEditing
            ? apiClient.get(`/communications/announcements/${announcementId}/`)
            : Promise.resolve(null),
        ]);
        if (!active) return;

        const today = localDateString();
        const activeTenantIds = new Set(
          tenancyRecords
            .filter((tenancy) => (
              tenancy.status === "ACTIVE"
              && tenancy.start_date <= today
              && (!tenancy.end_date || tenancy.end_date >= today)
            ))
            .map((tenancy) => tenancy.tenant),
        );

        setEstates(estateRecords);
        setBuildings(buildingRecords);
        setProperties(propertyRecords);
        setEligibleTenants(tenantRecords.filter((tenant) => (
          tenant.status === "ACTIVE" && activeTenantIds.has(tenant.id)
        )));

        const announcement = announcementResponse
          ? getResponseData(announcementResponse)
          : null;
        if (announcement) {
          setForm({
            title: announcement.title,
            body: announcement.body,
            announcement_type: announcement.announcement_type,
            audience_type: announcement.audience_type,
            estate_id: announcement.estate_id || "",
            building_id: announcement.building_id || "",
            property_id: announcement.property_id || "",
            tenant_ids: announcement.tenant_ids || [],
          });
          setScheduledAt(localDateTimeValue(announcement.scheduled_at));
          setExistingScheduled(announcement.status === "SCHEDULED");
          setPublishMode(announcement.status === "SCHEDULED" ? "schedule" : "draft");
          if (announcement.status === "PUBLISHED") {
            setError("Published announcements cannot be edited.");
          }
        }
      } catch (loadError) {
        if (active) {
          setError(getApiErrorMessage(loadError, "Unable to load announcement form data."));
          setFormLoadError(true);
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    loadForm();
    return () => { active = false; };
  }, [announcementId, isEditing, reloadKey]);

  const filteredTenants = useMemo(() => {
    const search = tenantSearch.trim().toLowerCase();
    if (!search) return eligibleTenants;
    return eligibleTenants.filter((tenant) => (
      `${tenant.first_name} ${tenant.last_name} ${tenant.tenant_reference} ${tenant.email}`
        .toLowerCase()
        .includes(search)
    ));
  }, [eligibleTenants, tenantSearch]);

  function updateField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function updateAudience(audienceType) {
    setForm((current) => ({
      ...current,
      audience_type: audienceType,
      estate_id: "",
      building_id: "",
      property_id: "",
      tenant_ids: [],
    }));
  }

  function toggleTenant(tenantId) {
    setForm((current) => ({
      ...current,
      tenant_ids: current.tenant_ids.includes(tenantId)
        ? current.tenant_ids.filter((id) => id !== tenantId)
        : [...current.tenant_ids, tenantId],
    }));
  }

  function buildPayload() {
    return {
      title: form.title.trim(),
      body: form.body.trim(),
      announcement_type: form.announcement_type,
      audience_type: form.audience_type,
      estate_id: form.audience_type === "ESTATE" ? form.estate_id || null : null,
      building_id: form.audience_type === "BUILDING" ? form.building_id || null : null,
      property_id: form.audience_type === "PROPERTY" ? form.property_id || null : null,
      tenant_ids: form.audience_type === "SELECTED_TENANTS" ? form.tenant_ids : [],
    };
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!form.title.trim() || !form.body.trim()) {
      setError("Enter both a title and message before saving.");
      return;
    }

    if (
      (form.audience_type === "ESTATE" && !form.estate_id)
      || (form.audience_type === "BUILDING" && !form.building_id)
      || (form.audience_type === "PROPERTY" && !form.property_id)
      || (form.audience_type === "SELECTED_TENANTS" && form.tenant_ids.length === 0)
    ) {
      setError("Choose the target required for the selected audience.");
      return;
    }

    let publishAt = null;
    if (publishMode === "schedule") {
      publishAt = new Date(scheduledAt);
      if (!scheduledAt || Number.isNaN(publishAt.getTime()) || publishAt <= new Date()) {
        setError("Choose a future date and time to schedule this announcement.");
        return;
      }
    }

    setSaving(true);
    let announcementIdToSave = announcementId || savedDraftId;
    try {
      const payload = buildPayload();
      const saveResponse = announcementIdToSave
        ? await apiClient.patch(
          `/communications/announcements/${announcementIdToSave}/`,
          payload,
        )
        : await apiClient.post("/communications/announcements/", payload);
      const announcement = getResponseData(saveResponse);
      announcementIdToSave = announcement.id;

      if (publishMode === "draft") {
        navigate("/announcements", { replace: true });
        return;
      }

      const publishPayload = publishMode === "schedule"
        ? { scheduled_at: publishAt.toISOString() }
        : {};
      try {
        await apiClient.post(
          `/communications/announcements/${announcementIdToSave}/publish/`,
          publishPayload,
        );
        navigate("/announcements", { replace: true });
      } catch (publishError) {
        setSavedDraftId(announcementIdToSave);
        setError(
          `${getApiErrorMessage(publishError, "Unable to publish announcement.")} `
          + "Your changes were saved; you can retry publication.",
        );
      }
    } catch (saveError) {
      setError(getApiErrorMessage(saveError, "Unable to save announcement."));
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div role="status" className="rounded-xl border border-surface-200 bg-white px-6 py-14 text-center text-sm text-surface-500">
        Loading announcement form...
      </div>
    );
  }

  if (formLoadError) {
    return (
      <div className="rounded-xl border border-rose-200 bg-white p-6">
        <p role="alert" className="text-sm text-rose-800">{error}</p>
        <Button
          type="button"
          className="mt-4"
          onClick={() => setReloadKey((key) => key + 1)}
        >
          Try again
        </Button>
      </div>
    );
  }

  if (isEditing && error === "Published announcements cannot be edited.") {
    return (
      <div className="space-y-5">
        <Link to="/announcements" className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800">
          <ArrowLeft aria-hidden="true" className="h-4 w-4" />
          All announcements
        </Link>
        <div role="alert" className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          {error}
        </div>
      </div>
    );
  }

  const currentDraftId = announcementId || savedDraftId;
  const isScheduledAnnouncement = existingScheduled;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link
        to="/announcements"
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft aria-hidden="true" className="h-4 w-4" />
        All announcements
      </Link>

      <header>
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-700">
          Resident communications
        </p>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-surface-950">
          {isEditing ? "Edit announcement" : "Create announcement"}
        </h1>
        <p className="mt-1 text-sm text-surface-500">
          Write an update, choose which residents should receive it, and publish now or later.
        </p>
      </header>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-5">
        <Card title="Announcement details" subtitle="Keep the message clear and relevant to residents.">
          <div className="space-y-4">
            <Input
              label="Title"
              required
              maxLength={200}
              value={form.title}
              onChange={(event) => updateField("title", event.target.value)}
              placeholder="e.g. Planned water service interruption"
            />
            <label className="block space-y-1">
              <span className="block text-xs font-medium text-surface-700">
                Message <span className="text-rose-500">*</span>
              </span>
              <textarea
                required
                rows={7}
                value={form.body}
                onChange={(event) => updateField("body", event.target.value)}
                placeholder="Share the details residents need to know..."
                className="w-full resize-y rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
              />
            </label>
            <SelectField
              label="Announcement type"
              required
              value={form.announcement_type}
              onChange={(event) => updateField("announcement_type", event.target.value)}
              options={announcementTypes}
            />
          </div>
        </Card>

        <Card title="Target audience" subtitle="Only residents matching this audience will see the announcement.">
          <div className="space-y-4">
            <SelectField
              label="Who should receive this?"
              required
              value={form.audience_type}
              onChange={(event) => updateAudience(event.target.value)}
              options={audienceTypes}
            />

            {form.audience_type === "ESTATE" && (
              <SelectField
                label="Estate"
                required
                value={form.estate_id}
                onChange={(event) => updateField("estate_id", event.target.value)}
                options={[
                  ["", "Select an estate"],
                  ...estates.map((estate) => [estate.id, estate.name]),
                ]}
              />
            )}
            {form.audience_type === "BUILDING" && (
              <SelectField
                label="Building"
                required
                value={form.building_id}
                onChange={(event) => updateField("building_id", event.target.value)}
                options={[
                  ["", "Select a building"],
                  ...buildings.map((building) => [
                    building.id,
                    `${building.estate_name} — ${building.name}${building.building_code ? ` (${building.building_code})` : ""}`,
                  ]),
                ]}
              />
            )}
            {form.audience_type === "PROPERTY" && (
              <SelectField
                label="Property"
                required
                value={form.property_id}
                onChange={(event) => updateField("property_id", event.target.value)}
                options={[
                  ["", "Select a property"],
                  ...properties.map((property) => [
                    property.id,
                    `${property.property_name} (${property.property_reference})`,
                  ]),
                ]}
              />
            )}
            {form.audience_type === "SELECTED_TENANTS" && (
              <div className="space-y-2">
                <Input
                  label="Find a resident"
                  value={tenantSearch}
                  onChange={(event) => setTenantSearch(event.target.value)}
                  placeholder="Search by name, reference, or email"
                />
                <p className="text-xs text-surface-500">
                  {form.tenant_ids.length} selected · only active residents with a current tenancy are listed
                </p>
                <div className="max-h-64 overflow-y-auto rounded-lg border border-surface-200">
                  {filteredTenants.length ? filteredTenants.map((tenant) => (
                    <label
                      key={tenant.id}
                      className="flex cursor-pointer items-start gap-3 border-b border-surface-100 px-3 py-2.5 last:border-b-0 hover:bg-surface-50"
                    >
                      <input
                        type="checkbox"
                        checked={form.tenant_ids.includes(tenant.id)}
                        onChange={() => toggleTenant(tenant.id)}
                        className="mt-0.5 h-4 w-4 rounded border-surface-300 text-primary-800 focus:ring-primary-600"
                      />
                      <span className="min-w-0 text-sm text-surface-800">
                        <span className="block font-medium">
                          {tenant.first_name} {tenant.last_name}
                        </span>
                        <span className="block truncate text-xs text-surface-500">
                          {tenant.tenant_reference}{tenant.email ? ` · ${tenant.email}` : ""}
                        </span>
                      </span>
                    </label>
                  )) : (
                    <p className="px-3 py-5 text-center text-sm text-surface-500">
                      {eligibleTenants.length
                        ? "No residents match your search."
                        : "No active residents with a current tenancy are available."}
                    </p>
                  )}
                </div>
              </div>
            )}
          </div>
        </Card>

        <Card title="Publication" subtitle="Save a draft, publish immediately, or choose a future date and time.">
          <fieldset>
            <legend className="sr-only">Publication action</legend>
            <div className="grid gap-3 sm:grid-cols-3">
              {[
                {
                  value: "draft",
                  title: isScheduledAnnouncement ? "Save changes" : "Save as draft",
                  description: isScheduledAnnouncement
                    ? "Keep the current publication settings."
                    : "Do not show this to residents yet.",
                  icon: BellRing,
                },
                {
                  value: "now",
                  title: "Publish now",
                  description: "Make the announcement available immediately.",
                  icon: Send,
                },
                {
                  value: "schedule",
                  title: "Schedule",
                  description: "Choose when it becomes available.",
                  icon: CalendarClock,
                },
              ].map(({ value, title, description, icon: Icon }) => (
                <label
                  key={value}
                  className={`cursor-pointer rounded-xl border p-4 transition-colors ${
                    publishMode === value
                      ? "border-primary-700 bg-primary-50"
                      : "border-surface-200 hover:border-surface-300"
                  }`}
                >
                  <span className="flex items-start gap-3">
                    <input
                      type="radio"
                      name="publishMode"
                      value={value}
                      checked={publishMode === value}
                      onChange={() => setPublishMode(value)}
                      className="mt-1 h-4 w-4 border-surface-300 text-primary-800 focus:ring-primary-600"
                    />
                    <span>
                      <span className="flex items-center gap-2 text-sm font-semibold text-surface-900">
                        <Icon aria-hidden="true" className="h-4 w-4 text-primary-700" />
                        {title}
                      </span>
                      <span className="mt-1 block text-xs leading-5 text-surface-500">
                        {description}
                      </span>
                    </span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>

          {publishMode === "schedule" && (
            <div className="mt-4 max-w-sm">
              <Input
                label="Publish date and time"
                type="datetime-local"
                required
                min={localDateTimeValue(new Date(Date.now() + 60_000))}
                value={scheduledAt}
                onChange={(event) => setScheduledAt(event.target.value)}
                helperText="Times are interpreted in your local time zone."
              />
            </div>
          )}
        </Card>

        <div className="flex flex-col-reverse justify-end gap-3 sm:flex-row">
          <Button
            type="button"
            variant="secondary"
            className="w-full sm:w-auto"
            disabled={saving}
            onClick={() => navigate("/announcements")}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            loading={saving}
            className="w-full sm:w-auto"
          >
            {publishMode === "draft"
              ? currentDraftId ? "Save changes" : "Save draft"
              : publishMode === "schedule"
                ? "Schedule announcement"
                : "Publish announcement"}
          </Button>
        </div>
      </form>
    </div>
  );
}

export function ManagementAnnouncementsPage() {
  const { announcementId } = useParams();
  return announcementId
    ? <AnnouncementFormPage />
    : <AnnouncementListPage />;
}

export function ManagementAnnouncementFormPage() {
  return <AnnouncementFormPage />;
}
