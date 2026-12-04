import React from "react";
import { Wrench, ClipboardCheck, Key, AlertTriangle } from "lucide-react";
import { Card } from "../../components/common/Card";

export function OperationsDashboardPage() {
  const opStats = [
    { title: "Pending Repairs", count: "8", icon: Wrench, color: "text-amber-600" },
    { title: "Scheduled Inspections", count: "3", icon: ClipboardCheck, color: "text-sky-600" },
    { title: "Handovers Pending", count: "2", icon: Key, color: "text-emerald-600" },
    { title: "Urgent Attention", count: "1", icon: AlertTriangle, color: "text-rose-600" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-surface-900 tracking-tight">Operations Dashboard</h1>
        <p className="text-xs text-surface-500 mt-1">
          Estate maintenance jobs, field inspections, contractor assignments, and unit handovers.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {opStats.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.title}>
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-surface-500">{item.title}</span>
                <div className={`p-2 rounded-lg bg-surface-50 ${item.color}`}>
                  <Icon className="w-4 h-4" />
                </div>
              </div>
              <p className="text-2xl font-bold text-surface-900 mt-3">{item.count}</p>
            </Card>
          );
        })}
      </div>

      <Card title="Active Maintenance Queue" subtitle="Current work orders and urgent tenant requests">
        <p className="text-xs text-surface-500">
          Work orders and maintenance tasks will populate here as requests are submitted by residents or created by officers.
        </p>
      </Card>
    </div>
  );
}

