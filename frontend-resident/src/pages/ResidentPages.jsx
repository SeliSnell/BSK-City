import React, { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Check,
  CreditCard,
  Download,
  FileText,
  Home,
  LockKeyhole,
  MapPin,
  Megaphone,
  ReceiptText,
  Save,
  Send,
  Upload,
  UserRound,
} from "lucide-react";
import apiClient from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { useResident } from "../contexts/ResidentContext";

export function ResidentDashboardPage() {
  const { user } = useAuth();
  const { residentProfile } = useResident();
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadDashboard() {
      setLoading(true);
      setError(null);
      try {
        const response = await apiClient.get("/resident/dashboard/");
        if (active) setDashboard(response.data);
      } catch (requestError) {
        if (active) setError(requestError);
      } finally {
        if (active) setLoading(false);
      }
    }

    loadDashboard();
    return () => { active = false; };
  }, [reloadKey]);

  if (loading) {
    return (
      <div role="status" className="rounded-2xl border border-surface-200 bg-white p-6 text-sm text-surface-600 shadow-sm">
        Loading your resident dashboard...
      </div>
    );
  }

  if (error) {
    return (
      <section className="rounded-2xl border border-rose-200 bg-white p-6 shadow-sm">
        <h1 className="text-lg font-bold text-surface-950">Your dashboard could not be loaded</h1>
        <p role="alert" className="mt-2 text-sm text-surface-600">
          {error.message || "The resident dashboard service is unavailable. Please try again."}
        </p>
        <button
          type="button"
          onClick={() => setReloadKey((key) => key + 1)}
          className="mt-4 min-h-11 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900"
        >
          Try again
        </button>
      </section>
    );
  }

  const currentProperty = dashboard.current_property;
  const nextPayment = dashboard.next_payment;
  const outstandingBalances = dashboard.outstanding_balances || [];
  const recentActivity = dashboard.recent_activity || [];

  return (
    <div className="space-y-6">
      <section className="overflow-hidden rounded-3xl bg-primary-950 p-6 text-white shadow-soft sm:p-8">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent-300">
          BSK City Resident Portal
        </p>
        <h1 className="mt-3 text-2xl font-bold tracking-tight sm:text-3xl">
          {user?.first_name ? `Welcome, ${user.first_name}` : "Welcome home"}
        </h1>
        <p className="mt-3 max-w-xl text-sm leading-6 text-primary-100 sm:text-base">
          Your home, payments, and resident updates at a glance.
        </p>
        <p className="mt-5 text-sm font-medium text-primary-200">
          {residentProfile?.organization_name}
        </p>
      </section>

      <section aria-label="Resident overview" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <article className="rounded-2xl border border-surface-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-surface-600">Current property</h2>
            <Home aria-hidden="true" className="h-5 w-5 text-primary-700" />
          </div>
          <p className="mt-4 text-lg font-bold text-surface-950">
            {currentProperty?.name || "No active tenancy"}
          </p>
          {currentProperty ? (
            <>
              {(currentProperty.unit_name || currentProperty.address || currentProperty.city) && (
                <p className="mt-1 flex items-start gap-1.5 text-sm text-surface-600">
                  <MapPin aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>
                    {[currentProperty.unit_name, currentProperty.address, currentProperty.city]
                      .filter(Boolean)
                      .join(", ")}
                  </span>
                </p>
              )}
              <p className="mt-2 text-xs text-surface-500">
                Reference: {currentProperty.reference}
              </p>
            </>
          ) : (
            <p className="mt-1 text-sm text-surface-600">No current home is linked to an active tenancy.</p>
          )}
          <Link to="/tenancy" className="mt-4 inline-flex items-center gap-1 text-sm font-semibold text-primary-800 hover:underline">
            View tenancy <ArrowRight aria-hidden="true" className="h-4 w-4" />
          </Link>
        </article>

        <article className="rounded-2xl border border-surface-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-surface-600">Next payment due</h2>
            <CalendarDays aria-hidden="true" className="h-5 w-5 text-primary-700" />
          </div>
          {nextPayment ? (
            <>
              <p className="mt-4 text-lg font-bold text-surface-950">
                {formatCurrency(nextPayment.amount_due, nextPayment.currency)}
              </p>
              <p className={`mt-1 text-sm ${nextPayment.is_overdue ? "font-semibold text-rose-700" : "text-surface-600"}`}>
                {nextPayment.is_overdue ? "Overdue since" : "Due"} {formatDate(nextPayment.due_date)}
              </p>
              <p className="mt-2 text-xs text-surface-500">{nextPayment.description}</p>
            </>
          ) : (
            <p className="mt-4 text-sm text-surface-600">No outstanding payment is due.</p>
          )}
          <Link to="/payments" className="mt-4 inline-flex items-center gap-1 text-sm font-semibold text-primary-800 hover:underline">
            View payments <ArrowRight aria-hidden="true" className="h-4 w-4" />
          </Link>
        </article>

        <article className="rounded-2xl border border-surface-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-surface-600">Outstanding balance</h2>
            <CreditCard aria-hidden="true" className="h-5 w-5 text-primary-700" />
          </div>
          {outstandingBalances.length ? (
            <ul className="mt-4 space-y-1">
              {outstandingBalances.map((balance) => (
                <li key={balance.currency} className="text-lg font-bold text-surface-950">
                  {formatCurrency(balance.amount, balance.currency)}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-lg font-bold text-surface-950">No balance due</p>
          )}
          <p className="mt-2 text-xs text-surface-500">Across your linked tenancies</p>
        </article>

        <article className="rounded-2xl border border-surface-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-surface-600">Announcements</h2>
            <Megaphone aria-hidden="true" className="h-5 w-5 text-primary-700" />
          </div>
          <p className="mt-4 text-lg font-bold text-surface-950">
            {dashboard.announcement_count} new
          </p>
          <Link to="/announcements" className="mt-4 inline-flex items-center gap-1 text-sm font-semibold text-primary-800 hover:underline">
            View announcements <ArrowRight aria-hidden="true" className="h-4 w-4" />
          </Link>
        </article>
      </section>

      <section className="rounded-2xl border border-surface-200 bg-white p-5 shadow-sm sm:p-6">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-surface-950">Recent activity</h2>
            <p className="mt-1 text-sm text-surface-500">Recent payments and charges for your tenancies.</p>
          </div>
          <ReceiptText aria-hidden="true" className="h-5 w-5 shrink-0 text-primary-700" />
        </div>
        {recentActivity.length ? (
          <ul className="mt-4 divide-y divide-surface-100">
            {recentActivity.map((activity) => (
              <li key={activity.id} className="flex items-center justify-between gap-4 py-4">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-surface-50 text-primary-700">
                    {activity.type === "payment" ? (
                      <CreditCard aria-hidden="true" className="h-5 w-5" />
                    ) : (
                      <FileText aria-hidden="true" className="h-5 w-5" />
                    )}
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-surface-900">{activity.title}</p>
                    <p className="truncate text-xs text-surface-500">{activity.detail}</p>
                  </div>
                </div>
                <div className="shrink-0 text-right">
                  <p className="text-sm font-semibold text-surface-900">
                    {formatCurrency(activity.amount, activity.currency)}
                  </p>
                  <p className="mt-1 text-xs text-surface-500">{formatDate(activity.occurred_at)}</p>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-5 rounded-xl bg-surface-50 p-4 text-sm text-surface-600">
            No recent payment or billing activity.
          </p>
        )}
      </section>
    </div>
  );
}

export function ResidentTenancyPage() {
  const { residentProfile } = useResident();
  const [agreementPreview, setAgreementPreview] = useState(null);
  const [loadingAgreementId, setLoadingAgreementId] = useState(null);
  const [agreementError, setAgreementError] = useState("");

  useEffect(() => {
    if (!agreementPreview?.url) return undefined;
    return () => URL.revokeObjectURL(agreementPreview.url);
  }, [agreementPreview]);

  const tenancies = (residentProfile?.tenants || []).flatMap((tenant) =>
    (tenant.tenancies || []).map((tenancy) => ({
      ...tenancy,
      tenantName: `${tenant.first_name} ${tenant.last_name}`.trim(),
    })),
  );

  async function viewAgreement(tenancy) {
    setAgreementError("");
    setLoadingAgreementId(tenancy.id);
    try {
      const file = await apiClient.get(
        `/resident/tenancies/${tenancy.id}/agreement-document/`,
        { responseType: "blob" },
      );
      if (!(file instanceof Blob)) {
        throw new Error("The agreement response could not be opened.");
      }
      setAgreementPreview({
        url: URL.createObjectURL(file),
        title: tenancy.agreement_reference,
      });
    } catch (error) {
      setAgreementError(error.message || "Unable to load the tenancy agreement.");
    } finally {
      setLoadingAgreementId(null);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">
          Resident portal
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-surface-950">My tenancy</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-surface-600">
          Review your property, rental terms, tenancy dates, and agreement documents.
        </p>
      </header>

      {agreementError && (
        <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {agreementError}
        </p>
      )}

      {agreementPreview && (
        <section aria-label="Agreement preview" className="overflow-hidden rounded-2xl border border-surface-200 bg-white shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-surface-200 p-4">
            <h2 className="font-semibold text-surface-950">
              Agreement: {agreementPreview.title}
            </h2>
            <div className="flex items-center gap-3">
              <a
                href={agreementPreview.url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm font-semibold text-primary-800 hover:underline"
              >
                Open in new tab
              </a>
              <button
                type="button"
                onClick={() => setAgreementPreview(null)}
                className="min-h-10 rounded-lg border border-surface-300 px-3 text-sm font-medium text-surface-700 hover:bg-surface-50"
              >
                Close
              </button>
            </div>
          </div>
          <iframe
            title={`Tenancy agreement ${agreementPreview.title}`}
            src={agreementPreview.url}
            className="h-[70vh] min-h-96 w-full bg-surface-100"
          />
        </section>
      )}

      {tenancies.length ? (
        <div className="space-y-5">
          {tenancies.map((tenancy) => (
            <article key={tenancy.id} className="overflow-hidden rounded-2xl border border-surface-200 bg-white shadow-sm">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-surface-100 p-5 sm:p-6">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.14em] text-primary-700">
                    {tenancy.property_reference}
                  </p>
                  <h2 className="mt-1 text-xl font-bold text-surface-950">{tenancy.property_name}</h2>
                  {(tenancy.property_unit_name || tenancy.property_address || tenancy.property_city) && (
                    <p className="mt-2 text-sm text-surface-600">
                      {[tenancy.property_unit_name, tenancy.property_address, tenancy.property_city, tenancy.property_region]
                        .filter(Boolean)
                        .join(", ")}
                    </p>
                  )}
                  <p className="mt-2 text-xs text-surface-500">
                    Agreement {tenancy.agreement_reference}
                    {tenancy.tenantName ? ` · ${tenancy.tenantName}` : ""}
                  </p>
                </div>
                <span className={`rounded-full px-3 py-1 text-xs font-semibold ${
                  tenancy.status === "ACTIVE"
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-surface-100 text-surface-700"
                }`}>
                  {tenancy.status_display || tenancy.status}
                </span>
              </div>

              <dl className="grid gap-x-6 gap-y-5 p-5 sm:grid-cols-2 sm:p-6 lg:grid-cols-3">
                <TenancyDetail label="Tenancy type" value={tenancy.tenancy_type_display} />
                <TenancyDetail
                  label="Rent"
                  value={formatCurrency(tenancy.rent_amount, tenancy.currency)}
                />
                <TenancyDetail label="Payment frequency" value={tenancy.payment_frequency_display} />
                <TenancyDetail label="Rent due day" value={`Day ${tenancy.payment_due_day}`} />
                <TenancyDetail
                  label="Security deposit"
                  value={formatCurrency(tenancy.security_deposit, tenancy.currency)}
                />
                <TenancyDetail label="Start date" value={formatDate(tenancy.start_date)} />
                <TenancyDetail
                  label="End date"
                  value={tenancy.end_date ? formatDate(tenancy.end_date) : "Open-ended"}
                />
                {tenancy.termination_date && (
                  <TenancyDetail label="Termination date" value={formatDate(tenancy.termination_date)} />
                )}
              </dl>

              <div className="border-t border-surface-100 p-5 sm:p-6">
                {tenancy.has_agreement_document ? (
                  <button
                    type="button"
                    onClick={() => viewAgreement(tenancy)}
                    disabled={loadingAgreementId === tenancy.id}
                    className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900 disabled:cursor-wait disabled:opacity-60"
                  >
                    <FileText aria-hidden="true" className="h-4 w-4" />
                    {loadingAgreementId === tenancy.id ? "Loading agreement..." : "View agreement"}
                  </button>
                ) : (
                  <p className="text-sm text-surface-500">No agreement document has been uploaded for this tenancy.</p>
                )}
              </div>
            </article>
          ))}
        </div>
      ) : (
        <section className="rounded-2xl border border-surface-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-surface-950">No tenancy records yet</h2>
          <p className="mt-2 text-sm leading-6 text-surface-600">
            There are no tenancy records linked to your resident profile. Contact your property manager if you expected to see an agreement here.
          </p>
        </section>
      )}
    </div>
  );
}

export function ResidentPaymentsPage() {
  const [paymentsData, setPaymentsData] = useState(null);
  const [chargesPage, setChargesPage] = useState(1);
  const [paymentsPage, setPaymentsPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [downloadError, setDownloadError] = useState("");
  const [loadingReceiptId, setLoadingReceiptId] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadPayments() {
      setLoading(true);
      setError(null);
      try {
        const response = await apiClient.get(
          `/resident/payments/?charges_page=${chargesPage}&payments_page=${paymentsPage}&page_size=20`,
        );
        if (active) setPaymentsData(response.data);
      } catch (requestError) {
        if (active) setError(requestError);
      } finally {
        if (active) setLoading(false);
      }
    }

    loadPayments();
    return () => { active = false; };
  }, [chargesPage, paymentsPage, reloadKey]);

  async function downloadReceipt(payment) {
    if (!payment.receipt) return;
    setDownloadError("");
    setLoadingReceiptId(payment.id);
    try {
      const file = await apiClient.get(
        `/receipts/${payment.receipt.id}/download/`,
        { responseType: "blob" },
      );
      downloadBlob(file, `${payment.receipt.receipt_number}.pdf`);
    } catch (requestError) {
      setDownloadError(requestError.message || "Unable to download this receipt.");
    } finally {
      setLoadingReceiptId(null);
    }
  }

  if (loading && !paymentsData) {
    return (
      <div role="status" className="rounded-2xl border border-surface-200 bg-white p-6 text-sm text-surface-600 shadow-sm">
        Loading your charges and payments...
      </div>
    );
  }

  if (error && !paymentsData) {
    return (
      <section className="rounded-2xl border border-rose-200 bg-white p-6 shadow-sm">
        <h1 className="text-lg font-bold text-surface-950">Your payment records could not be loaded</h1>
        <p role="alert" className="mt-2 text-sm text-surface-600">
          {error.message || "The payment service is unavailable. Please try again."}
        </p>
        <button
          type="button"
          onClick={() => setReloadKey((key) => key + 1)}
          className="mt-4 min-h-11 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900"
        >
          Try again
        </button>
      </section>
    );
  }

  const balances = paymentsData.balances || [];
  const charges = paymentsData.charges;
  const payments = paymentsData.payments;

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">
          Resident portal
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-surface-950">My Payments</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-surface-600">
          View charges, payment history, balances, and available receipts for your tenancies.
        </p>
      </header>

      <section aria-label="Outstanding balance" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {balances.length ? balances.map((balance) => (
          <article key={balance.currency} className="rounded-2xl border border-surface-200 bg-white p-5 shadow-sm">
            <div className="flex items-center gap-2 text-sm font-semibold text-surface-600">
              <CreditCard aria-hidden="true" className="h-5 w-5 text-primary-700" />
              Outstanding balance · {balance.currency}
            </div>
            <p className="mt-3 text-2xl font-bold tracking-tight text-surface-950">
              {formatCurrency(balance.outstanding_balance, balance.currency)}
            </p>
          </article>
        )) : (
          <article className="rounded-2xl border border-surface-200 bg-white p-5 shadow-sm">
            <p className="text-sm font-semibold text-surface-600">Outstanding balance</p>
            <p className="mt-3 text-lg font-bold text-surface-950">No tenancy balances</p>
          </article>
        )}
      </section>

      {downloadError && (
        <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {downloadError}
        </p>
      )}
      {error && paymentsData && (
        <p role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          The latest page could not be loaded. Showing the last available results.
          <button
            type="button"
            onClick={() => setReloadKey((key) => key + 1)}
            className="ml-2 font-semibold underline"
          >
            Retry
          </button>
        </p>
      )}

      <section className="overflow-hidden rounded-2xl border border-surface-200 bg-white shadow-sm">
        <div className="border-b border-surface-100 p-5 sm:p-6">
          <h2 className="text-lg font-bold text-surface-950">Charges</h2>
          <p className="mt-1 text-sm text-surface-500">
            {charges.count} charge{charges.count === 1 ? "" : "s"} across your linked tenancies.
          </p>
        </div>
        {charges.results.length ? (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-surface-100 text-left text-sm">
              <thead className="bg-surface-50 text-xs font-semibold uppercase tracking-wide text-surface-500">
                <tr>
                  <th scope="col" className="px-5 py-3">Charge</th>
                  <th scope="col" className="px-5 py-3">Due date</th>
                  <th scope="col" className="px-5 py-3">Amount</th>
                  <th scope="col" className="px-5 py-3">Paid</th>
                  <th scope="col" className="px-5 py-3">Outstanding</th>
                  <th scope="col" className="px-5 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100">
                {charges.results.map((charge) => (
                  <tr key={charge.id} className="align-top">
                    <td className="px-5 py-4">
                      <p className="font-semibold text-surface-900">{charge.description || charge.charge_type_display}</p>
                      <p className="mt-1 text-xs text-surface-500">
                        {charge.charge_type_display} · {charge.tenancy_reference}
                      </p>
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-surface-700">{formatDate(charge.due_date)}</td>
                    <td className="whitespace-nowrap px-5 py-4 font-medium text-surface-900">
                      {formatCurrency(charge.amount, charge.currency)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-surface-700">
                      {formatCurrency(charge.amount_paid, charge.currency)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 font-semibold text-surface-900">
                      {formatCurrency(charge.outstanding_balance, charge.currency)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4">
                      <PaymentStatusBadge status={charge.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="p-5 text-sm text-surface-600">No charges have been issued for your tenancies.</p>
        )}
        <PaginationControls
          label="charges"
          pagination={charges}
          onPageChange={setChargesPage}
        />
      </section>

      <section className="overflow-hidden rounded-2xl border border-surface-200 bg-white shadow-sm">
        <div className="border-b border-surface-100 p-5 sm:p-6">
          <h2 className="text-lg font-bold text-surface-950">Payment history</h2>
          <p className="mt-1 text-sm text-surface-500">
            {payments.count} payment{payments.count === 1 ? "" : "s"} recorded across your linked tenancies.
          </p>
        </div>
        {payments.results.length ? (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-surface-100 text-left text-sm">
              <thead className="bg-surface-50 text-xs font-semibold uppercase tracking-wide text-surface-500">
                <tr>
                  <th scope="col" className="px-5 py-3">Payment</th>
                  <th scope="col" className="px-5 py-3">Date</th>
                  <th scope="col" className="px-5 py-3">Method</th>
                  <th scope="col" className="px-5 py-3">Amount</th>
                  <th scope="col" className="px-5 py-3">Status</th>
                  <th scope="col" className="px-5 py-3">Receipt</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100">
                {payments.results.map((payment) => (
                  <tr key={payment.id} className="align-top">
                    <td className="px-5 py-4">
                      <p className="font-semibold text-surface-900">{payment.payment_reference}</p>
                      <p className="mt-1 text-xs text-surface-500">
                        {payment.property_name} · {payment.tenancy_reference}
                      </p>
                      {payment.transaction_reference && (
                        <p className="mt-1 text-xs text-surface-500">
                          Transaction: {payment.transaction_reference}
                        </p>
                      )}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-surface-700">{formatDate(payment.payment_date)}</td>
                    <td className="whitespace-nowrap px-5 py-4 text-surface-700">{payment.payment_method_display}</td>
                    <td className="whitespace-nowrap px-5 py-4 font-semibold text-surface-900">
                      {formatCurrency(payment.amount, payment.currency)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4">
                      <PaymentStatusBadge status={payment.payment_status} label={payment.payment_status_display} />
                    </td>
                    <td className="whitespace-nowrap px-5 py-4">
                      {payment.receipt ? (
                        <button
                          type="button"
                          onClick={() => downloadReceipt(payment)}
                          disabled={loadingReceiptId === payment.id}
                          className="inline-flex min-h-9 items-center gap-2 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-primary-800 hover:bg-surface-50 disabled:cursor-wait disabled:opacity-60"
                        >
                          <Download aria-hidden="true" className="h-4 w-4" />
                          {loadingReceiptId === payment.id ? "Downloading..." : payment.receipt.receipt_number}
                        </button>
                      ) : (
                        <span className="text-xs text-surface-500">Not issued</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="p-5 text-sm text-surface-600">No payments have been recorded for your tenancies.</p>
        )}
        <PaginationControls
          label="payments"
          pagination={payments}
          onPageChange={setPaymentsPage}
        />
      </section>
    </div>
  );
}

export function ResidentDocumentsPage() {
  const [documentsData, setDocumentsData] = useState(null);
  const [receiptsData, setReceiptsData] = useState(null);
  const [receiptPage, setReceiptPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [downloadError, setDownloadError] = useState("");
  const [downloadingKey, setDownloadingKey] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadDocuments() {
      setLoading(true);
      setError(null);
      try {
        const [documentsResponse, receiptsResponse] = await Promise.all([
          apiClient.get("/resident/documents/"),
          apiClient.get(`/receipts/?page=${receiptPage}&page_size=20`),
        ]);
        if (active) {
          setDocumentsData(documentsResponse.data);
          setReceiptsData(receiptsResponse.data);
        }
      } catch (requestError) {
        if (active) setError(requestError);
      } finally {
        if (active) setLoading(false);
      }
    }

    loadDocuments();
    return () => { active = false; };
  }, [receiptPage, reloadKey]);

  async function downloadDocument(item) {
    setDownloadError("");
    const key = `${item.source}:${item.id}`;
    setDownloadingKey(key);
    try {
      const file = await apiClient.get(item.download_path, { responseType: "blob" });
      downloadBlob(file, item.filename);
    } catch (requestError) {
      setDownloadError(requestError.message || "Unable to download this document.");
    } finally {
      setDownloadingKey("");
    }
  }

  if (loading && !documentsData) {
    return (
      <div role="status" className="rounded-2xl border border-surface-200 bg-white p-6 text-sm text-surface-600 shadow-sm">
        Loading your documents...
      </div>
    );
  }

  if (error && !documentsData) {
    return (
      <section className="rounded-2xl border border-rose-200 bg-white p-6 shadow-sm">
        <h1 className="text-lg font-bold text-surface-950">Your documents could not be loaded</h1>
        <p role="alert" className="mt-2 text-sm text-surface-600">
          {error.message || "The document service is unavailable. Please try again."}
        </p>
        <button
          type="button"
          onClick={() => setReloadKey((key) => key + 1)}
          className="mt-4 min-h-11 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900"
        >
          Try again
        </button>
      </section>
    );
  }

  const receipts = (receiptsData?.results || []).map((receipt) => ({
    id: receipt.id,
    source: "RECEIPT",
    document_type_display: "Payment receipt",
    filename: `${receipt.receipt_number}.pdf`,
    description: `Payment ${receipt.payment_reference}`,
    created_at: receipt.issued_at,
    download_path: `/receipts/${receipt.id}/download/`,
  }));
  const receiptPagination = receiptsData || {
    page: 1,
    total_pages: 1,
    count: 0,
  };

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">
          Resident portal
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-surface-950">My Documents</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-surface-600">
          Securely view agreements, inspection reports, and receipts shared with you for your tenancies.
        </p>
      </header>

      {downloadError && (
        <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {downloadError}
        </p>
      )}
      {error && documentsData && (
        <p role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          The latest document list could not be loaded. Showing the last available results.
          <button
            type="button"
            onClick={() => setReloadKey((key) => key + 1)}
            className="ml-2 font-semibold underline"
          >
            Retry
          </button>
        </p>
      )}

      <DocumentSection
        title="Agreements"
        description="Signed agreements attached to your linked tenancies."
        emptyMessage="No agreement documents are available for your linked tenancies."
        documents={documentsData.agreements}
        downloadingKey={downloadingKey}
        onDownload={downloadDocument}
      />

      <DocumentSection
        title="Inspection reports"
        description="Inspection reports shared with you by property management."
        emptyMessage="No inspection reports have been shared for your tenancies yet."
        documents={documentsData.inspection_reports}
        downloadingKey={downloadingKey}
        onDownload={downloadDocument}
      />

      <section className="overflow-hidden rounded-2xl border border-surface-200 bg-white shadow-sm">
        <div className="border-b border-surface-100 p-5 sm:p-6">
          <h2 className="text-lg font-bold text-surface-950">Receipts</h2>
          <p className="mt-1 text-sm text-surface-500">
            {receiptPagination.count} receipt{receiptPagination.count === 1 ? "" : "s"} for your payments.
          </p>
        </div>
        <DocumentList
          documents={receipts}
          emptyMessage="No receipts have been issued for your payments."
          downloadingKey={downloadingKey}
          onDownload={downloadDocument}
        />
        <PaginationControls
          label="receipt"
          pagination={receiptPagination}
          onPageChange={setReceiptPage}
        />
      </section>
    </div>
  );
}

export function ResidentMaintenancePage() {
  const { residentProfile } = useResident();
  const [tenancyId, setTenancyId] = useState("");
  const [category, setCategory] = useState("GENERAL");
  const [description, setDescription] = useState("");
  const [preferredAccessTime, setPreferredAccessTime] = useState("");
  const [photos, setPhotos] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [requestHistory, setRequestHistory] = useState(null);
  const [requestPage, setRequestPage] = useState(1);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState("");
  const [historyReloadKey, setHistoryReloadKey] = useState(0);
  const [feedbackByRequest, setFeedbackByRequest] = useState({});
  const [feedbackSubmittingId, setFeedbackSubmittingId] = useState("");
  const [feedbackError, setFeedbackError] = useState({ requestId: "", message: "" });

  const today = new Date();
  const todayString = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
  const activeTenancies = useMemo(
    () => (residentProfile?.tenants || []).flatMap((tenant) =>
      (tenant.tenancies || [])
        .filter((tenancy) =>
          tenancy.status === "ACTIVE"
          && tenancy.start_date <= todayString
          && (!tenancy.end_date || tenancy.end_date >= todayString),
        )
        .map((tenancy) => ({
          ...tenancy,
          tenant_name: `${tenant.first_name} ${tenant.last_name}`.trim(),
        })),
    ),
    [residentProfile, todayString],
  );

  useEffect(() => {
    if (!tenancyId && activeTenancies.length) setTenancyId(activeTenancies[0].id);
  }, [activeTenancies, tenancyId]);

  useEffect(() => {
    let active = true;

    async function loadRequestHistory() {
      setHistoryLoading(true);
      setHistoryError("");
      try {
        const response = await apiClient.get(
          `/resident/maintenance-requests/?page=${requestPage}&page_size=10`,
        );
        if (active) setRequestHistory(response.data);
      } catch (requestError) {
        if (active) {
          setHistoryError(
            getApiErrorMessage(requestError, "Your maintenance requests could not be loaded."),
          );
        }
      } finally {
        if (active) setHistoryLoading(false);
      }
    }

    loadRequestHistory();
    return () => { active = false; };
  }, [requestPage, historyReloadKey]);

  function handlePhotoChange(event) {
    setError("");
    setSuccess("");
    const selected = Array.from(event.target.files || []);
    if (selected.length > 5) {
      setPhotos([]);
      setError("Choose no more than five photos.");
    } else if (selected.some((file) => file.size > 10 * 1024 * 1024)) {
      setPhotos([]);
      setError("Each photo must be 10 MB or smaller.");
    } else {
      setPhotos(selected);
    }
    event.target.value = "";
  }

  async function submitRequest(event) {
    event.preventDefault();
    setError("");
    setSuccess("");
    setSubmitting(true);
    try {
      const formData = new FormData();
      formData.append("tenancy_id", tenancyId);
      formData.append("category", category);
      formData.append("description", description);
      formData.append("preferred_access_time", preferredAccessTime);
      photos.forEach((photo) => formData.append("photos", photo));
      const response = await apiClient.post(
        "/resident/maintenance-requests/",
        formData,
        { headers: { "Content-Type": "multipart/form-data" } },
      );
      setDescription("");
      setPreferredAccessTime("");
      setPhotos([]);
      setSuccess(response.message || "Your maintenance request has been submitted.");
      setRequestPage(1);
      setHistoryReloadKey((key) => key + 1);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, "Unable to submit your request. Please try again."));
    } finally {
      setSubmitting(false);
    }
  }

  async function submitResidentFeedback(maintenanceRequest, action) {
    const feedback = feedbackByRequest[maintenanceRequest.id] || "";
    if (action === "REOPEN" && !feedback.trim()) {
      setFeedbackError({
        requestId: maintenanceRequest.id,
        message: "Explain why the request needs to be reopened.",
      });
      return;
    }

    setFeedbackError({ requestId: "", message: "" });
    setError("");
    setSuccess("");
    setFeedbackSubmittingId(maintenanceRequest.id);
    try {
      const response = await apiClient.post(
        `/resident/maintenance-requests/${maintenanceRequest.id}/feedback/`,
        { action, feedback },
      );
      setFeedbackByRequest((current) => ({
        ...current,
        [maintenanceRequest.id]: "",
      }));
      setSuccess(response.message || "Your feedback has been recorded.");
      setRequestPage(1);
      setHistoryReloadKey((key) => key + 1);
    } catch (requestError) {
      setFeedbackError({
        requestId: maintenanceRequest.id,
        message: getApiErrorMessage(
          requestError,
          "Unable to record your feedback. Please try again.",
        ),
      });
    } finally {
      setFeedbackSubmittingId("");
    }
  }

  const categories = [
    ["PLUMBING", "Plumbing"],
    ["ELECTRICAL", "Electrical"],
    ["STRUCTURAL", "Structural"],
    ["AIR_CONDITIONING", "Air conditioning"],
    ["DOORS_WINDOWS", "Doors and windows"],
    ["PAINTING", "Painting"],
    ["SECURITY", "Security"],
    ["LANDSCAPING", "Landscaping"],
    ["GENERAL", "General"],
    ["OTHER", "Other"],
  ];

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">
          Resident portal
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-surface-950">Maintenance request</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-surface-600">
          Tell your estate team what needs attention. You can include photos and a convenient access time.
        </p>
      </header>

      {success && (
        <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
          {success}
        </p>
      )}
      {error && (
        <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {error}
        </p>
      )}

      {activeTenancies.length ? (
        <form onSubmit={submitRequest} className="space-y-5 rounded-2xl border border-surface-200 bg-white p-5 shadow-sm sm:p-6">
          {activeTenancies.length > 1 && (
            <label className="block">
              <span className="text-sm font-semibold text-surface-800">Home</span>
              <select
                required
                value={tenancyId}
                onChange={(event) => setTenancyId(event.target.value)}
                className="mt-2 min-h-11 w-full rounded-xl border border-surface-300 bg-white px-3 text-sm text-surface-900 focus:border-primary-700 focus:outline-none focus:ring-2 focus:ring-primary-700/20"
              >
                {activeTenancies.map((tenancy) => (
                  <option key={tenancy.id} value={tenancy.id}>
                    {tenancy.property_name}{tenancy.property_unit_name ? ` · ${tenancy.property_unit_name}` : ""}
                    {" · "}{tenancy.agreement_reference}
                  </option>
                ))}
              </select>
            </label>
          )}

          <label className="block">
            <span className="text-sm font-semibold text-surface-800">Issue category</span>
            <select
              required
              value={category}
              onChange={(event) => setCategory(event.target.value)}
              className="mt-2 min-h-11 w-full rounded-xl border border-surface-300 bg-white px-3 text-sm text-surface-900 focus:border-primary-700 focus:outline-none focus:ring-2 focus:ring-primary-700/20"
            >
              {categories.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>

          <label className="block">
            <span className="text-sm font-semibold text-surface-800">Describe the issue</span>
            <textarea
              required
              rows={5}
              maxLength={5000}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Explain what is wrong, where it is, and when you first noticed it."
              className="mt-2 w-full rounded-xl border border-surface-300 bg-white px-3 py-3 text-sm text-surface-900 placeholder:text-surface-400 focus:border-primary-700 focus:outline-none focus:ring-2 focus:ring-primary-700/20"
            />
          </label>

          <label className="block">
            <span className="text-sm font-semibold text-surface-800">Preferred access time <span className="font-normal text-surface-500">(optional)</span></span>
            <input
              type="text"
              maxLength={255}
              value={preferredAccessTime}
              onChange={(event) => setPreferredAccessTime(event.target.value)}
              placeholder="For example, weekdays after 3 pm"
              className="mt-2 min-h-11 w-full rounded-xl border border-surface-300 bg-white px-3 text-sm text-surface-900 placeholder:text-surface-400 focus:border-primary-700 focus:outline-none focus:ring-2 focus:ring-primary-700/20"
            />
          </label>

          <div>
            <label htmlFor="maintenance-photos" className="text-sm font-semibold text-surface-800">
              Photos <span className="font-normal text-surface-500">(optional, up to 5)</span>
            </label>
            <input
              id="maintenance-photos"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              onChange={handlePhotoChange}
              className="sr-only"
            />
            <label
              htmlFor="maintenance-photos"
              className="mt-2 flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-surface-300 px-4 text-sm font-semibold text-primary-800 hover:bg-surface-50"
            >
              <Upload aria-hidden="true" className="h-4 w-4" />
              Choose photos
            </label>
            {photos.length > 0 && (
              <ul className="mt-3 space-y-1 text-xs text-surface-600">
                {photos.map((photo) => <li key={`${photo.name}-${photo.lastModified}`}>{photo.name}</li>)}
              </ul>
            )}
            <p className="mt-2 text-xs text-surface-500">JPEG, PNG, or WebP; maximum 10 MB each.</p>
          </div>

          <button
            type="submit"
            disabled={submitting || !tenancyId || !description.trim()}
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-primary-950 px-5 text-sm font-semibold text-white hover:bg-primary-900 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Send aria-hidden="true" className="h-4 w-4" />
            {submitting ? "Sending request..." : "Submit request"}
          </button>
        </form>
      ) : (
        <section className="rounded-2xl border border-surface-200 bg-white p-5 text-sm leading-6 text-surface-600 shadow-sm">
          A current active tenancy is needed to submit a maintenance request. Contact your property manager if you think this is incorrect.
        </section>
      )}

      <section className="overflow-hidden rounded-2xl border border-surface-200 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-surface-100 p-5 sm:p-6">
          <div>
            <h2 className="text-lg font-bold text-surface-950">My maintenance requests</h2>
            <p className="mt-1 text-sm text-surface-500">
              View the latest status and updates from your estate team.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setHistoryReloadKey((key) => key + 1)}
            disabled={historyLoading}
            className="min-h-10 rounded-lg border border-surface-300 px-3 text-sm font-semibold text-primary-800 hover:bg-surface-50 disabled:cursor-wait disabled:opacity-60"
          >
            {historyLoading && requestHistory ? "Refreshing..." : "Refresh updates"}
          </button>
        </div>
        {historyLoading && !requestHistory ? (
          <p role="status" className="p-5 text-sm text-surface-600">Loading your maintenance requests...</p>
        ) : historyError && !requestHistory ? (
          <div className="p-5">
            <p role="alert" className="text-sm text-rose-700">{historyError}</p>
            <button
              type="button"
              onClick={() => setHistoryReloadKey((key) => key + 1)}
              className="mt-3 min-h-10 rounded-lg border border-surface-300 px-3 text-sm font-semibold text-primary-800 hover:bg-surface-50"
            >
              Try again
            </button>
          </div>
        ) : requestHistory?.results.length ? (
          <>
            {historyError && (
              <p role="alert" className="m-5 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                The latest updates could not be loaded. Showing the last available results.
              </p>
            )}
            <ul className="divide-y divide-surface-100">
              {requestHistory.results.map((maintenanceRequest) => (
                <li key={maintenanceRequest.id} className="p-5 sm:p-6">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wide text-primary-700">
                        {maintenanceRequest.property_name} · {maintenanceRequest.category_display}
                      </p>
                      <p className="mt-1 text-xs text-surface-500">
                        Submitted {formatDateTime(maintenanceRequest.created_at)}
                      </p>
                    </div>
                    <MaintenanceRequestStatusBadge
                      status={maintenanceRequest.status}
                      label={maintenanceRequest.status_display}
                    />
                  </div>
                  <p className="mt-4 whitespace-pre-wrap text-sm leading-6 text-surface-800">
                    {maintenanceRequest.description}
                  </p>
                  {maintenanceRequest.preferred_access_time && (
                    <p className="mt-2 text-sm text-surface-600">
                      Preferred access: {maintenanceRequest.preferred_access_time}
                    </p>
                  )}
                  {maintenanceRequest.status === "COMPLETED" && (
                    <div className="mt-4 rounded-xl border border-surface-200 bg-surface-50 p-4">
                      <h3 className="text-sm font-semibold text-surface-900">Was the issue resolved?</h3>
                      <label className="mt-3 block">
                        <span className="text-xs font-medium text-surface-700">
                          Feedback <span className="font-normal text-surface-500">(required to reopen, optional to confirm)</span>
                        </span>
                        <textarea
                          rows={3}
                          maxLength={1800}
                          disabled={feedbackSubmittingId === maintenanceRequest.id}
                          value={feedbackByRequest[maintenanceRequest.id] || ""}
                          onChange={(event) => {
                            setFeedbackByRequest((current) => ({
                              ...current,
                              [maintenanceRequest.id]: event.target.value,
                            }));
                            setFeedbackError({ requestId: "", message: "" });
                          }}
                          className="mt-1 w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 focus:border-primary-700 focus:outline-none focus:ring-2 focus:ring-primary-700/20"
                        />
                      </label>
                      {feedbackError.requestId === maintenanceRequest.id && feedbackError.message && (
                        <p role="alert" className="mt-2 text-sm text-rose-700">{feedbackError.message}</p>
                      )}
                      <div className="mt-3 flex flex-wrap gap-2">
                        <button
                          type="button"
                          disabled={feedbackSubmittingId === maintenanceRequest.id}
                          onClick={() => submitResidentFeedback(maintenanceRequest, "CONFIRM")}
                          className="min-h-10 rounded-lg bg-primary-950 px-3 text-sm font-semibold text-white hover:bg-primary-900 disabled:cursor-wait disabled:opacity-60"
                        >
                          {feedbackSubmittingId === maintenanceRequest.id ? "Saving..." : "Confirm resolved"}
                        </button>
                        <button
                          type="button"
                          disabled={feedbackSubmittingId === maintenanceRequest.id}
                          onClick={() => submitResidentFeedback(maintenanceRequest, "REOPEN")}
                          className="min-h-10 rounded-lg border border-surface-300 px-3 text-sm font-semibold text-surface-800 hover:bg-white disabled:cursor-wait disabled:opacity-60"
                        >
                          Reopen request
                        </button>
                      </div>
                    </div>
                  )}
                  {maintenanceRequest.photo_files.length > 0 && (
                    <p className="mt-2 text-xs text-surface-500">
                      Photos: {maintenanceRequest.photo_files.map((photo) => photo.original_filename).join(", ")}
                    </p>
                  )}
                  <div className="mt-5 border-t border-surface-100 pt-4">
                    <h3 className="text-sm font-semibold text-surface-900">Request timeline</h3>
                    <ol className="mt-3 space-y-4">
                      {maintenanceRequest.updates.map((update) => (
                        <li key={update.id} className="flex gap-3">
                          <span className="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full bg-primary-700" />
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                              <p className="text-sm font-semibold text-surface-900">
                                {update.status_display}
                              </p>
                              <span className="text-xs text-surface-500">{update.author_label}</span>
                              <time className="text-xs text-surface-500" dateTime={update.created_at}>
                                {formatDateTime(update.created_at)}
                              </time>
                            </div>
                            <p className="mt-1 whitespace-pre-wrap text-sm leading-6 text-surface-600">
                              {update.response}
                            </p>
                          </div>
                        </li>
                      ))}
                    </ol>
                  </div>
                </li>
              ))}
            </ul>
            <PaginationControls
              label="maintenance request"
              pagination={requestHistory}
              onPageChange={setRequestPage}
            />
          </>
        ) : (
          <p className="p-5 text-sm text-surface-600">
            You have not submitted any maintenance requests yet.
          </p>
        )}
      </section>
    </div>
  );
}

function MaintenanceRequestStatusBadge({ status, label }) {
  const colors = {
    SUBMITTED: "bg-sky-50 text-sky-800",
    UNDER_REVIEW: "bg-amber-50 text-amber-800",
    APPROVED: "bg-emerald-50 text-emerald-700",
    ASSIGNED: "bg-indigo-50 text-indigo-700",
    IN_PROGRESS: "bg-indigo-50 text-indigo-700",
    ON_HOLD: "bg-amber-50 text-amber-800",
    COMPLETED: "bg-emerald-50 text-emerald-700",
    CONFIRMED: "bg-emerald-50 text-emerald-700",
    REJECTED: "bg-rose-50 text-rose-700",
    REOPENED: "bg-amber-50 text-amber-800",
  };
  return (
    <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${colors[status] || "bg-surface-100 text-surface-700"}`}>
      {label || status.replace(/_/g, " ")}
    </span>
  );
}

function DocumentSection({
  title,
  description,
  emptyMessage,
  documents,
  downloadingKey,
  onDownload,
}) {
  return (
    <section className="overflow-hidden rounded-2xl border border-surface-200 bg-white shadow-sm">
      <div className="border-b border-surface-100 p-5 sm:p-6">
        <h2 className="text-lg font-bold text-surface-950">{title}</h2>
        <p className="mt-1 text-sm text-surface-500">{description}</p>
      </div>
      <DocumentList
        documents={documents}
        emptyMessage={emptyMessage}
        downloadingKey={downloadingKey}
        onDownload={onDownload}
      />
    </section>
  );
}

function DocumentList({ documents, emptyMessage, downloadingKey, onDownload }) {
  return documents.length ? (
    <ul className="divide-y divide-surface-100">
      {documents.map((item) => {
        const key = `${item.source}:${item.id}`;
        return (
          <li key={key} className="flex flex-wrap items-center justify-between gap-4 p-5">
            <div className="flex min-w-0 items-start gap-3">
              <span className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-surface-50 text-primary-700">
                {item.source === "RECEIPT" ? (
                  <ReceiptText aria-hidden="true" className="h-5 w-5" />
                ) : (
                  <FileText aria-hidden="true" className="h-5 w-5" />
                )}
              </span>
              <div className="min-w-0">
                <p className="break-words text-sm font-semibold text-surface-900">{item.filename}</p>
                <p className="mt-1 text-xs text-surface-600">
                  {item.document_type_display}
                  {item.property_name ? ` · ${item.property_name}` : ""}
                  {item.tenancy_reference ? ` · ${item.tenancy_reference}` : ""}
                </p>
                {item.description && (
                  <p className="mt-1 text-xs text-surface-500">{item.description}</p>
                )}
                {item.created_at && (
                  <p className="mt-1 text-xs text-surface-500">{formatDate(item.created_at)}</p>
                )}
              </div>
            </div>
            <button
              type="button"
              onClick={() => onDownload(item)}
              disabled={downloadingKey === key}
              aria-label={`Download ${item.filename}`}
              className="inline-flex min-h-10 shrink-0 items-center gap-2 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-primary-800 hover:bg-surface-50 disabled:cursor-wait disabled:opacity-60"
            >
              <Download aria-hidden="true" className="h-4 w-4" />
              {downloadingKey === key ? "Downloading..." : "Download"}
            </button>
          </li>
        );
      })}
    </ul>
  ) : (
    <p className="p-5 text-sm text-surface-600">{emptyMessage}</p>
  );
}

function PaymentStatusBadge({ status, label }) {
  const colors = {
    PAID: "bg-emerald-50 text-emerald-700",
    COMPLETED: "bg-emerald-50 text-emerald-700",
    PARTIALLY_PAID: "bg-amber-50 text-amber-800",
    DUE: "bg-sky-50 text-sky-800",
    PENDING: "bg-amber-50 text-amber-800",
    OVERDUE: "bg-rose-50 text-rose-700",
    FAILED: "bg-rose-50 text-rose-700",
    REVERSED: "bg-surface-100 text-surface-700",
  };
  return (
    <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${colors[status] || "bg-surface-100 text-surface-700"}`}>
      {label || status.replace(/_/g, " ")}
    </span>
  );
}

function PaginationControls({ label, pagination, onPageChange }) {
  return (
    <div className="flex items-center justify-between gap-3 border-t border-surface-100 px-5 py-3">
      <p className="text-xs text-surface-500">
        Page {pagination.page} of {pagination.total_pages}
      </p>
      <div className="flex items-center gap-2">
        <button
          type="button"
          aria-label={`Previous ${label} page`}
          disabled={pagination.page <= 1}
          onClick={() => onPageChange((page) => Math.max(1, page - 1))}
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-surface-300 text-surface-700 hover:bg-surface-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <ChevronLeft aria-hidden="true" className="h-4 w-4" />
        </button>
        <button
          type="button"
          aria-label={`Next ${label} page`}
          disabled={pagination.page >= pagination.total_pages}
          onClick={() => onPageChange((page) => Math.min(pagination.total_pages, page + 1))}
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-surface-300 text-surface-700 hover:bg-surface-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <ChevronRight aria-hidden="true" className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}

function TenancyDetail({ label, value }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-surface-500">{label}</dt>
      <dd className="mt-1 text-sm font-semibold text-surface-900">{value || "Not specified"}</dd>
    </div>
  );
}

function formatCurrency(amount, currency) {
  const formattedAmount = new Intl.NumberFormat(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number(amount));
  return `${currency} ${formattedAmount}`;
}

function formatDate(value) {
  if (!value) return "Date unavailable";
  const date = /^\d{4}-\d{2}-\d{2}$/.test(value)
    ? new Date(`${value}T00:00:00`)
    : new Date(value);
  if (Number.isNaN(date.getTime())) return value || "Date unavailable";
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(date);
}

function formatDateTime(value) {
  if (!value) return "Date unavailable";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function downloadBlob(file, filename) {
  if (!(file instanceof Blob)) {
    throw new Error("The document download response is invalid.");
  }
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.style.display = "none";
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function ResidentAnnouncementsPage() {
  const [announcements, setAnnouncements] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [markingId, setMarkingId] = useState("");

  useEffect(() => {
    let active = true;

    async function loadAnnouncements() {
      setLoading(true);
      setError(null);
      try {
        const response = await apiClient.get(
          `/resident/announcements/?page=${page}&page_size=20`,
        );
        if (active) setAnnouncements(response.data);
      } catch (requestError) {
        if (active) setError(requestError);
      } finally {
        if (active) setLoading(false);
      }
    }

    loadAnnouncements();
    return () => { active = false; };
  }, [page, reloadKey]);

  async function markAsRead(announcement) {
    setMarkingId(announcement.id);
    setError(null);
    try {
      const response = await apiClient.post(
        `/resident/announcements/${announcement.id}/read/`,
      );
      setAnnouncements((current) => ({
        ...current,
        results: current.results.map((item) => (
          item.id === announcement.id
            ? { ...item, is_read: true, read_at: response.data.read_at }
            : item
        )),
      }));
    } catch (requestError) {
      setError(requestError);
    } finally {
      setMarkingId("");
    }
  }

  if (loading && !announcements) {
    return (
      <div role="status" className="rounded-2xl border border-surface-200 bg-white p-6 text-sm text-surface-600 shadow-sm">
        Loading announcements...
      </div>
    );
  }

  if (error && !announcements) {
    return (
      <section className="rounded-2xl border border-rose-200 bg-white p-6 shadow-sm">
        <h1 className="text-lg font-bold text-surface-950">Announcements could not be loaded</h1>
        <p role="alert" className="mt-2 text-sm text-surface-600">
          {error.message || "The announcement service is unavailable. Please try again."}
        </p>
        <button
          type="button"
          onClick={() => setReloadKey((key) => key + 1)}
          className="mt-4 min-h-11 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900"
        >
          Try again
        </button>
      </section>
    );
  }

  return (
    <div className="space-y-5">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">
          Resident portal
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-surface-950">Announcements</h1>
        <p className="mt-1 text-sm leading-6 text-surface-600">
          Updates and notices for your home and community.
        </p>
      </header>

      {error && (
        <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {error.message || "The announcement could not be updated. Please try again."}
        </p>
      )}
      {loading && announcements && (
        <p role="status" className="text-sm text-surface-500">Refreshing announcements...</p>
      )}

      {announcements?.results.length ? (
        <div className="space-y-3">
          {announcements.results.map((announcement) => (
            <article
              key={announcement.id}
              className={`rounded-2xl border bg-white p-5 shadow-sm sm:p-6 ${
                announcement.is_read ? "border-surface-200" : "border-primary-200"
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full bg-primary-50 px-2.5 py-1 text-xs font-semibold text-primary-800">
                      {announcement.announcement_type_display}
                    </span>
                    {!announcement.is_read && (
                      <span className="rounded-full bg-accent-100 px-2.5 py-1 text-xs font-semibold text-primary-900">
                        New
                      </span>
                    )}
                  </div>
                  <h2 className="mt-3 text-lg font-bold text-surface-950">{announcement.title}</h2>
                  <p className="mt-1 text-xs text-surface-500">
                    {formatDateTime(announcement.published_at)}
                    {announcement.property_name ? ` · ${announcement.property_name}` : ""}
                    {announcement.building_name ? ` · ${announcement.building_name}` : ""}
                    {announcement.estate_name ? ` · ${announcement.estate_name}` : ""}
                  </p>
                </div>
                {!announcement.is_read && (
                  <button
                    type="button"
                    onClick={() => markAsRead(announcement)}
                    disabled={markingId === announcement.id}
                    className="inline-flex min-h-10 shrink-0 items-center gap-2 rounded-xl border border-surface-300 px-3 text-sm font-semibold text-primary-800 hover:bg-surface-50 disabled:cursor-wait disabled:opacity-60"
                  >
                    <Check aria-hidden="true" className="h-4 w-4" />
                    {markingId === announcement.id ? "Saving..." : "Mark as read"}
                  </button>
                )}
              </div>
              <p className="mt-4 whitespace-pre-wrap text-sm leading-6 text-surface-700">
                {announcement.body}
              </p>
            </article>
          ))}
        </div>
      ) : (
        <section className="rounded-2xl border border-surface-200 bg-white p-8 text-center shadow-sm">
          <Megaphone aria-hidden="true" className="mx-auto h-8 w-8 text-primary-700" />
          <h2 className="mt-3 text-lg font-bold text-surface-950">No announcements yet</h2>
          <p className="mt-1 text-sm text-surface-600">
            Community updates will appear here when they are published.
          </p>
        </section>
      )}

      {announcements && (
        <PaginationControls
          label="announcements"
          pagination={announcements}
          onPageChange={setPage}
        />
      )}
    </div>
  );
}

const notificationCategories = [
  { key: "rent_due", label: "Rent due reminders" },
  { key: "tenancy_expiring", label: "Tenancy expiry notices" },
  { key: "maintenance_updates", label: "Maintenance request updates" },
  { key: "announcements", label: "Estate announcements" },
];

function getApiErrorMessage(error, fallback) {
  function collectMessages(value) {
    if (typeof value === "string") return [value];
    if (Array.isArray(value)) return value.flatMap(collectMessages);
    if (value && typeof value === "object") {
      return Object.values(value).flatMap(collectMessages);
    }
    return [];
  }

  const validationMessages = collectMessages(error?.errors);
  return validationMessages.length
    ? validationMessages.join(" ")
    : error?.message || fallback;
}

export function ResidentProfilePage() {
  const { user, updateProfile, changePassword } = useAuth();
  const [profile, setProfile] = useState({
    first_name: user?.first_name || "",
    last_name: user?.last_name || "",
    phone_number: user?.phone_number || "",
  });
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileError, setProfileError] = useState("");
  const [profileSuccess, setProfileSuccess] = useState("");
  const [password, setPassword] = useState({
    old_password: "",
    new_password: "",
    new_password_confirm: "",
  });
  const [passwordSaving, setPasswordSaving] = useState(false);
  const [passwordError, setPasswordError] = useState("");
  const [passwordSuccess, setPasswordSuccess] = useState("");
  const [preferences, setPreferences] = useState(null);
  const [preferencesLoading, setPreferencesLoading] = useState(true);
  const [preferencesSaving, setPreferencesSaving] = useState(false);
  const [preferencesError, setPreferencesError] = useState("");
  const [preferencesSuccess, setPreferencesSuccess] = useState("");
  const [preferencesReloadKey, setPreferencesReloadKey] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadPreferences() {
      setPreferencesLoading(true);
      setPreferencesError("");
      try {
        const response = await apiClient.get("/auth/notification-preferences/");
        if (active) setPreferences(response.data);
      } catch (error) {
        if (active) {
          setPreferencesError(
            getApiErrorMessage(error, "Unable to load notification preferences."),
          );
        }
      } finally {
        if (active) setPreferencesLoading(false);
      }
    }

    loadPreferences();
    return () => { active = false; };
  }, [preferencesReloadKey]);

  async function handleProfileSubmit(event) {
    event.preventDefault();
    setProfileError("");
    setProfileSuccess("");
    setProfileSaving(true);
    try {
      const updatedUser = await updateProfile(profile);
      setProfile({
        first_name: updatedUser.first_name || "",
        last_name: updatedUser.last_name || "",
        phone_number: updatedUser.phone_number || "",
      });
      setProfileSuccess("Your contact details have been updated.");
    } catch (error) {
      setProfileError(getApiErrorMessage(error, "Unable to update your contact details."));
    } finally {
      setProfileSaving(false);
    }
  }

  async function handlePasswordSubmit(event) {
    event.preventDefault();
    setPasswordError("");
    setPasswordSuccess("");
    setPasswordSaving(true);
    try {
      await changePassword(password);
      setPassword({ old_password: "", new_password: "", new_password_confirm: "" });
      setPasswordSuccess("Your password has been changed. Your session has been refreshed.");
    } catch (error) {
      setPasswordError(getApiErrorMessage(error, "Unable to change your password."));
    } finally {
      setPasswordSaving(false);
    }
  }

  async function handlePreferencesSubmit(event) {
    event.preventDefault();
    setPreferencesError("");
    setPreferencesSuccess("");
    setPreferencesSaving(true);
    try {
      const response = await apiClient.patch(
        "/auth/notification-preferences/",
        preferences,
      );
      setPreferences(response.data);
      setPreferencesSuccess("Your notification preferences have been saved.");
    } catch (error) {
      setPreferencesError(
        getApiErrorMessage(error, "Unable to save notification preferences."),
      );
    } finally {
      setPreferencesSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">
          Resident portal
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-surface-950">Profile & settings</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-surface-600">
          Keep your contact details current, secure your account, and choose the resident updates you want.
        </p>
      </header>

      <section className="rounded-2xl border border-surface-200 bg-white p-5 shadow-sm sm:p-6">
        <div className="flex items-start gap-3">
          <UserRound aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-primary-700" />
          <div>
            <h2 className="font-semibold text-surface-950">Contact details</h2>
            <p className="mt-1 text-sm leading-6 text-surface-600">
              Your login email is managed by property management and cannot be changed here.
            </p>
          </div>
        </div>
        <form onSubmit={handleProfileSubmit} className="mt-5 space-y-4">
          {profileError && (
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {profileError}
            </p>
          )}
          {profileSuccess && (
            <p role="status" className="rounded-xl border border-accent-200 bg-accent-50 p-3 text-sm text-accent-950">
              {profileSuccess}
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1.5">
              <span className="text-sm font-medium text-surface-700">First name</span>
              <input
                autoComplete="given-name"
                required
                maxLength={150}
                value={profile.first_name}
                onChange={(event) => setProfile((current) => ({ ...current, first_name: event.target.value }))}
                className="min-h-12 w-full rounded-xl border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
              />
            </label>
            <label className="block space-y-1.5">
              <span className="text-sm font-medium text-surface-700">Last name</span>
              <input
                autoComplete="family-name"
                required
                maxLength={150}
                value={profile.last_name}
                onChange={(event) => setProfile((current) => ({ ...current, last_name: event.target.value }))}
                className="min-h-12 w-full rounded-xl border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
              />
            </label>
            <label className="block space-y-1.5">
              <span className="text-sm font-medium text-surface-700">Phone number</span>
              <input
                autoComplete="tel"
                type="tel"
                maxLength={32}
                value={profile.phone_number}
                onChange={(event) => setProfile((current) => ({ ...current, phone_number: event.target.value }))}
                className="min-h-12 w-full rounded-xl border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
              />
            </label>
            <label className="block space-y-1.5">
              <span className="text-sm font-medium text-surface-700">Login email</span>
              <input
                type="email"
                value={user?.email || ""}
                readOnly
                aria-describedby="profile-email-note"
                className="min-h-12 w-full rounded-xl border border-surface-200 bg-surface-50 px-3 text-sm text-surface-500"
              />
              <span id="profile-email-note" className="text-xs text-surface-500">
                Contact property management to change your login email.
              </span>
            </label>
          </div>
          <button
            type="submit"
            disabled={profileSaving}
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900 disabled:opacity-60"
          >
            <Save aria-hidden="true" className="h-4 w-4" />
            {profileSaving ? "Saving..." : "Save contact details"}
          </button>
        </form>
      </section>

      <section className="rounded-2xl border border-surface-200 bg-white p-5 shadow-sm sm:p-6">
        <div className="flex items-start gap-3">
          <LockKeyhole aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-primary-700" />
          <div>
            <h2 className="font-semibold text-surface-950">Change password</h2>
            <p className="mt-1 text-sm leading-6 text-surface-600">
              Confirm your current password and choose a new password that meets the account security requirements.
            </p>
          </div>
        </div>
        <form onSubmit={handlePasswordSubmit} className="mt-5 space-y-4">
          {passwordError && (
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {passwordError}
            </p>
          )}
          {passwordSuccess && (
            <p role="status" className="rounded-xl border border-accent-200 bg-accent-50 p-3 text-sm text-accent-950">
              {passwordSuccess}
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1.5 sm:col-span-2">
              <span className="text-sm font-medium text-surface-700">Current password</span>
              <input
                autoComplete="current-password"
                type="password"
                required
                value={password.old_password}
                onChange={(event) => setPassword((current) => ({ ...current, old_password: event.target.value }))}
                className="min-h-12 w-full rounded-xl border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
              />
            </label>
            <label className="block space-y-1.5">
              <span className="text-sm font-medium text-surface-700">New password</span>
              <input
                autoComplete="new-password"
                type="password"
                required
                value={password.new_password}
                onChange={(event) => setPassword((current) => ({ ...current, new_password: event.target.value }))}
                className="min-h-12 w-full rounded-xl border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
              />
            </label>
            <label className="block space-y-1.5">
              <span className="text-sm font-medium text-surface-700">Confirm new password</span>
              <input
                autoComplete="new-password"
                type="password"
                required
                value={password.new_password_confirm}
                onChange={(event) => setPassword((current) => ({ ...current, new_password_confirm: event.target.value }))}
                className="min-h-12 w-full rounded-xl border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
              />
            </label>
          </div>
          <button
            type="submit"
            disabled={passwordSaving}
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900 disabled:opacity-60"
          >
            <LockKeyhole aria-hidden="true" className="h-4 w-4" />
            {passwordSaving ? "Changing..." : "Change password"}
          </button>
        </form>
      </section>

      <section className="rounded-2xl border border-surface-200 bg-white p-5 shadow-sm sm:p-6">
        <div>
          <h2 className="font-semibold text-surface-950">In-app notification preferences</h2>
          <p className="mt-1 text-sm leading-6 text-surface-600">
            Choose the resident updates you want. These settings are saved for the in-app notifications planned for this portal.
          </p>
        </div>
        {preferencesError && (
          <p role="alert" className="mt-4 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
            {preferencesError}
          </p>
        )}
        {preferencesSuccess && (
          <p role="status" className="mt-4 rounded-xl border border-accent-200 bg-accent-50 p-3 text-sm text-accent-950">
            {preferencesSuccess}
          </p>
        )}
        {preferencesLoading ? (
          <p role="status" className="mt-4 text-sm text-surface-500">
            Loading notification preferences...
          </p>
        ) : preferencesError && !preferences ? (
          <button
            type="button"
            onClick={() => setPreferencesReloadKey((key) => key + 1)}
            className="mt-4 min-h-11 rounded-xl border border-surface-300 px-4 text-sm font-semibold text-surface-700 hover:bg-surface-50"
          >
            Try again
          </button>
        ) : preferences ? (
          <form onSubmit={handlePreferencesSubmit} className="mt-4 space-y-4">
            <fieldset className="space-y-3">
              <legend className="sr-only">In-app notification categories</legend>
              {notificationCategories.map(({ key, label }) => (
                <label key={key} className="flex min-h-11 items-center gap-3 rounded-xl border border-surface-200 px-3 py-2">
                  <input
                    type="checkbox"
                    checked={Boolean(preferences[key])}
                    onChange={(event) => {
                      setPreferences((current) => ({ ...current, [key]: event.target.checked }));
                      setPreferencesSuccess("");
                    }}
                    className="h-4 w-4 rounded border-surface-300 text-primary-800 focus:ring-primary-600"
                  />
                  <span className="text-sm font-medium text-surface-700">{label}</span>
                </label>
              ))}
            </fieldset>
            <button
              type="submit"
              disabled={preferencesSaving}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900 disabled:opacity-60"
            >
              <Save aria-hidden="true" className="h-4 w-4" />
              {preferencesSaving ? "Saving..." : "Save preferences"}
            </button>
          </form>
        ) : null}
      </section>
    </div>
  );
}
