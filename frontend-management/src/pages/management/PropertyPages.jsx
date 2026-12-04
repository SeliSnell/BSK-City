import React, { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Building2,
  ChevronDown,
  Home,
  MapPin,
  Plus,
  Search,
} from "lucide-react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import apiClient from "../../api/client";
import { Badge } from "../../components/common/Badge";
import { Button } from "../../components/common/Button";
import { Card } from "../../components/common/Card";
import {
  getAllRecords,
  getApiErrorMessage,
  getResponseData,
  getStatusLabel,
} from "../../utils/propertyData";
import { PropertyUnitsPanel } from "./PropertyUnitsPanel";

function PageHeader({ eyebrow, title, description, action }) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {eyebrow && (
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-700">
            {eyebrow}
          </p>
        )}
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-surface-950">{title}</h1>
        {description && <p className="mt-1 text-sm text-surface-500">{description}</p>}
      </div>
      {action}
    </div>
  );
}

function StatusBadge({ value }) {
  const variant =
    value === "ACTIVE" || value === "OCCUPIED"
      ? "success"
      : value === "VACANT" || value === "PLANNED"
        ? "info"
        : value === "UNDER_MAINTENANCE"
          ? "warning"
          : "default";
  return <Badge variant={variant}>{getStatusLabel(value)}</Badge>;
}

function EmptyState({ icon: Icon = Home, title, message, action }) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary-50 text-primary-700">
        <Icon className="h-5 w-5" />
      </div>
      <h2 className="mt-4 text-sm font-semibold text-surface-900">{title}</h2>
      <p className="mt-1 max-w-md text-sm text-surface-500">{message}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

function ErrorState({ message, onRetry }) {
  return (
    <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
      <p>{message}</p>
      {onRetry && (
        <button
          type="button"
          className="mt-2 font-semibold underline"
          onClick={onRetry}
        >
          Try again
        </button>
      )}
    </div>
  );
}

function LoadingState({ label = "Loading records..." }) {
  return (
    <div className="rounded-xl border border-surface-200 bg-white px-6 py-14 text-center text-sm text-surface-500">
      {label}
    </div>
  );
}

function locationLabel(record) {
  return [record.city, record.region, record.country].filter(Boolean).join(", ");
}

export function EstatesPage() {
  const [estates, setEstates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadEstates() {
    setLoading(true);
    setError("");
    try {
      setEstates(await getAllRecords("/estates/"));
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load estates."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadEstates();
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Portfolio"
        title="Estates"
        description="Browse your developments and the properties managed within them."
      />
      {error && <ErrorState message={error} onRetry={loadEstates} />}
      {loading ? (
        <LoadingState label="Loading estates..." />
      ) : estates.length === 0 ? (
        <Card>
          <EmptyState
            icon={Building2}
            title="No estates yet"
            message="When estates are added to your organization, they will appear here."
          />
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {estates.map((estate) => (
            <Link
              key={estate.id}
              to={`/estates/${estate.id}`}
              className="group rounded-xl border border-surface-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-primary-200 hover:shadow-md"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-primary-50 text-primary-800">
                  <Building2 className="h-5 w-5" />
                </div>
                <StatusBadge value={estate.status} />
              </div>
              <h2 className="mt-5 text-lg font-semibold text-surface-950 group-hover:text-primary-800">
                {estate.name}
              </h2>
              <p className="mt-1 text-xs font-medium uppercase tracking-wide text-surface-400">
                {estate.reference_code}
              </p>
              {locationLabel(estate) && (
                <p className="mt-4 flex items-center gap-2 text-sm text-surface-500">
                  <MapPin className="h-4 w-4 shrink-0" />
                  <span>{locationLabel(estate)}</span>
                </p>
              )}
              <div className="mt-5 flex items-center justify-between border-t border-surface-100 pt-4 text-xs text-surface-500">
                <span>{getStatusLabel(estate.estate_type)}</span>
                <span className="flex items-center gap-1 font-semibold text-primary-800">
                  View estate <ArrowRight className="h-3.5 w-3.5" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export function EstateDetailPage() {
  const { estateId } = useParams();
  const navigate = useNavigate();
  const [estate, setEstate] = useState(null);
  const [properties, setProperties] = useState([]);
  const [buildings, setBuildings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadEstate() {
    setLoading(true);
    setError("");
    try {
      const [estateResponse, propertyRecords, buildingRecords] = await Promise.all([
        apiClient.get(`/estates/${estateId}/`),
        getAllRecords(`/properties/?estate=${estateId}`),
        getAllRecords(`/buildings/?estate=${estateId}`),
      ]);
      setEstate(getResponseData(estateResponse));
      setProperties(propertyRecords);
      setBuildings(buildingRecords);
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load estate details."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadEstate();
  }, [estateId]);

  if (loading) return <LoadingState label="Loading estate..." />;
  if (error) return <ErrorState message={error} onRetry={loadEstate} />;
  if (!estate) return <ErrorState message="This estate could not be found." />;

  return (
    <div className="space-y-6">
      <Link
        to="/estates"
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft className="h-4 w-4" /> All estates
      </Link>

      <div className="rounded-2xl bg-primary-950 px-6 py-7 text-white sm:px-8">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-200">
              {estate.reference_code} · {getStatusLabel(estate.estate_type)}
            </p>
            <h1 className="mt-2 text-2xl font-bold tracking-tight">{estate.name}</h1>
            <p className="mt-2 flex items-center gap-2 text-sm text-primary-100">
              <MapPin className="h-4 w-4" />
              {locationLabel(estate) || estate.location || "Location not provided"}
            </p>
          </div>
          <StatusBadge value={estate.status} />
        </div>
        {estate.description && (
          <p className="mt-5 max-w-3xl text-sm leading-6 text-primary-100">
            {estate.description}
          </p>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        {[
          ["Buildings", buildings.length],
          ["Properties", properties.length],
          ["Estate status", getStatusLabel(estate.status)],
        ].map(([label, value]) => (
          <Card key={label} className="p-5">
            <p className="text-xs font-medium text-surface-500">{label}</p>
            <p className="mt-2 text-2xl font-bold text-surface-950">{value}</p>
          </Card>
        ))}
      </div>

      <Card
        title="Properties in this estate"
        subtitle="Properties currently associated with this development."
        headerAction={
          <Button size="sm" onClick={() => navigate(`/properties/new?estate=${estate.id}`)}>
            <Plus className="h-4 w-4" /> Add property
          </Button>
        }
      >
        {properties.length === 0 ? (
          <EmptyState
            title="No properties in this estate"
            message="Add the first property to start building this estate's inventory."
            action={
              <Button onClick={() => navigate(`/properties/new?estate=${estate.id}`)}>
                <Plus className="h-4 w-4" /> Add property
              </Button>
            }
          />
        ) : (
          <div className="divide-y divide-surface-100">
            {properties.map((property) => (
              <Link
                key={property.id}
                to={`/properties/${property.id}`}
                className="flex items-center justify-between gap-4 py-4 first:pt-0 last:pb-0"
              >
                <div>
                  <p className="font-semibold text-surface-900">{property.property_name}</p>
                  <p className="mt-1 text-xs text-surface-500">
                    {property.property_reference} · {getStatusLabel(property.property_type)}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <StatusBadge value={property.occupancy_status} />
                  <ArrowRight className="h-4 w-4 text-surface-400" />
                </div>
              </Link>
            ))}
          </div>
        )}
      </Card>

      <Card title="Buildings" subtitle="Structures registered under this estate.">
        {buildings.length === 0 ? (
          <p className="text-sm text-surface-500">No buildings have been added to this estate.</p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {buildings.map((building) => (
              <div key={building.id} className="rounded-lg border border-surface-200 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-semibold text-surface-900">{building.name}</p>
                    <p className="mt-1 text-xs text-surface-500">{building.building_code}</p>
                  </div>
                  <StatusBadge value={building.status} />
                </div>
                <p className="mt-3 text-xs text-surface-500">
                  {building.number_of_floors} floors · {getStatusLabel(building.building_type)}
                </p>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

export function PropertiesPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [properties, setProperties] = useState([]);
  const [estates, setEstates] = useState([]);
  const [search, setSearch] = useState("");
  const [estateFilter, setEstateFilter] = useState("");
  const statusFilter = searchParams.get("occupancy_status") || "";
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadProperties() {
    setLoading(true);
    setError("");
    try {
      const [propertyRecords, estateRecords] = await Promise.all([
        getAllRecords("/properties/"),
        getAllRecords("/estates/"),
      ]);
      setProperties(propertyRecords);
      setEstates(estateRecords);
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load properties."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadProperties();
  }, []);

  const filteredProperties = useMemo(() => {
    const query = search.trim().toLowerCase();
    return properties.filter((property) => {
      const matchesSearch =
        !query ||
        [
          property.property_name,
          property.property_reference,
          property.address,
          property.city,
          property.estate_name,
        ].some((value) => value?.toLowerCase().includes(query));
      const matchesEstate = !estateFilter || property.estate === estateFilter;
      const matchesStatus = !statusFilter || property.occupancy_status === statusFilter;
      return matchesSearch && matchesEstate && matchesStatus;
    });
  }, [properties, search, estateFilter, statusFilter]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Portfolio"
        title="Properties"
        description="Manage property records, their status, and independently occupiable units."
        action={
          <Button onClick={() => navigate("/properties/new")}>
            <Plus className="h-4 w-4" /> Add property
          </Button>
        }
      />

      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-[minmax(220px,1fr)_220px_200px]">
          <label className="relative block">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search name, reference, location"
              className="w-full rounded-lg border border-surface-300 bg-white py-2.5 pl-9 pr-3 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
            />
          </label>
          <label className="relative">
            <span className="sr-only">Filter by estate</span>
            <select
              value={estateFilter}
              onChange={(event) => setEstateFilter(event.target.value)}
              className="w-full appearance-none rounded-lg border border-surface-300 bg-white px-3 py-2.5 pr-9 text-sm text-surface-700 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
            >
              <option value="">All estates</option>
              {estates.map((estate) => (
                <option key={estate.id} value={estate.id}>{estate.name}</option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
          </label>
          <label className="relative">
            <span className="sr-only">Filter by occupancy</span>
            <select
              value={statusFilter}
              onChange={(event) => {
                const nextParams = new URLSearchParams(searchParams);
                if (event.target.value) nextParams.set("occupancy_status", event.target.value);
                else nextParams.delete("occupancy_status");
                setSearchParams(nextParams, { replace: true });
              }}
              className="w-full appearance-none rounded-lg border border-surface-300 bg-white px-3 py-2.5 pr-9 text-sm text-surface-700 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
            >
              <option value="">All occupancy</option>
              {["VACANT", "OCCUPIED", "RESERVED", "NOT_APPLICABLE"].map((status) => (
                <option key={status} value={status}>{getStatusLabel(status)}</option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
          </label>
        </div>
      </Card>

      {error && <ErrorState message={error} onRetry={loadProperties} />}
      {loading ? (
        <LoadingState label="Loading properties..." />
      ) : filteredProperties.length === 0 ? (
        <Card>
          <EmptyState
            title={properties.length ? "No matching properties" : "No properties yet"}
            message={
              properties.length
                ? "Try changing the search or filters."
                : "Create your first property record to begin tracking your portfolio."
            }
            action={
              !properties.length && (
                <Button onClick={() => navigate("/properties/new")}>
                  <Plus className="h-4 w-4" /> Add property
                </Button>
              )
            }
          />
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filteredProperties.map((property) => (
            <Link
              key={property.id}
              to={`/properties/${property.id}`}
              className="group rounded-xl border border-surface-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-primary-200 hover:shadow-md"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-surface-100 text-primary-800">
                  <Home className="h-5 w-5" />
                </div>
                <StatusBadge value={property.occupancy_status} />
              </div>
              <h2 className="mt-4 text-base font-semibold text-surface-950 group-hover:text-primary-800">
                {property.property_name}
              </h2>
              <p className="mt-1 text-xs font-medium text-surface-500">
                {property.property_reference} · {getStatusLabel(property.property_type)}
              </p>
              <p className="mt-3 flex items-center gap-2 text-sm text-surface-500">
                <MapPin className="h-4 w-4 shrink-0" />
                <span className="truncate">
                  {property.estate_name || locationLabel(property) || "Standalone property"}
                </span>
              </p>
              <div className="mt-4 flex items-center justify-between border-t border-surface-100 pt-4 text-xs text-surface-500">
                <span>{getStatusLabel(property.status)}</span>
                <span className="flex items-center gap-1 font-semibold text-primary-800">
                  View details <ArrowRight className="h-3.5 w-3.5" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
      {!loading && filteredProperties.length > 0 && (
        <p className="text-right text-xs text-surface-500">
          Showing {filteredProperties.length} of {properties.length} properties
        </p>
      )}
    </div>
  );
}

export function PropertyDetailPage() {
  const { propertyId } = useParams();
  const [property, setProperty] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadProperty() {
    setLoading(true);
    setError("");
    try {
      const response = await apiClient.get(`/properties/${propertyId}/`);
      setProperty(getResponseData(response));
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load property details."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadProperty();
  }, [propertyId]);

  if (loading) return <LoadingState label="Loading property..." />;
  if (error) return <ErrorState message={error} onRetry={loadProperty} />;
  if (!property) return <ErrorState message="This property could not be found." />;

  return (
    <div className="space-y-6">
      <Link
        to="/properties"
        className="inline-flex items-center gap-2 text-sm font-medium text-surface-500 hover:text-primary-800"
      >
        <ArrowLeft className="h-4 w-4" /> All properties
      </Link>

      <div className="rounded-2xl bg-primary-950 px-6 py-7 text-white sm:px-8">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-200">
              {property.property_reference} · {getStatusLabel(property.property_type)}
            </p>
            <h1 className="mt-2 text-2xl font-bold tracking-tight">{property.property_name}</h1>
            <p className="mt-2 flex items-center gap-2 text-sm text-primary-100">
              <MapPin className="h-4 w-4" />
              {property.address || locationLabel(property) || "Location not provided"}
            </p>
          </div>
          <Link to={`/properties/${property.id}/edit`}>
            <Button variant="accent">Edit property</Button>
          </Link>
        </div>
        {property.description && (
          <p className="mt-5 max-w-3xl text-sm leading-6 text-primary-100">
            {property.description}
          </p>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Operational status", property.status],
          ["Listing status", property.listing_status],
          ["Occupancy status", property.occupancy_status],
          ["Bedrooms / bathrooms", `${property.bedrooms} / ${property.bathrooms}`],
        ].map(([label, value]) => (
          <Card key={label} className="p-5">
            <p className="text-xs font-medium text-surface-500">{label}</p>
            <p className="mt-2 text-lg font-semibold text-surface-950">
              {label.includes("status") ? getStatusLabel(value) : value}
            </p>
          </Card>
        ))}
      </div>

      <Card title="Property details" subtitle="Location and portfolio classification.">
        <dl className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[
            ["Estate", property.estate_name || "Standalone"],
            ["Building", property.building_name || "Not assigned"],
            ["Property type", getStatusLabel(property.property_type)],
            ["Floor area", property.floor_area ? `${property.floor_area} m²` : "Not provided"],
            ["Plot size", property.plot_size ? `${property.plot_size} m²` : "Not provided"],
            ["Location", locationLabel(property) || "Not provided"],
          ].map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs font-medium text-surface-500">{label}</dt>
              <dd className="mt-1 text-sm font-medium text-surface-900">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>

      <PropertyUnitsPanel property={property} />
    </div>
  );
}
