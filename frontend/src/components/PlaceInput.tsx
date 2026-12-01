import { useQuery } from "@tanstack/react-query";
import { useId, useState } from "react";
import { geocode } from "../api/client";
import type { Place } from "../api/types";
import { useDebounced } from "../hooks/useDebounced";

export interface PlaceValue {
  text: string;
  place: Place | null; // set once the user picks a suggestion
}

interface Props {
  label: string;
  value: PlaceValue;
  onChange: (v: PlaceValue) => void;
  placeholder?: string;
}

export function PlaceInput({ label, value, onChange, placeholder }: Props) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const term = useDebounced(value.text.trim(), 600); // Nominatim allows ~1 request/second
  const enabled = open && !value.place && term.length >= 3;
  const { data = [], isFetching } = useQuery({
    queryKey: ["geocode", term],
    queryFn: ({ signal }) => geocode(term, signal),
    enabled,
    staleTime: 10 * 60_000,
  });

  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={value.text}
        placeholder={placeholder}
        autoComplete="off"
        onChange={(e) => {
          onChange({ text: e.target.value, place: null });
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
      />
      {enabled && open && (data.length > 0 || isFetching) && (
        <ul className="suggestions" role="listbox">
          {isFetching && data.length === 0 && <li className="muted">Searching…</li>}
          {data.map((p) => (
            <li
              key={`${p.lat},${p.lon}`}
              role="option"
              aria-selected={false}
              onMouseDown={() => {
                onChange({ text: p.label, place: p });
                setOpen(false);
              }}
            >
              {p.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
