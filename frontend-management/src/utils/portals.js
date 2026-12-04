export const PORTAL_ROLES = {
  management: ["SUPER_ADMIN", "ORG_ADMIN", "PROPERTY_MANAGER", "FINANCE_OFFICER"],
  operations: ["SUPER_ADMIN", "ORG_ADMIN", "ESTATE_OFFICER", "CONTRACTOR"],
  resident: ["SUPER_ADMIN", "TENANT"],
  owner: ["SUPER_ADMIN", "PROPERTY_OWNER"],
};

export const PORTAL_PATHS = {
  management: "/dashboard",
  operations: "/operations/dashboard",
  resident: "/resident/dashboard",
  owner: "/owner/dashboard",
};

export function getPrimaryPortal(role) {
  if (["SUPER_ADMIN", "ORG_ADMIN", "PROPERTY_MANAGER", "FINANCE_OFFICER"].includes(role)) {
    return "management";
  }
  if (["ESTATE_OFFICER", "CONTRACTOR"].includes(role)) return "operations";
  if (role === "TENANT") return "resident";
  if (role === "PROPERTY_OWNER") return "owner";
  return null;
}
