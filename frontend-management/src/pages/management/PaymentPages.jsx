import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowDownToLine,
  Banknote,
  CreditCard,
  FileText,
  Wallet,
} from "lucide-react";
import apiClient from "../../api/client";
import { Badge } from "../../components/common/Badge";
import { Button } from "../../components/common/Button";
import { Card } from "../../components/common/Card";
import { Input } from "../../components/common/Input";
import { useSearchParams } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import { useOrganization } from "../../contexts/OrganizationContext";
import {
  getAllRecords,
  getApiErrorMessage,
  getStatusLabel,
} from "../../utils/propertyData";
import { formatCurrency, formatDate } from "../../utils/formatters";

const TABS = [
  { id: "charges", label: "Charges", icon: FileText },
  { id: "payments", label: "Payment history", icon: Banknote },
  { id: "allocations", label: "Allocations", icon: Wallet },
];

const PAYMENT_METHODS = [
  ["CASH", "Cash"],
  ["MOBILE_MONEY", "Mobile Money"],
  ["BANK_TRANSFER", "Bank transfer"],
  ["OTHER", "Other"],
];

const selectClassName =
  "w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-100";

function todayAsDateInput() {
  const date = new Date();
  const localDate = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return localDate.toISOString().slice(0, 10);
}

function toMinorUnits(value) {
  return Math.round(Number(value || 0) * 100);
}

function StatusBadge({ status }) {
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

function EmptyTable({ columns, message }) {
  return (
    <tr>
      <td colSpan={columns} className="px-4 py-10 text-center text-sm text-surface-500">
        {message}
      </td>
    </tr>
  );
}

function DataTable({ children, headers }) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-surface-100 text-left text-sm">
        <thead className="bg-surface-50 text-xs font-semibold uppercase tracking-wide text-surface-500">
          <tr>
            {headers.map((header) => (
              <th key={header} className="px-4 py-3">{header}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-surface-100 bg-white">{children}</tbody>
      </table>
    </div>
  );
}

function PageMessage({ children, variant = "error" }) {
  const style =
    variant === "success"
      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
      : "border-rose-200 bg-rose-50 text-rose-800";
  return (
    <div role={variant === "error" ? "alert" : "status"} className={`rounded-lg border p-3 text-sm ${style}`}>
      {children}
    </div>
  );
}

export function PaymentPages() {
  const { user } = useAuth();
  const { activeOrg, activeMembership } = useOrganization();
  const canManagePayments =
    user?.is_superuser ||
    ["ORG_ADMIN", "FINANCE_OFFICER"].includes(activeMembership?.role);
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = TABS.some(({ id }) => id === searchParams.get("tab"))
    ? searchParams.get("tab")
    : "charges";
  const [records, setRecords] = useState({
    charges: [],
    payments: [],
    allocations: [],
    tenancies: [],
  });
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState("");
  const [actionError, setActionError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [receiptLoadingId, setReceiptLoadingId] = useState("");
  const [paymentForm, setPaymentForm] = useState({
    tenancy: "",
    amount: "",
    payment_method: "CASH",
    payment_date: todayAsDateInput(),
    transaction_reference: "",
    notes: "",
  });
  const [allocationForm, setAllocationForm] = useState({
    payment: "",
    charge: "",
    allocated_amount: "",
  });

  const loadRecords = useCallback(async () => {
    if (!canManagePayments || !activeOrg?.id) {
      setLoading(false);
      return;
    }

    setLoading(true);
    setPageError("");
    try {
      const [charges, payments, allocations, tenancies] = await Promise.all([
        getAllRecords("/balances/charges/"),
        getAllRecords("/payments/"),
        getAllRecords("/payment-allocations/"),
        getAllRecords("/tenancies/?status=ACTIVE"),
      ]);
      setRecords({ charges, payments, allocations, tenancies });
    } catch (error) {
      setPageError(getApiErrorMessage(error, "Unable to load payment records."));
    } finally {
      setLoading(false);
    }
  }, [activeOrg?.id, canManagePayments]);

  useEffect(() => {
    loadRecords();
  }, [loadRecords]);

  const allocatedByPayment = useMemo(() => {
    const totals = new Map();
    records.allocations.forEach((allocation) => {
      const total = totals.get(allocation.payment) || 0;
      totals.set(
        allocation.payment,
        total + toMinorUnits(allocation.allocated_amount)
      );
    });
    return totals;
  }, [records.allocations]);

  const availablePayments = useMemo(
    () =>
      records.payments.filter((payment) => {
        const remaining =
          toMinorUnits(payment.amount) -
          (allocatedByPayment.get(payment.id) || 0);
        return payment.payment_status === "COMPLETED" && remaining > 0;
      }),
    [allocatedByPayment, records.payments]
  );

  const selectedPayment = availablePayments.find(
    (payment) => payment.id === allocationForm.payment
  );
  const candidateCharges = records.charges.filter(
    (charge) =>
      Number(charge.outstanding_balance) > 0 &&
      (!selectedPayment || charge.tenancy_id === selectedPayment.tenancy)
  );
  const selectedCharge = candidateCharges.find(
    (charge) => charge.charge_id === allocationForm.charge
  );
  const filteredCharges = records.charges.filter((charge) => {
    const type = searchParams.get("charge_type");
    const currency = searchParams.get("currency");
    const dueAfter = searchParams.get("due_after");
    const dueBefore = searchParams.get("due_before");
    const outstandingOnly = searchParams.get("outstanding") === "1";
    return (
      (!type || charge.charge_type === type) &&
      (!currency || charge.currency === currency) &&
      (!dueAfter || charge.due_date >= dueAfter) &&
      (!dueBefore || charge.due_date <= dueBefore) &&
      (!outstandingOnly || Number(charge.outstanding_balance) > 0)
    );
  });
  const filteredPayments = records.payments.filter((payment) => {
    const currency = searchParams.get("currency");
    const paymentAfter = searchParams.get("payment_after");
    const paymentBefore = searchParams.get("payment_before");
    return (
      (!currency || payment.currency === currency) &&
      (!paymentAfter || payment.payment_date >= paymentAfter) &&
      (!paymentBefore || payment.payment_date <= paymentBefore)
    );
  });

  function setActiveTab(tab) {
    const nextParams = new URLSearchParams(searchParams);
    nextParams.set("tab", tab);
    setSearchParams(nextParams, { replace: true });
  }

  function clearDashboardFilters() {
    const tab = activeTab;
    setSearchParams(tab === "charges" ? {} : { tab }, { replace: true });
  }

  const hasDashboardFilters = [
    "charge_type",
    "due_after",
    "due_before",
    "outstanding",
    "payment_after",
    "payment_before",
    "currency",
  ].some((key) => searchParams.has(key));

  const handlePaymentSubmit = async (event) => {
    event.preventDefault();
    setActionError("");
    setSuccessMessage("");
    setSubmitting(true);
    try {
      await apiClient.post("/payments/", paymentForm);
      setPaymentForm({
        tenancy: "",
        amount: "",
        payment_method: "CASH",
        payment_date: todayAsDateInput(),
        transaction_reference: "",
        notes: "",
      });
      setSuccessMessage("Payment recorded successfully.");
      await loadRecords();
    } catch (error) {
      setActionError(getApiErrorMessage(error, "Unable to record the payment."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleAllocationSubmit = async (event) => {
    event.preventDefault();
    setActionError("");
    setSuccessMessage("");
    setSubmitting(true);
    try {
      await apiClient.post("/payment-allocations/", allocationForm);
      setAllocationForm({ payment: "", charge: "", allocated_amount: "" });
      setSuccessMessage("Payment allocation recorded successfully.");
      await loadRecords();
    } catch (error) {
      setActionError(getApiErrorMessage(error, "Unable to allocate the payment."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleReceiptDownload = async (payment) => {
    setActionError("");
    setSuccessMessage("");
    setReceiptLoadingId(payment.id);
    try {
      const receiptResponse = await apiClient.post("/receipts/", {
        payment: payment.id,
      });
      const receiptId = receiptResponse?.data?.id;
      if (!receiptId) {
        throw new Error("The receipt service returned an incomplete response.");
      }
      const pdf = await apiClient.get(
        `/receipts/${receiptId}/download/`,
        { responseType: "blob" }
      );
      const downloadUrl = window.URL.createObjectURL(pdf);
      const link = document.createElement("a");
      link.href = downloadUrl;
      link.download = `${receiptResponse.data.receipt_number || payment.payment_reference}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(downloadUrl);
      setSuccessMessage("Receipt downloaded.");
    } catch (error) {
      setActionError(
        getApiErrorMessage(error, "Unable to issue or download this receipt.")
      );
    } finally {
      setReceiptLoadingId("");
    }
  };

  if (!canManagePayments) {
    return (
      <div className="space-y-5">
        <PageHeader />
        <PageMessage>
          Payment and charge records are available to organization administrators and finance officers.
        </PageMessage>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-700">
            Finance
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-surface-950">
            Payments &amp; Charges
          </h1>
          <p className="mt-1 text-sm text-surface-500">
            Review obligations, record payments, apply funds, and download receipts.
          </p>
        </div>
        <Button variant="secondary" onClick={loadRecords} loading={loading}>
          Refresh records
        </Button>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-surface-200">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            onClick={() => {
              setActiveTab(id);
              setActionError("");
              setSuccessMessage("");
            }}
            className={`inline-flex items-center gap-2 border-b-2 px-4 py-3 text-sm font-medium transition-colors ${
              activeTab === id
                ? "border-primary-800 text-primary-900"
                : "border-transparent text-surface-500 hover:text-surface-800"
            }`}
            aria-current={activeTab === id ? "page" : undefined}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </div>

      {hasDashboardFilters && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-primary-100 bg-primary-50 px-4 py-3 text-sm text-primary-900">
          <span>
            Dashboard filters are applied to the{" "}
            {activeTab === "charges"
              ? "charge list"
              : activeTab === "payments"
                ? "payment list"
                : "records"}.
          </span>
          <button
            type="button"
            onClick={clearDashboardFilters}
            className="font-semibold underline underline-offset-2"
          >
            Clear filters
          </button>
        </div>
      )}

      {pageError && (
        <PageMessage>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <span>{pageError}</span>
            <button type="button" className="font-semibold underline" onClick={loadRecords}>
              Try again
            </button>
          </div>
        </PageMessage>
      )}
      {actionError && <PageMessage>{actionError}</PageMessage>}
      {successMessage && <PageMessage variant="success">{successMessage}</PageMessage>}

      {activeTab === "charges" && (
        <ChargesPanel
          charges={filteredCharges}
          loading={loading}
          onRetry={loadRecords}
        />
      )}
      {activeTab === "payments" && (
        <PaymentsPanel
          payments={filteredPayments}
          tenancies={records.tenancies}
          loading={loading}
          submitting={submitting}
          receiptLoadingId={receiptLoadingId}
          paymentForm={paymentForm}
          setPaymentForm={setPaymentForm}
          onSubmit={handlePaymentSubmit}
          onDownloadReceipt={handleReceiptDownload}
        />
      )}
      {activeTab === "allocations" && (
        <AllocationsPanel
          allocations={records.allocations}
          payments={availablePayments}
          charges={candidateCharges}
          selectedPayment={selectedPayment}
          selectedCharge={selectedCharge}
          loading={loading}
          submitting={submitting}
          allocationForm={allocationForm}
          setAllocationForm={setAllocationForm}
          allocatedByPayment={allocatedByPayment}
          onSubmit={handleAllocationSubmit}
        />
      )}
    </div>
  );
}

function PageHeader() {
  return (
    <div>
      <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-700">
        Finance
      </p>
      <h1 className="mt-1 text-2xl font-bold tracking-tight text-surface-950">
        Payments &amp; Charges
      </h1>
    </div>
  );
}

function ChargesPanel({ charges, loading, onRetry }) {
  return (
    <Card
      title="Charge balances"
      subtitle="Current outstanding balance for each tenancy charge."
    >
      {loading ? (
        <p className="py-8 text-center text-sm text-surface-500">Loading charges...</p>
      ) : (
        <DataTable headers={["Charge", "Tenant", "Tenancy", "Due date", "Charged", "Paid", "Outstanding"]}>
          {charges.length === 0 ? (
            <EmptyTable columns={7} message="No charges were found for this organization." />
          ) : (
            charges.map((charge) => (
              <tr key={charge.charge_id}>
                <td className="px-4 py-3">
                  <p className="font-medium text-surface-900">{getStatusLabel(charge.charge_type)}</p>
                  <p className="mt-0.5 text-xs text-surface-500">
                    {charge.description || charge.property_reference}
                  </p>
                </td>
                <td className="px-4 py-3">
                  <p className="text-surface-900">{charge.tenant_name}</p>
                  <p className="mt-0.5 text-xs text-surface-500">{charge.tenant_reference}</p>
                </td>
                <td className="px-4 py-3 text-surface-700">{charge.tenancy_reference}</td>
                <td className="whitespace-nowrap px-4 py-3 text-surface-700">{formatDate(charge.due_date)}</td>
                <td className="whitespace-nowrap px-4 py-3 text-surface-700">
                  {formatCurrency(charge.amount_charged, charge.currency)}
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-surface-700">
                  {formatCurrency(charge.amount_paid, charge.currency)}
                </td>
                <td className="whitespace-nowrap px-4 py-3 font-semibold text-surface-900">
                  {formatCurrency(charge.outstanding_balance, charge.currency)}
                </td>
              </tr>
            ))
          )}
        </DataTable>
      )}
      {!loading && charges.length === 0 && (
        <button type="button" className="mt-3 text-xs font-semibold text-primary-800 underline" onClick={onRetry}>
          Refresh charge balances
        </button>
      )}
    </Card>
  );
}

function PaymentsPanel({
  payments,
  tenancies,
  loading,
  submitting,
  receiptLoadingId,
  paymentForm,
  setPaymentForm,
  onSubmit,
  onDownloadReceipt,
}) {
  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(320px,0.8fr)]">
      <Card
        title="Payment history"
        subtitle="Payments recorded for the active organization."
      >
        {loading ? (
          <p className="py-8 text-center text-sm text-surface-500">Loading payments...</p>
        ) : (
          <DataTable headers={["Payment", "Tenant / tenancy", "Date", "Method", "Amount", "Status", "Receipt"]}>
            {payments.length === 0 ? (
              <EmptyTable columns={7} message="No payments have been recorded yet." />
            ) : (
              payments.map((payment) => (
                <tr key={payment.id}>
                  <td className="px-4 py-3">
                    <p className="font-medium text-surface-900">{payment.payment_reference}</p>
                    {payment.transaction_reference && (
                      <p className="mt-0.5 text-xs text-surface-500">{payment.transaction_reference}</p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <p className="text-surface-900">{payment.tenant_name}</p>
                    <p className="mt-0.5 text-xs text-surface-500">{payment.tenancy_reference}</p>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-surface-700">{formatDate(payment.payment_date)}</td>
                  <td className="px-4 py-3 text-surface-700">{getStatusLabel(payment.payment_method)}</td>
                  <td className="whitespace-nowrap px-4 py-3 font-medium text-surface-900">
                    {formatCurrency(payment.amount, payment.currency)}
                  </td>
                  <td className="px-4 py-3"><StatusBadge status={payment.payment_status} /></td>
                  <td className="px-4 py-3">
                    {payment.payment_status === "COMPLETED" ? (
                      <Button
                        variant="outline"
                        size="sm"
                        loading={receiptLoadingId === payment.id}
                        disabled={Boolean(receiptLoadingId) && receiptLoadingId !== payment.id}
                        onClick={() => onDownloadReceipt(payment)}
                        aria-label={`Download receipt for ${payment.payment_reference}`}
                      >
                        <ArrowDownToLine className="h-3.5 w-3.5" />
                        Receipt
                      </Button>
                    ) : (
                      <span className="text-xs text-surface-400">Unavailable</span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </DataTable>
        )}
      </Card>

      <Card
        title="Record a payment"
        subtitle="Record money received from an active tenancy."
      >
        {tenancies.length === 0 && !loading && (
          <PageMessage>No active tenancies are available for payment recording.</PageMessage>
        )}
        <form className="mt-4 space-y-4" onSubmit={onSubmit}>
          <div className="space-y-1">
            <label htmlFor="payment-tenancy" className="block text-xs font-medium text-surface-700">
              Active tenancy <span className="text-rose-500">*</span>
            </label>
            <select
              id="payment-tenancy"
              className={selectClassName}
              required
              value={paymentForm.tenancy}
              onChange={(event) => setPaymentForm({ ...paymentForm, tenancy: event.target.value })}
              disabled={loading || tenancies.length === 0}
            >
              <option value="">Select a tenancy</option>
              {tenancies.map((tenancy) => (
                <option key={tenancy.id} value={tenancy.id}>
                  {tenancy.agreement_reference} — {tenancy.tenant_name} ({tenancy.property_reference})
                </option>
              ))}
            </select>
          </div>
          <Input
            label="Amount"
            type="number"
            min="0.01"
            step="0.01"
            required
            value={paymentForm.amount}
            onChange={(event) => setPaymentForm({ ...paymentForm, amount: event.target.value })}
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1">
              <label htmlFor="payment-method" className="block text-xs font-medium text-surface-700">
                Payment method <span className="text-rose-500">*</span>
              </label>
              <select
                id="payment-method"
                className={selectClassName}
                required
                value={paymentForm.payment_method}
                onChange={(event) => setPaymentForm({ ...paymentForm, payment_method: event.target.value })}
              >
                {PAYMENT_METHODS.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </div>
            <Input
              label="Payment date"
              type="date"
              required
              value={paymentForm.payment_date}
              onChange={(event) => setPaymentForm({ ...paymentForm, payment_date: event.target.value })}
            />
          </div>
          <Input
            label="Transaction reference"
            value={paymentForm.transaction_reference}
            onChange={(event) => setPaymentForm({ ...paymentForm, transaction_reference: event.target.value })}
            helperText="Optional; must be unique for this payment method."
          />
          <div className="space-y-1">
            <label htmlFor="payment-notes" className="block text-xs font-medium text-surface-700">Notes</label>
            <textarea
              id="payment-notes"
              rows={3}
              className={`${selectClassName} resize-y`}
              value={paymentForm.notes}
              onChange={(event) => setPaymentForm({ ...paymentForm, notes: event.target.value })}
            />
          </div>
          <Button
            type="submit"
            loading={submitting}
            disabled={loading || tenancies.length === 0}
            className="w-full"
          >
            <CreditCard className="h-4 w-4" />
            Record payment
          </Button>
        </form>
      </Card>
    </div>
  );
}

function AllocationsPanel({
  allocations,
  payments,
  charges,
  selectedPayment,
  selectedCharge,
  loading,
  submitting,
  allocationForm,
  setAllocationForm,
  allocatedByPayment,
  onSubmit,
}) {
  const remainingPayment =
    selectedPayment &&
    toMinorUnits(selectedPayment.amount) -
      (allocatedByPayment.get(selectedPayment.id) || 0);

  return (
    <div className="space-y-6">
      <Card
        title="Payment allocations"
        subtitle="Applied amounts link a completed payment to a charge in the same tenancy."
      >
        {loading ? (
          <p className="py-8 text-center text-sm text-surface-500">Loading allocations...</p>
        ) : (
          <DataTable headers={["Payment", "Tenant", "Charge", "Due date", "Allocated", "Recorded"]}>
            {allocations.length === 0 ? (
              <EmptyTable columns={6} message="No payment allocations have been recorded yet." />
            ) : (
              allocations.map((allocation) => (
                <tr key={allocation.id}>
                  <td className="px-4 py-3">
                    <p className="font-medium text-surface-900">{allocation.payment_reference}</p>
                    <p className="mt-0.5 text-xs text-surface-500">
                      {formatCurrency(allocation.payment_amount, allocation.payment_currency)}
                    </p>
                  </td>
                  <td className="px-4 py-3 text-surface-700">{allocation.tenant_reference}</td>
                  <td className="px-4 py-3">
                    <p className="text-surface-900">{getStatusLabel(allocation.charge_type)}</p>
                    <p className="mt-0.5 text-xs text-surface-500">{allocation.charge_description || allocation.tenancy_reference}</p>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-surface-700">{formatDate(allocation.charge_due_date)}</td>
                  <td className="whitespace-nowrap px-4 py-3 font-medium text-surface-900">
                    {formatCurrency(allocation.allocated_amount, allocation.payment_currency)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-surface-700">{formatDate(allocation.created_at)}</td>
                </tr>
              ))
            )}
          </DataTable>
        )}
      </Card>

      <Card
        title="Allocate a payment"
        subtitle="Unallocated payment credit can be applied to an outstanding charge."
      >
        <form
          onSubmit={onSubmit}
          className="grid gap-4 lg:grid-cols-[1.3fr_1.3fr_1fr_auto] lg:items-end"
        >
          <div className="space-y-1">
            <label htmlFor="allocation-payment" className="block text-xs font-medium text-surface-700">
              Payment <span className="text-rose-500">*</span>
            </label>
            <select
              id="allocation-payment"
              className={selectClassName}
              required
              value={allocationForm.payment}
              disabled={loading || payments.length === 0}
              onChange={(event) =>
                setAllocationForm({
                  ...allocationForm,
                  payment: event.target.value,
                  charge: "",
                  allocated_amount: "",
                })
              }
            >
              <option value="">Select payment credit</option>
              {payments.map((payment) => {
                const available =
                  toMinorUnits(payment.amount) -
                  (allocatedByPayment.get(payment.id) || 0);
                return (
                  <option key={payment.id} value={payment.id}>
                    {payment.payment_reference} — {payment.tenant_name} ({formatCurrency(available / 100, payment.currency)} available)
                  </option>
                );
              })}
            </select>
          </div>
          <div className="space-y-1">
            <label htmlFor="allocation-charge" className="block text-xs font-medium text-surface-700">
              Outstanding charge <span className="text-rose-500">*</span>
            </label>
            <select
              id="allocation-charge"
              className={selectClassName}
              required
              value={allocationForm.charge}
              disabled={!selectedPayment || charges.length === 0}
              onChange={(event) =>
                setAllocationForm({ ...allocationForm, charge: event.target.value, allocated_amount: "" })
              }
            >
              <option value="">Select charge</option>
              {charges.map((charge) => (
                <option key={charge.charge_id} value={charge.charge_id}>
                  {getStatusLabel(charge.charge_type)} — {charge.description || charge.tenancy_reference} ({formatCurrency(charge.outstanding_balance, charge.currency)} due)
                </option>
              ))}
            </select>
          </div>
          <Input
            label="Amount to allocate"
            type="number"
            min="0.01"
            step="0.01"
            max={
              selectedPayment && selectedCharge
                ? (
                    Math.min(
                      remainingPayment,
                      toMinorUnits(selectedCharge.outstanding_balance)
                    ) / 100
                  ).toFixed(2)
                : undefined
            }
            required
            value={allocationForm.allocated_amount}
            onChange={(event) =>
              setAllocationForm({ ...allocationForm, allocated_amount: event.target.value })
            }
            disabled={!selectedCharge}
          />
          <Button
            type="submit"
            loading={submitting}
            disabled={loading || !selectedPayment || !selectedCharge}
          >
            Allocate
          </Button>
        </form>
        {selectedPayment && (
          <p className="mt-3 text-xs text-surface-500">
            Available payment credit: {formatCurrency(remainingPayment / 100, selectedPayment.currency)}
            {selectedCharge && ` · Charge balance: ${formatCurrency(selectedCharge.outstanding_balance, selectedCharge.currency)}`}
          </p>
        )}
        {!loading && payments.length === 0 && (
          <p className="mt-3 text-xs text-surface-500">
            No completed payments with unapplied credit are available.
          </p>
        )}
        {!loading && selectedPayment && charges.length === 0 && (
          <p className="mt-3 text-xs text-surface-500">
            This payment’s tenancy has no outstanding charges.
          </p>
        )}
      </Card>
    </div>
  );
}
