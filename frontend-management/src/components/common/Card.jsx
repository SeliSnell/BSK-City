import React from "react";

export function Card({ children, className = "", title, subtitle, headerAction }) {
  return (
    <div className={`bg-white rounded-xl border border-surface-200 shadow-sm overflow-hidden ${className}`}>
      {(title || subtitle || headerAction) && (
        <div className="px-6 py-4 border-b border-surface-100 flex items-center justify-between">
          <div>
            {title && <h3 className="text-base font-semibold text-surface-900">{title}</h3>}
            {subtitle && <p className="text-xs text-surface-500 mt-0.5">{subtitle}</p>}
          </div>
          {headerAction && <div>{headerAction}</div>}
        </div>
      )}
      <div className="p-6">{children}</div>
    </div>
  );
}

