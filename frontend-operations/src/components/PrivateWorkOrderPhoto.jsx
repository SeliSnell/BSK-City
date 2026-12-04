import React, { useEffect, useState } from "react";
import apiClient from "../api/client";

export function PrivateWorkOrderPhoto({ photo }) {
  const [src, setSrc] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    let objectUrl = "";
    setSrc("");
    setError("");

    apiClient
      .get(photo.download_url, { responseType: "blob" })
      .then((blob) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      })
      .catch(() => {
        if (active) setError("Photo could not be loaded.");
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [photo.download_url]);

  if (error) {
    return <p className="text-xs text-rose-700">{error}</p>;
  }
  if (!src) {
    return <p className="text-xs text-surface-500">Loading photo...</p>;
  }
  return (
    <img
      src={src}
      alt={photo.original_filename}
      className="h-40 w-full rounded-lg border border-surface-200 object-cover"
    />
  );
}
