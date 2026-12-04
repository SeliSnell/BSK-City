import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  Banknote,
  Building2,
  CalendarClock,
  Home,
  RefreshCw,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Link } from "react-router-dom";
import apiClient from "../../api/client";
import { Badge } from "../../components/common/Badge";
import { Button } from "../../components/common/Button";
import { Card } from "../../components/common/Card";
import { useAuth } from "../../contexts/AuthContext";
import { useOrganization } from "../../contexts/OrganizationContext";
import {
  getAllRecords,
  getApiErrorMessage,
  getStatusLabel,
} from "../../utils/propertyData";
import { formatCurrency, formatDate } from "../../utils/formatters";

const OCCUPANCY_COLORS = ["#047857", "#d97706", "#94a3b8"];
const MONTHS_TO_SHOW = 6;

function monthKey(date) {
  return date.slice(0, 7);
}

function getLastMonths(count, asOfDate) {
  const [year, month] = asOfDate.split("-").map(Number);
  return Array.from({ length: count }, (_, index) => {
    const date = new Date(year, month - 1 - (count - index - 1), 1);
    return {
      key: `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`,
      label: date.toLocaleDateString("en-GB", { month: "short" }),
    };
  });
}

function getMonthsInRange(startDate, endDate) {
  const [startYear, startMonth] = startDate.split("-").map(Number);
  const [endYear, endMonth] = endDate.split("-").map(Number);
  const months = [];
  const cursor = new Date(startYear, startMonth - 1, 1);
  const end = new Date(endYear, endMonth - 1, 1);
  while (cursor <= end) {
    months.push({
      key: `${cursor.getFullYear()}-${String(cursor.getMonth() + 1).padStart(2, "0")}`,
      label: cursor.toLocaleDateString("en-GB", { month: "short", year: "2-digit" }),
    });
    cursor.setMonth(cursor.getMonth() + 1);
  }
  return months;
}

function buildRentCollectionData(charges, payments, asOfDate, dateFrom, dateTo) {
  const months =
    dateFrom && dateTo
      ? getMonthsInRange(dateFrom, dateTo)
      : getLastMonths(MONTHS_TO_SHOW, asOfDate);
  const monthData = new Map(
    months.map((month) => [month.key, { ...month, billed: 0, collected: 0 }])
  );
  const rangeStart = dateFrom || `${months[0].key}-01`;
  const rangeEnd = dateTo || asOfDate;

  charges.forEach((charge) => {
    if (
      charge.charge_type === "RENT" &&
      charge.due_date >= rangeStart &&
      charge.due_date <= rangeEnd
    ) {
      const month = monthData.get(monthKey(charge.due_date));
      if (month) month.billed += Number(charge.amount);
    }
  });

  payments.forEach((payment) => {
    if (
      payment.payment_status === "COMPLETED" &&
      payment.payment_date >= rangeStart &&
      payment.payment_date <= rangeEnd
    ) {
      const month = monthData.get(monthKey(payment.payment_date));
      if (month) month.collected += Number(payment.amount);
    }
  });

  return months.map((month) => monthData.get(month.key));
}

function occupancyData(occupied, vacant, total) {
  const other = Math.max(total - occupied - vacant, 0);
  return [
    { name: "Occupied", value: occupied },
    { name: "Vacant", value: vacant },
    { name: "Other", value: other },
  ].filter((entry) => entry.value > 0);
}

function DashboardError({ message, onRetry }) {
  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 sm:flex-row sm:items-center sm:justify-between"
    >
      <span>{message}</span>
      <Button variant="outline" size="sm" onClick={onRetry}>
        <RefreshCw className="h-3.5 w-3.5" />
        Try again
      </Button>
    </div>
  );
}

function MetricCard({ label, value, detail, icon: Icon, tone = "primary", to }) {
  const tones = {
    primary: "bg-primary-50 text-primary-800",
    green: "bg-emerald-50 text-emerald-700",
    amber: "bg-amber-50 text-amber-700",
    blue: "bg-sky-50 text-sky-700",
  };
  const content = (
    <Card className="h-full">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium text-surface-500">{label}</p>
          <p className="mt-2 truncate text-2xl font-bold tracking-tight text-surface-950">
            {value}
          </p>
          <p className="mt-1 text-[11px] text-surface-500">{detail}</p>
        </div>
        <div className={`rounded-lg p-2.5 ${tones[tone]}`}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
    </Card>
  );
  return to ? (
    <Link
      to={to}
      aria-label={`${label}: ${value}. View matching records.`}
      className="block rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-600 focus-visible:ring-offset-2"
    >
      {content}
    </Link>
  ) : (
    content
  );
}

function ChartEmptyState({ message }) {
  return (
    <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-surface-200 px-6 text-center text-sm text-surface-500">
      {message}
    </div>
  );
}

function OccupancyChart({ title, data, total, unitLabel, filterable = false }) {
  return (
    <Card title={title} subtitle={`Current status by ${unitLabel.toLowerCase()}.`}>
      {!total ? (
        <ChartEmptyState message={`No ${unitLabel.toLowerCase()} are registered yet.`} />
      ) : (
        <div className="grid items-center gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(110px,0.8fr)]">
          <div className="h-56 min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={55}
                  outerRadius={82}
                  paddingAngle={3}
                  stroke="none"
                >
                  {data.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={
                        entry.name === "Occupied"
                          ? OCCUPANCY_COLORS[0]
                          : entry.name === "Vacant"
                            ? OCCUPANCY_COLORS[1]
                            : OCCUPANCY_COLORS[2]
                      }
                    />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="space-y-3">
            <p className="text-2xl font-bold text-surface-950">{total}</p>
            <p className="-mt-3 text-xs text-surface-500">Total {unitLabel.toLowerCase()}</p>
            {[
              ["Occupied", OCCUPANCY_COLORS[0]],
              ["Vacant", OCCUPANCY_COLORS[1]],
              ["Other", OCCUPANCY_COLORS[2]],
            ].map(([label, color]) => {
              const value = data.find((entry) => entry.name === label)?.value || 0;
              const status =
                label === "Occupied" ? "OCCUPIED" : label === "Vacant" ? "VACANT" : null;
              const item = (
                <>
                  <span className="flex items-center gap-2 text-surface-600">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color }} />
                    {label}
                  </span>
                  <span className="font-semibold tabular-nums text-surface-900">{value}</span>
                </>
              );
              return status && filterable ? (
                <Link
                  key={label}
                  to={`/properties?occupancy_status=${status}`}
                  aria-label={`View ${value} ${label.toLowerCase()} ${unitLabel.toLowerCase()}`}
                  className="flex items-center justify-between gap-3 rounded text-xs hover:text-primary-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-600"
                >
                  {item}
                </Link>
              ) : (
                <div key={label} className="flex items-center justify-between gap-3 text-xs">
                  {item}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </Card>
  );
}

function CurrencyTooltip({ active, payload, label, currency }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-surface-200 bg-white px-3 py-2 shadow-lg">
      <p className="mb-1 text-xs font-semibold text-surface-800">{label}</p>
      {payload.map((entry) => (
        <p key={entry.dataKey} className="text-xs" style={{ color: entry.color }}>
          {entry.name}: {formatCurrency(entry.value, currency)}
        </p>
      ))}
    </div>
  );
}

function PaymentStatusBadge({ status }) {
  const variant =
    status === "COMPLETED"
      ? "success"
      : status === "REVERSED" || status === "FAILED"
        ? "danger"
        : status === "PENDING"
          ? "warning"
          : "default";
  return <Badge variant={variant}>{getStatusLabel(status)}</Badge>;
}

const PROPERTY_TYPES = [
  ["HOUSE", "House"],
  ["APARTMENT", "Apartment"],
  ["OFFICE", "Office"],
  ["SHOP", "Shop"],
  ["WAREHOUSE", "Warehouse"],
  ["COMMERCIAL_SPACE", "Commercial Space"],
  ["LAND_PLOT", "Land Plot"],
  ["OTHER", "Other"],
];

const TENANCY_STATUSES = [
  ["ALL", "All statuses"],
  ["DRAFT", "Draft"],
  ["PENDING_APPROVAL", "Pending approval"],
  ["PENDING_ACTIVATION", "Pending activation"],
  ["ACTIVE", "Active"],
  ["EXPIRED", "Expired"],
  ["TERMINATED", "Terminated"],
  ["CANCELLED", "Cancelled"],
];

export function ManagementDashboardPage() {
  const { user } = useAuth();
  const { activeOrg, activeMembership } = useOrganization();
  const [stats, setStats] = useState(null);
  const [tenancies, setTenancies] = useState([]);
  const [payments, setPayments] = useState([]);
  const [charges, setCharges] = useState([]);
  const [estates, setEstates] = useState([]);
  const [selectedCurrency, setSelectedCurrency] = useState("");
  const [estateFilter, setEstateFilter] = useState("");
  const [propertyTypeFilter, setPropertyTypeFilter] = useState("");
  const [tenancyStatusFilter, setTenancyStatusFilter] = useState("ALL");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const dashboardRequestId = useRef(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const canViewFinancials =
    user?.is_superuser ||
    ["ORG_ADMIN", "FINANCE_OFFICER", "SUPER_ADMIN"].includes(activeMembership?.role);
  const dateRangeActive = Boolean(dateFrom && dateTo);

  const loadDashboard = useCallback(async () => {
    const requestId = ++dashboardRequestId.current;
    if (dateFrom && dateTo && dateFrom > dateTo) {
      setLoading(false);
      setError("The date range end must be on or after its start.");
      return;
    }
    if (!activeOrg?.id) {
      setLoading(false);
      setStats(null);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const filterParams = {};
      if (estateFilter) filterParams.estate_id = estateFilter;
      if (propertyTypeFilter) filterParams.property_type = propertyTypeFilter;
      if (tenancyStatusFilter !== "ALL") {
        filterParams.tenancy_status = tenancyStatusFilter;
      }
      if (dateFrom && dateTo) {
        filterParams.date_from = dateFrom;
        filterParams.date_to = dateTo;
      }
      const tenancyEndpoint =
        tenancyStatusFilter === "ALL"
          ? "/tenancies/"
          : `/tenancies/?status=${encodeURIComponent(tenancyStatusFilter)}`;
      const [statsResponse, tenancyRecords, estateRecords, propertyRecords] = await Promise.all([
        apiClient.get("/reports/dashboard/", { params: filterParams }),
        getAllRecords(tenancyEndpoint),
        getAllRecords("/estates/"),
        getAllRecords("/properties/"),
      ]);
      if (requestId !== dashboardRequestId.current) return;
      const dashboardStats = statsResponse?.data;
      if (!dashboardStats) {
        throw new Error("The dashboard statistics response was incomplete.");
      }

      let paymentRecords = [];
      let chargeRecords = [];
      if (dashboardStats.financial_metrics_available && canViewFinancials) {
        [paymentRecords, chargeRecords] = await Promise.all([
          getAllRecords("/payments/"),
          getAllRecords("/charges/"),
        ]);
      }
      if (requestId !== dashboardRequestId.current) return;

      setStats(dashboardStats);
      const matchingPropertyIds = new Set(
        propertyRecords
          .filter(
            (property) =>
              (!estateFilter || property.estate === estateFilter) &&
              (!propertyTypeFilter || property.property_type === propertyTypeFilter)
          )
          .map((property) => property.id)
      );
      setTenancies(
        tenancyRecords.filter((tenancy) => matchingPropertyIds.has(tenancy.property))
      );
      setEstates(estateRecords);
      setPayments(paymentRecords);
      setCharges(chargeRecords);
      const availableCurrencies = (dashboardStats.financials_by_currency || []).map(
        (summary) => summary.currency
      );
      setSelectedCurrency((current) =>
        availableCurrencies.includes(current)
          ? current
          : availableCurrencies.includes(activeOrg.currency)
            ? activeOrg.currency
            : availableCurrencies[0] || ""
      );
    } catch (requestError) {
      if (requestId !== dashboardRequestId.current) return;
      setError(
        getApiErrorMessage(requestError, "Unable to load management dashboard data.")
      );
    } finally {
      if (requestId === dashboardRequestId.current) setLoading(false);
    }
  }, [
    activeOrg?.currency,
    activeOrg?.id,
    canViewFinancials,
    dateFrom,
    dateTo,
    estateFilter,
    propertyTypeFilter,
    tenancyStatusFilter,
  ]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const expiringTenancies = useMemo(() => {
    if (!stats?.as_of_date) return [];
    const startDate = dateRangeActive ? dateFrom : stats.as_of_date;
    const endDate = dateRangeActive
      ? new Date(`${dateTo}T00:00:00`)
      : new Date(`${stats.as_of_date}T00:00:00`);
    if (!dateRangeActive) endDate.setDate(endDate.getDate() + stats.tenancy_expiry_window_days);
    const lastDate = [
      endDate.getFullYear(),
      String(endDate.getMonth() + 1).padStart(2, "0"),
      String(endDate.getDate()).padStart(2, "0"),
    ].join("-");
    return tenancies
      .filter(
        (tenancy) =>
          tenancy.status === "ACTIVE" &&
          tenancy.end_date &&
          tenancy.end_date >= startDate &&
          tenancy.end_date <= lastDate
      )
      .sort((a, b) => a.end_date.localeCompare(b.end_date));
  }, [dateFrom, dateRangeActive, dateTo, stats, tenancies]);

  const financialSummary = (stats?.financials_by_currency || []).find(
    (summary) => summary.currency === selectedCurrency
  );
  const scopedTenancyIds = useMemo(
    () => new Set(tenancies.map((tenancy) => tenancy.id)),
    [tenancies]
  );
  const scopedCharges = useMemo(
    () => charges.filter((charge) => scopedTenancyIds.has(charge.tenancy)),
    [charges, scopedTenancyIds]
  );
  const scopedPayments = useMemo(
    () => payments.filter((payment) => scopedTenancyIds.has(payment.tenancy)),
    [payments, scopedTenancyIds]
  );
  const rentCollectionData = useMemo(
    () =>
      buildRentCollectionData(
        scopedCharges.filter((charge) => charge.currency === selectedCurrency),
        scopedPayments.filter((payment) => payment.currency === selectedCurrency),
        stats?.as_of_date || new Date().toISOString().slice(0, 10),
        dateRangeActive ? dateFrom : "",
        dateRangeActive ? dateTo : ""
      ),
    [dateFrom, dateRangeActive, dateTo, scopedCharges, scopedPayments, selectedCurrency, stats?.as_of_date]
  );
  const recentPayments = useMemo(
    () =>
      scopedPayments
        .filter(
          (payment) =>
            (!dateRangeActive ||
              (payment.payment_date >= dateFrom && payment.payment_date <= dateTo))
        )
        .sort((a, b) =>
          `${b.payment_date}${b.created_at}`.localeCompare(
            `${a.payment_date}${a.created_at}`
          )
        )
        .slice(0, 5),
    [dateFrom, dateRangeActive, dateTo, scopedPayments]
  );
  const propertyOccupancy = stats
    ? occupancyData(
        stats.occupied_properties,
        stats.vacant_properties,
        stats.total_properties
      )
    : [];
  const unitOccupancy = stats
    ? occupancyData(stats.occupied_units, stats.vacant_units, stats.total_units)
    : [];
  const expiringEndDate = stats?.as_of_date
    ? new Date(`${stats.as_of_date}T00:00:00`)
    : null;
  if (expiringEndDate) {
    expiringEndDate.setDate(expiringEndDate.getDate() + stats.tenancy_expiry_window_days);
  }
  const expiringEndDateParam = expiringEndDate
    ? [
        expiringEndDate.getFullYear(),
        String(expiringEndDate.getMonth() + 1).padStart(2, "0"),
        String(expiringEndDate.getDate()).padStart(2, "0"),
      ].join("-")
    : "";
  const tenancyExpiryUrl = `/tenancies?status=ACTIVE&ends_after=${stats?.as_of_date || ""}&ends_before=${expiringEndDateParam}`;
  const rentBilledUrl = `/payments?tab=charges&charge_type=RENT&due_after=${stats?.financial_period_start || ""}&due_before=${stats?.financial_period_end || ""}&currency=${encodeURIComponent(selectedCurrency)}`;
  const paymentsReceivedUrl = `/payments?tab=payments&payment_after=${stats?.financial_period_start || ""}&payment_before=${stats?.financial_period_end || ""}&currency=${encodeURIComponent(selectedCurrency)}`;
  const outstandingUrl = `/payments?tab=charges&outstanding=1&currency=${encodeURIComponent(selectedCurrency)}`;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-700">
            {activeOrg?.name || "Organization"}
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-surface-950">
            Management Dashboard
          </h1>
          <p className="mt-1 text-sm text-surface-500">
            Portfolio occupancy, tenancy activity, and rent collection at a glance.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {stats?.as_of_date && (
            <span className="text-xs text-surface-500">
              As of {formatDate(stats.as_of_date)}
            </span>
          )}
          <Button variant="secondary" size="sm" onClick={loadDashboard} loading={loading}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>
      </div>

      {error && <DashboardError message={error} onRetry={loadDashboard} />}

      {loading && !stats ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }, (_, index) => (
            <div
              key={index}
              className="h-28 animate-pulse rounded-xl border border-surface-200 bg-white"
            />
          ))}
        </div>
      ) : stats ? (
        <>
          <Card
            title="Dashboard filters"
            subtitle="Estate, property type, and tenancy status filter portfolio metrics. Date range filters financial totals and tenancy expirations."
          >
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
              <label className="block space-y-1">
                <span className="block text-xs font-medium text-surface-700">Estate</span>
                <select
                  value={estateFilter}
                  onChange={(event) => setEstateFilter(event.target.value)}
                  className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900"
                >
                  <option value="">All estates</option>
                  {estates.map((estate) => (
                    <option key={estate.id} value={estate.id}>{estate.name}</option>
                  ))}
                </select>
              </label>
              <label className="block space-y-1">
                <span className="block text-xs font-medium text-surface-700">Property type</span>
                <select
                  value={propertyTypeFilter}
                  onChange={(event) => setPropertyTypeFilter(event.target.value)}
                  className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900"
                >
                  <option value="">All property types</option>
                  {PROPERTY_TYPES.map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>
              <label className="block space-y-1">
                <span className="block text-xs font-medium text-surface-700">Tenancy status</span>
                <select
                  value={tenancyStatusFilter}
                  onChange={(event) => setTenancyStatusFilter(event.target.value)}
                  className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900"
                >
                  {TENANCY_STATUSES.map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>
              <label className="block space-y-1">
                <span className="block text-xs font-medium text-surface-700">From</span>
                <input
                  type="date"
                  value={dateFrom}
                  onChange={(event) => setDateFrom(event.target.value)}
                  className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900"
                />
              </label>
              <label className="block space-y-1">
                <span className="block text-xs font-medium text-surface-700">To</span>
                <input
                  type="date"
                  value={dateTo}
                  onChange={(event) => setDateTo(event.target.value)}
                  className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900"
                />
              </label>
            </div>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-surface-500">
                {!dateFrom && !dateTo
                  ? "Financial totals default to the current month; the chart shows the last six months."
                  : Boolean(dateFrom) !== Boolean(dateTo)
                    ? "Select both dates to apply a date range."
                    : "Financial totals and the chart use the selected date range."}
              </p>
              {(estateFilter || propertyTypeFilter || tenancyStatusFilter !== "ALL" || dateFrom || dateTo) && (
                <button
                  type="button"
                  onClick={() => {
                    setEstateFilter("");
                    setPropertyTypeFilter("");
                    setTenancyStatusFilter("ALL");
                    setDateFrom("");
                    setDateTo("");
                  }}
                  className="text-xs font-semibold text-primary-800 hover:text-primary-950"
                >
                  Clear filters
                </button>
              )}
            </div>
          </Card>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <MetricCard
              label="Properties"
              value={stats.total_properties}
              detail={`${stats.total_estates} ${stats.total_estates === 1 ? "estate" : "estates"} · ${stats.total_units} ${stats.total_units === 1 ? "unit" : "units"}`}
              icon={Building2}
              tone="primary"
              to="/properties"
            />
            <MetricCard
              label="Occupied properties"
              value={stats.occupied_properties}
              detail={`${stats.vacant_properties} vacant`}
              icon={Home}
              tone="green"
              to="/properties?occupancy_status=OCCUPIED"
            />
            <MetricCard
              label={tenancyStatusFilter === "ALL" ? "Active tenancies" : `${getStatusLabel(tenancyStatusFilter)} tenancies`}
              value={stats.matching_tenancies}
              detail="Agreements matching the selected status"
              icon={Users}
              tone="blue"
              to="/tenancies?status=ACTIVE"
            />
            <MetricCard
              label={
                dateRangeActive
                  ? "Tenancies ending in date range"
                  : `Expiring in ${stats.tenancy_expiry_window_days} days`
              }
              value={stats.expiring_tenancies}
              detail="Active agreements ending soon"
              icon={CalendarClock}
              tone="amber"
              to={tenancyExpiryUrl}
            />
            {stats.financial_metrics_available && financialSummary && (
              <>
                <MetricCard
                  label="Rent billed this month"
                  value={formatCurrency(financialSummary.rent_billed, selectedCurrency)}
                  detail={`${formatDate(stats.financial_period_start)} – ${formatDate(stats.financial_period_end)}`}
                  icon={Banknote}
                  tone="blue"
                  to={rentBilledUrl}
                />
                <MetricCard
                  label="Payments received this month"
                  value={formatCurrency(financialSummary.payments_received, selectedCurrency)}
                  detail={`Completed payments · ${selectedCurrency}`}
                  icon={Banknote}
                  tone="green"
                  to={paymentsReceivedUrl}
                />
                <MetricCard
                  label="Outstanding balance"
                  value={formatCurrency(financialSummary.outstanding_balance, selectedCurrency)}
                  detail={`Current charges · ${selectedCurrency}`}
                  icon={Banknote}
                  tone="amber"
                  to={outstandingUrl}
                />
              </>
            )}
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <OccupancyChart
              title="Property occupancy"
              data={propertyOccupancy}
              total={stats.total_properties}
              unitLabel="Properties"
              filterable
            />
            <OccupancyChart
              title="Unit occupancy"
              data={unitOccupancy}
              total={stats.total_units}
              unitLabel="Units"
            />
          </div>

          {stats.financial_metrics_available ? (
            <Card
              title="Rent collection"
            subtitle={
              dateRangeActive
                ? `Rent billed and completed payments from ${formatDate(dateFrom)} to ${formatDate(dateTo)}.`
                : `Rent billed and completed payments received over the last ${MONTHS_TO_SHOW} months.`
            }
              headerAction={
                <label className="flex items-center gap-2 text-xs text-surface-600">
                  <span>Currency</span>
                  <select
                    className="rounded-md border border-surface-300 bg-white px-2 py-1.5 text-xs text-surface-900"
                    value={selectedCurrency}
                    onChange={(event) => setSelectedCurrency(event.target.value)}
                    aria-label="Rent chart currency"
                  >
                    {(stats.financials_by_currency || []).map((summary) => (
                      <option key={summary.currency} value={summary.currency}>
                        {summary.currency}
                      </option>
                    ))}
                  </select>
                </label>
              }
            >
              {rentCollectionData.some((month) => month.billed || month.collected) ? (
                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={rentCollectionData} margin={{ top: 8, right: 12, left: 8, bottom: 0 }}>
                      <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fontSize: 12 }} />
                      <YAxis
                        tickLine={false}
                        axisLine={false}
                        width={72}
                        tick={{ fontSize: 11 }}
                        tickFormatter={(value) =>
                          new Intl.NumberFormat("en", {
                            notation: "compact",
                            maximumFractionDigits: 1,
                          }).format(value)
                        }
                      />
                      <Tooltip content={<CurrencyTooltip currency={selectedCurrency} />} />
                      <Legend />
                      <Bar dataKey="billed" name="Rent billed" fill="#0f766e" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="collected" name="Payments received" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <ChartEmptyState message="No billed rent or completed payments are recorded for this period." />
              )}
            </Card>
          ) : (
            <div className="flex items-start gap-3 rounded-xl border border-surface-200 bg-white p-4 text-sm text-surface-600">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-surface-400" />
              <p>Financial dashboard metrics are available to organization administrators and finance officers.</p>
            </div>
          )}

          <div className="grid gap-6 xl:grid-cols-2">
            {stats.financial_metrics_available && (
              <Card
                title="Recent payments"
                subtitle="Latest payments recorded in this organization."
                headerAction={
                  <Link
                    to="/payments?tab=payments"
                    className="text-xs font-semibold text-primary-800 hover:text-primary-950"
                  >
                    View payments
                  </Link>
                }
              >
                {recentPayments.length ? (
                  <div className="divide-y divide-surface-100">
                    {recentPayments.map((payment) => (
                      <div
                        key={payment.id}
                        className="flex flex-col gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-surface-900">
                            {payment.tenant_name || "Tenant"}
                          </p>
                          <p className="mt-0.5 truncate text-xs text-surface-500">
                            {payment.payment_reference} · {getStatusLabel(payment.payment_method)}
                          </p>
                        </div>
                        <div className="flex items-center justify-between gap-3 sm:justify-end">
                          <span className="whitespace-nowrap text-xs text-surface-500">
                            {formatDate(payment.payment_date)}
                          </span>
                          <span className="whitespace-nowrap text-sm font-semibold text-surface-900">
                            {formatCurrency(payment.amount, payment.currency)}
                          </span>
                          <PaymentStatusBadge status={payment.payment_status} />
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <ChartEmptyState message="No payments have been recorded yet." />
                )}
              </Card>
            )}

            <Card
              title="Upcoming tenancy expirations"
              subtitle={`Active agreements ending within ${stats.tenancy_expiry_window_days} days.`}
              headerAction={
                <Link
                  to={tenancyExpiryUrl}
                  className="text-xs font-semibold text-primary-800 hover:text-primary-950"
                >
                  View tenancies
                </Link>
              }
            >
              {expiringTenancies.length ? (
                <div className="divide-y divide-surface-100">
                  {expiringTenancies.slice(0, 6).map((tenancy) => (
                    <div
                      key={tenancy.id}
                      className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
                    >
                      <Link
                        to={`/tenancies/${tenancy.id}`}
                        className="flex w-full items-center justify-between gap-3 rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-600"
                      >
                        <div className="min-w-0 text-left">
                          <p className="truncate text-sm font-medium text-surface-900">
                            {tenancy.tenant_name}
                          </p>
                          <p className="mt-0.5 truncate text-xs text-surface-500">
                            {tenancy.agreement_reference} · {tenancy.property_reference}
                            {tenancy.property_unit_reference
                              ? ` / ${tenancy.property_unit_reference}`
                              : ""}
                          </p>
                        </div>
                        <div className="shrink-0 text-right">
                          <p className="text-xs font-semibold text-amber-700">
                            {formatDate(tenancy.end_date)}
                          </p>
                          <p className="mt-0.5 text-[11px] text-surface-500">
                            {Math.max(
                              Math.ceil(
                                (new Date(`${tenancy.end_date}T00:00:00`) -
                                  new Date(`${stats.as_of_date}T00:00:00`)) /
                                  86400000
                              ),
                              0
                            )}{" "}
                            days
                          </p>
                        </div>
                      </Link>
                    </div>
                  ))}
                </div>
              ) : (
                <ChartEmptyState message="No active tenancies are due to expire in this period." />
              )}
            </Card>
          </div>

          {!stats.maintenance_tracking_available && (
            <p className="text-xs text-surface-500">
              Maintenance counts will appear when maintenance request tracking is implemented.
            </p>
          )}
        </>
      ) : (
        !error && (
          <Card>
            <div className="py-12 text-center text-sm text-surface-500">
              Select an organization to view its dashboard.
            </div>
          </Card>
        )
      )}
    </div>
  );
}
