import React, { useEffect, useState } from "react";
import { ArrowLeft, Save } from "lucide-react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import apiClient from "../../api/client";
import { Button } from "../../components/common/Button";
import { Card } from "../../components/common/Card";
import { Input } from "../../components/common/Input";
import {
  getAllRecords,
  getApiErrorMessage,
  getResponseData,
} from "../../utils/propertyData";

const propertyTypes = [
  ["HOUSE", "House"],
  ["APARTMENT", "Apartment"],
  ["OFFICE", "Office"],
  ["SHOP", "Shop"],
  ["WAREHOUSE", "Warehouse"],
  ["COMMERCIAL_SPACE", "Commercial space"],
  ["LAND_PLOT", "Land plot"],
  ["OTHER", "Other"],
];
const operationalStatuses = [
  ["ACTIVE", "Active"],
  ["INACTIVE", "Inactive"],
  ["UNDER_MAINTENANCE", "Under maintenance"],
  ["ARCHIVED", "Archived"],
];
const listingStatuses = [
  ["NOT_LISTED", "Not listed"],
  ["FOR_RENT", "For rent"],
  ["FOR_SALE", "For sale"],
  ["FOR_RENT_AND_SALE", "For rent and sale"],
  ["RESERVED", "Reserved"],
  ["SOLD", "Sold"],
  ["LET", "Let"],
];
const occupancyStatuses = [
  ["NOT_APPLICABLE", "Not applicable"],
  ["VACANT", "Vacant"],
  ["OCCUPIED", "Occupied"],
  ["RESERVED", "Reserved"],
];

const initialForm = {
  property_reference: "",
  property_name: "",
  estate: "",
  building: "",
  property_type: "HOUSE",
  description: "",
  address: "",
  region: "",
  city: "",
  country: "Ghana",
  bedrooms: "0",
  bathrooms: "0",
  floor_area: "",
  plot_size: "",
  status: "ACTIVE",
  listing_status: "NOT_LISTED",
  occupancy_status: "VACANT",
};

function SelectField({ label, value, onChange, options, placeholder, required }) {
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

function TextAreaField({ label, value, onChange, rows = 3 }) {
  return (
    <label className="block space-y-1">
      <span className="block text-xs font-medium text-surface-700">{label}</span>
      <textarea
        value={value}
        onChange={onChange}
        rows={rows}
        className="w-full resize-y rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
      />
    </label>
  );
}

function FormError({ children }) {
  return (
    <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
      {children}
    </div>
  );
}

export function PropertyFormPage() {
  const { propertyId } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const isEditing = Boolean(propertyId);
  const [form, setForm] = useState(initialForm);
  const [estates, setEstates] = useState([]);
  const [buildings, setBuildings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadFormData() {
      setLoading(true);
      setError("");
      try {
        const [estateRecords, propertyResponse] = await Promise.all([
          getAllRecords("/estates/"),
          isEditing ? apiClient.get(`/properties/${propertyId}/`) : Promise.resolve(null),
        ]);
        if (!active) return;
        setEstates(estateRecords);
        const property = propertyResponse ? getResponseData(propertyResponse) : null;
        if (property) {
          let estateId = property.estate || "";
          if (!estateId && property.building) {
            const buildingRecords = await getAllRecords("/buildings/");
            if (!active) return;
            estateId = buildingRecords.find((building) => building.id === property.building)?.estate || "";
          }
          setForm({
            ...initialForm,
            property_reference: property.property_reference,
            property_name: property.property_name,
            estate: estateId,
            building: property.building || "",
            property_type: property.property_type,
            description: property.description || "",
            address: property.address || "",
            region: property.region || "",
            city: property.city || "",
            country: property.country || "",
            bedrooms: String(property.bedrooms ?? 0),
            bathrooms: String(property.bathrooms ?? 0),
            floor_area: property.floor_area ?? "",
            plot_size: property.plot_size ?? "",
            status: property.status,
            listing_status: property.listing_status,
            occupancy_status: property.occupancy_status,
          });
        } else if (searchParams.get("estate")) {
          setForm((current) => ({ ...current, estate: searchParams.get("estate") }));
        }
      } catch (loadError) {
        if (active) setError(getApiErrorMessage(loadError, "Unable to load property form."));
      } finally {
        if (active) setLoading(false);
      }
    }

    loadFormData();
    return () => {
      active = false;
    };
  }, [isEditing, propertyId, searchParams]);

  useEffect(() => {
    let active = true;
    async function loadBuildings() {
      if (!form.estate) {
        setBuildings([]);
        return;
      }
      try {
        const records = await getAllRecords(`/buildings/?estate=${form.estate}`);
        if (active) setBuildings(records);
      } catch (loadError) {
        if (active) {
          setError(getApiErrorMessage(loadError, "Unable to load buildings for this estate."));
        }
      }
    }
    loadBuildings();
    return () => {
      active = false;
    };
  }, [form.estate]);

  function updateField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    const payload = {
      property_reference: form.property_reference,
      property_name: form.property_name,
      estate: form.estate || null,
      building: form.building || null,
      property_type: form.property_type,
      description: form.description,
      address: form.address,
      region: form.region,
      city: form.city,
      country: form.country,
      bedrooms: Number(form.bedrooms),
      bathrooms: form.bathrooms || "0",
      floor_area: form.floor_area === "" ? null : form.floor_area,
      plot_size: form.plot_size === "" ? null : form.plot_size,
      status: form.status,
      listing_status: form.listing_status,
      occupancy_status: form.occupancy_status,
    };
    try {
      const response = isEditing
        ? await apiClient.patch(`/properties/${propertyId}/`, payload)
        : await apiClient.post("/properties/", payload);
      const property = getResponseData(response);
      navigate(`/properties/${property.id}`, { replace: true });
    } catch (saveError) {
      setError(getApiErrorMessage(saveError, "Unable to save property."));
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="rounded-xl border border-surface-200 bg-white px-6 py-14 text-center text-sm text-surface-500">
        Loading property form...
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <Link
        to={isEditing ? `/properties/${propertyId}` : "/properties"}
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft className="h-4 w-4" />
        {isEditing ? "Back to property" : "All properties"}
      </Link>

      <div>
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-700">
          Property inventory
        </p>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-surface-950">
          {isEditing ? "Edit property" : "Add a property"}
        </h1>
        <p className="mt-1 text-sm text-surface-500">
          Record the asset and keep its operational, listing, and occupancy status separate.
        </p>
      </div>

      {error && <FormError>{error}</FormError>}

      <form onSubmit={handleSubmit} className="space-y-5">
        <Card title="Identity and location" subtitle="Basic property identification and portfolio placement.">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Property reference"
              required
              value={form.property_reference}
              onChange={(event) => updateField("property_reference", event.target.value)}
              placeholder="e.g. ELH-A-001"
            />
            <Input
              label="Property name"
              required
              value={form.property_name}
              onChange={(event) => updateField("property_name", event.target.value)}
              placeholder="e.g. Three-bedroom residence"
            />
            <SelectField
              label="Estate"
              value={form.estate}
              placeholder="Standalone property"
              onChange={(event) => {
                updateField("estate", event.target.value);
                updateField("building", "");
              }}
              options={estates.map((estate) => [estate.id, estate.name])}
            />
            <SelectField
              label="Building"
              value={form.building}
              placeholder={form.estate ? "No building" : "Select an estate first"}
              onChange={(event) => updateField("building", event.target.value)}
              options={buildings.map((building) => [building.id, `${building.name} (${building.building_code})`])}
            />
            <SelectField
              label="Property type"
              value={form.property_type}
              onChange={(event) => updateField("property_type", event.target.value)}
              options={propertyTypes}
              required
            />
            <Input
              label="Address"
              value={form.address}
              onChange={(event) => updateField("address", event.target.value)}
              placeholder="Street address"
            />
            <Input
              label="City"
              value={form.city}
              onChange={(event) => updateField("city", event.target.value)}
            />
            <Input
              label="Region"
              value={form.region}
              onChange={(event) => updateField("region", event.target.value)}
            />
            <Input
              label="Country"
              value={form.country}
              onChange={(event) => updateField("country", event.target.value)}
            />
          </div>
          <div className="mt-4">
            <TextAreaField
              label="Description"
              value={form.description}
              onChange={(event) => updateField("description", event.target.value)}
            />
          </div>
        </Card>

        <Card title="Property details" subtitle="Room counts and measurements.">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Input
              label="Bedrooms"
              type="number"
              min="0"
              step="1"
              value={form.bedrooms}
              onChange={(event) => updateField("bedrooms", event.target.value)}
            />
            <Input
              label="Bathrooms"
              type="number"
              min="0"
              step="0.5"
              value={form.bathrooms}
              onChange={(event) => updateField("bathrooms", event.target.value)}
            />
            <Input
              label="Floor area (m²)"
              type="number"
              min="0"
              step="0.01"
              value={form.floor_area}
              onChange={(event) => updateField("floor_area", event.target.value)}
            />
            <Input
              label="Plot size (m²)"
              type="number"
              min="0"
              step="0.01"
              value={form.plot_size}
              onChange={(event) => updateField("plot_size", event.target.value)}
            />
          </div>
        </Card>

        <Card title="Portfolio status" subtitle="These statuses track separate business concepts.">
          <div className="grid gap-4 sm:grid-cols-3">
            <SelectField
              label="Operational status"
              value={form.status}
              onChange={(event) => updateField("status", event.target.value)}
              options={operationalStatuses}
              required
            />
            <SelectField
              label="Listing status"
              value={form.listing_status}
              onChange={(event) => updateField("listing_status", event.target.value)}
              options={listingStatuses}
              required
            />
            <SelectField
              label="Occupancy status"
              value={form.occupancy_status}
              onChange={(event) => updateField("occupancy_status", event.target.value)}
              options={occupancyStatuses}
              required
            />
          </div>
        </Card>

        <div className="flex flex-col-reverse justify-end gap-3 sm:flex-row">
          <Button
            type="button"
            variant="secondary"
            className="w-full sm:w-auto"
            onClick={() => navigate(isEditing ? `/properties/${propertyId}` : "/properties")}
          >
            Cancel
          </Button>
          <Button type="submit" loading={saving} className="w-full sm:w-auto">
            <Save className="h-4 w-4" /> {isEditing ? "Save changes" : "Create property"}
          </Button>
        </div>
      </form>
    </div>
  );
}
