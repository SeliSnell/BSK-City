import React, { useEffect, useState } from "react";
import { BedDouble, Plus, Ruler, SquarePen, Trash2, X } from "lucide-react";
import apiClient from "../../api/client";
import { Badge } from "../../components/common/Badge";
import { Button } from "../../components/common/Button";
import { Card } from "../../components/common/Card";
import { Input } from "../../components/common/Input";
import {
  getAllRecords,
  getApiErrorMessage,
  getStatusLabel,
} from "../../utils/propertyData";

const unitTypes = [
  ["APARTMENT", "Apartment"],
  ["ROOM", "Room"],
  ["OFFICE", "Office"],
  ["SHOP", "Shop"],
  ["PARKING", "Parking"],
  ["STORAGE", "Storage"],
  ["OTHER", "Other"],
];
const occupancyStatuses = [
  ["NOT_APPLICABLE", "Not applicable"],
  ["VACANT", "Vacant"],
  ["OCCUPIED", "Occupied"],
  ["RESERVED", "Reserved"],
];

const emptyUnit = {
  unit_reference: "",
  unit_name: "",
  unit_type: "APARTMENT",
  bedrooms: "0",
  bathrooms: "0",
  floor: "",
  size: "",
  occupancy_status: "VACANT",
  notes: "",
};

function UnitField({ label, value, onChange, options }) {
  return (
    <label className="block space-y-1">
      <span className="block text-xs font-medium text-surface-700">{label}</span>
      <select
        value={value}
        onChange={onChange}
        className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
      >
        {options.map(([optionValue, optionLabel]) => (
          <option key={optionValue} value={optionValue}>{optionLabel}</option>
        ))}
      </select>
    </label>
  );
}

export function PropertyUnitsPanel({ property }) {
  const [units, setUnits] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [formError, setFormError] = useState("");
  const [editingUnit, setEditingUnit] = useState(null);
  const [form, setForm] = useState(emptyUnit);
  const [saving, setSaving] = useState(false);

  async function loadUnits() {
    setLoading(true);
    setLoadError("");
    try {
      setUnits(await getAllRecords(`/units/?property=${property.id}`));
    } catch (error) {
      setLoadError(getApiErrorMessage(error, "Unable to load property units."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadUnits();
  }, [property.id]);

  function startCreate() {
    setEditingUnit(true);
    setForm(emptyUnit);
    setFormError("");
  }

  function startEdit(unit) {
    setEditingUnit(unit);
    setForm({
      unit_reference: unit.unit_reference,
      unit_name: unit.unit_name,
      unit_type: unit.unit_type,
      bedrooms: String(unit.bedrooms ?? 0),
      bathrooms: String(unit.bathrooms ?? 0),
      floor: unit.floor ?? "",
      size: unit.size ?? "",
      occupancy_status: unit.occupancy_status,
      notes: unit.notes || "",
    });
    setFormError("");
  }

  function updateField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function saveUnit(event) {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    const payload = {
      ...form,
      property: property.id,
      bedrooms: Number(form.bedrooms),
      bathrooms: form.bathrooms || "0",
      floor: form.floor === "" ? null : Number(form.floor),
      size: form.size === "" ? null : form.size,
    };
    try {
      if (editingUnit && editingUnit !== true) {
        await apiClient.patch(`/units/${editingUnit.id}/`, payload);
      } else {
        await apiClient.post("/units/", payload);
      }
      setEditingUnit(null);
      await loadUnits();
    } catch (error) {
      setFormError(getApiErrorMessage(error, "Unable to save unit."));
    } finally {
      setSaving(false);
    }
  }

  async function deleteUnit(unit) {
    if (!window.confirm(`Delete ${unit.unit_name}?`)) return;
    setLoadError("");
    try {
      await apiClient.delete(`/units/${unit.id}/`);
      await loadUnits();
    } catch (error) {
      setLoadError(getApiErrorMessage(error, "Unable to delete unit."));
    }
  }

  return (
    <Card
      title="Units"
      subtitle="Manage separately occupiable spaces attached to this property."
      headerAction={
        <Button size="sm" onClick={startCreate}>
          <Plus className="h-4 w-4" /> Add unit
        </Button>
      }
    >
      {loadError && (
        <div role="alert" className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {loadError}
          <button type="button" className="ml-2 font-semibold underline" onClick={loadUnits}>
            Try again
          </button>
        </div>
      )}

      {loading ? (
        <p className="py-6 text-center text-sm text-surface-500">Loading units...</p>
      ) : units.length === 0 ? (
        <div className="rounded-xl border border-dashed border-surface-300 px-5 py-10 text-center">
          <p className="text-sm font-semibold text-surface-800">No units recorded</p>
          <p className="mt-1 text-sm text-surface-500">
            Add an apartment, room, office, or other independently occupiable space.
          </p>
          <Button className="mt-4" onClick={startCreate}>
            <Plus className="h-4 w-4" /> Add first unit
          </Button>
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {units.map((unit) => (
            <article key={unit.id} className="rounded-xl border border-surface-200 p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-semibold text-surface-950">{unit.unit_name}</p>
                  <p className="mt-1 text-xs text-surface-500">
                    {unit.unit_reference} · {getStatusLabel(unit.unit_type)}
                  </p>
                </div>
                <Badge
                  variant={
                    unit.occupancy_status === "OCCUPIED"
                      ? "success"
                      : unit.occupancy_status === "VACANT"
                        ? "info"
                        : "warning"
                  }
                >
                  {getStatusLabel(unit.occupancy_status)}
                </Badge>
              </div>
              <div className="mt-4 flex flex-wrap gap-x-4 gap-y-2 text-xs text-surface-500">
                <span className="inline-flex items-center gap-1">
                  <BedDouble className="h-3.5 w-3.5" />
                  {unit.bedrooms} bd · {unit.bathrooms} ba
                </span>
                {unit.floor !== null && unit.floor !== undefined && (
                  <span>Floor {unit.floor}</span>
                )}
                {unit.size && (
                  <span className="inline-flex items-center gap-1">
                    <Ruler className="h-3.5 w-3.5" />
                    {unit.size} m²
                  </span>
                )}
              </div>
              {unit.notes && <p className="mt-3 text-xs leading-5 text-surface-500">{unit.notes}</p>}
              <div className="mt-4 flex justify-end gap-2 border-t border-surface-100 pt-3">
                <Button size="sm" variant="ghost" onClick={() => startEdit(unit)}>
                  <SquarePen className="h-3.5 w-3.5" /> Edit
                </Button>
                <Button size="sm" variant="ghost" className="text-rose-600 hover:text-rose-700" onClick={() => deleteUnit(unit)}>
                  <Trash2 className="h-3.5 w-3.5" /> Delete
                </Button>
              </div>
            </article>
          ))}
        </div>
      )}

      {editingUnit !== null && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-surface-950/50 p-4"
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !saving) setEditingUnit(null);
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="unit-dialog-title"
            className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white shadow-xl"
          >
            <div className="flex items-center justify-between border-b border-surface-100 px-6 py-4">
              <div>
                <h2 id="unit-dialog-title" className="font-semibold text-surface-950">
                  {editingUnit === true ? "Add unit" : "Edit unit"}
                </h2>
                <p className="mt-1 text-xs text-surface-500">{property.property_name}</p>
              </div>
              <button
                type="button"
                aria-label="Close unit form"
                disabled={saving}
                onClick={() => setEditingUnit(null)}
                className="rounded-lg p-2 text-surface-500 hover:bg-surface-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={saveUnit} className="space-y-5 px-6 py-5">
              {formError && (
                <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                  {formError}
                </div>
              )}
              <div className="grid gap-4 sm:grid-cols-2">
                <Input
                  label="Unit reference"
                  required
                  value={form.unit_reference}
                  onChange={(event) => updateField("unit_reference", event.target.value)}
                  placeholder="e.g. A-01"
                />
                <Input
                  label="Unit name"
                  required
                  value={form.unit_name}
                  onChange={(event) => updateField("unit_name", event.target.value)}
                  placeholder="e.g. Apartment 1"
                />
                <UnitField
                  label="Unit type"
                  value={form.unit_type}
                  onChange={(event) => updateField("unit_type", event.target.value)}
                  options={unitTypes}
                />
                <UnitField
                  label="Occupancy status"
                  value={form.occupancy_status}
                  onChange={(event) => updateField("occupancy_status", event.target.value)}
                  options={occupancyStatuses}
                />
                <Input
                  label="Bedrooms"
                  type="number"
                  min="0"
                  step="1"
                  value={form.bedrooms}
                  onChange={(event) => updateField("bedrooms", event.target.value)}
                />
                <Input
                  label="Bathrooms"
                  type="number"
                  min="0"
                  step="0.5"
                  value={form.bathrooms}
                  onChange={(event) => updateField("bathrooms", event.target.value)}
                />
                <Input
                  label="Floor"
                  type="number"
                  step="1"
                  value={form.floor}
                  onChange={(event) => updateField("floor", event.target.value)}
                />
                <Input
                  label="Size (m²)"
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.size}
                  onChange={(event) => updateField("size", event.target.value)}
                />
              </div>
              <label className="block space-y-1">
                <span className="block text-xs font-medium text-surface-700">Notes</span>
                <textarea
                  rows={3}
                  value={form.notes}
                  onChange={(event) => updateField("notes", event.target.value)}
                  className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
                />
              </label>
              <div className="flex justify-end gap-2 border-t border-surface-100 pt-4">
                <Button type="button" variant="secondary" disabled={saving} onClick={() => setEditingUnit(null)}>
                  Cancel
                </Button>
                <Button type="submit" loading={saving}>
                  {editingUnit === true ? "Create unit" : "Save changes"}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </Card>
  );
}
