import React from "react";

export function Input({
  label,
  error,
  helperText,
  icon: Icon,
  className = "",
  id,
  required,
  type = "text",
  ...props
}) {
  const inputId = id || (label ? label.toLowerCase().replace(/\s+/g, "-") : undefined);

  return (
    <div className="w-full space-y-1">
      {label && (
        <label
          htmlFor={inputId}
          className="block text-xs font-medium text-surface-700"
        >
          {label} {required && <span className="text-rose-500">*</span>}
        </label>
      )}

      <div className="relative">
        {Icon && (
          <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-surface-400">
            <Icon className="w-4 h-4" />
          </div>
        )}
        <input
          id={inputId}
          type={type}
          required={required}
          className={`w-full text-sm rounded-lg border bg-white transition-colors placeholder:text-surface-400 focus:outline-none focus:ring-2 focus:ring-offset-0 disabled:bg-surface-50 disabled:text-surface-400 ${
            Icon ? "pl-9" : "pl-3"
          } pr-3 py-2 ${
            error
              ? "border-rose-300 text-rose-900 focus:border-rose-500 focus:ring-rose-200"
              : "border-surface-300 text-surface-900 focus:border-primary-600 focus:ring-primary-100"
          } ${className}`}
          {...props}
        />
      </div>

      {error ? (
        <p className="text-[11px] text-rose-600 font-medium">{error}</p>
      ) : helperText ? (
        <p className="text-[11px] text-surface-500">{helperText}</p>
      ) : null}
    </div>
  );
}

