import React from "react";
import { Moon, Sun } from "lucide-react";
import { useTheme } from "../../contexts/ThemeContext";

export function ThemeToggle({ className = "" }) {
  const { theme, toggleTheme } = useTheme();
  const nextTheme = theme === "dark" ? "light" : "dark";
  const Icon = theme === "dark" ? Sun : Moon;

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={`Switch to ${nextTheme} mode`}
      title={`Switch to ${nextTheme} mode`}
      className={`flex h-10 w-10 items-center justify-center rounded-lg text-surface-600 transition-colors hover:bg-surface-100 hover:text-primary-700 ${className}`}
    >
      <Icon aria-hidden="true" className="h-5 w-5" />
    </button>
  );
}
