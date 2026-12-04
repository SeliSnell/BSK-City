import React from "react";
import { BrowserRouter } from "react-router-dom";
import { AuthProvider } from "./contexts/AuthContext";
import { ResidentProvider } from "./contexts/ResidentContext";
import { ThemeProvider } from "./contexts/ThemeContext";
import { AppRoutes } from "./routes/AppRoutes";

export default function App() {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <AuthProvider>
          <ResidentProvider>
            <AppRoutes />
          </ResidentProvider>
        </AuthProvider>
      </BrowserRouter>
    </ThemeProvider>
  );
}
