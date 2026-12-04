import React from "react";
import { Home, Calendar, CreditCard, Wrench, Megaphone, FileText } from "lucide-react";
import { Card } from "../../components/common/Card";
import { Badge } from "../../components/common/Badge";
import { Button } from "../../components/common/Button";

export function ResidentDashboardPage() {
  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <div className="bg-primary-950 text-white rounded-2xl p-6 shadow-sm">
        <Badge variant="primary" className="mb-2 bg-primary-800 text-accent-300 border-primary-700">
          Active Tenancy
        </Badge>
        <h1 className="text-xl font-bold">Welcome Home</h1>
        <p className="text-xs text-surface-300 mt-1">
          BSK Residence 001 · East Legon Hills, Accra
        </p>

        <div className="mt-6 pt-4 border-t border-primary-900 grid grid-cols-2 sm:grid-cols-3 gap-4">
          <div>
            <span className="text-[10px] text-surface-400 block uppercase">Next Rent Due</span>
            <span className="text-sm font-semibold">15 Dec 2026</span>
          </div>
          <div>
            <span className="text-[10px] text-surface-400 block uppercase">Outstanding</span>
            <span className="text-sm font-semibold text-accent-400">GH₵ 0.00</span>
          </div>
          <div>
            <span className="text-[10px] text-surface-400 block uppercase">Agreement</span>
            <span className="text-sm font-semibold">Active · 1 Year</span>
          </div>
        </div>
      </div>

      {/* Quick Action Buttons */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <Button variant="outline" className="h-20 flex-col gap-1.5 border-surface-200">
          <CreditCard className="w-5 h-5 text-primary-700" />
          <span className="text-xs font-medium">Make Payment</span>
        </Button>
        <Button variant="outline" className="h-20 flex-col gap-1.5 border-surface-200">
          <Wrench className="w-5 h-5 text-accent-600" />
          <span className="text-xs font-medium">Report Issue</span>
        </Button>
        <Button variant="outline" className="h-20 flex-col gap-1.5 border-surface-200">
          <FileText className="w-5 h-5 text-surface-700" />
          <span className="text-xs font-medium">My Receipts</span>
        </Button>
        <Button variant="outline" className="h-20 flex-col gap-1.5 border-surface-200">
          <Megaphone className="w-5 h-5 text-amber-600" />
          <span className="text-xs font-medium">Announcements</span>
        </Button>
      </div>

      {/* Recent Activity */}
      <Card title="Recent Activity" subtitle="Updates on your tenancy and payments">
        <p className="text-xs text-surface-500">
          No pending maintenance requests or payment overdue notices.
        </p>
      </Card>
    </div>
  );
}

