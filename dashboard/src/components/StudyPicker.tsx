import { useEffect } from "react";
import { useApi } from "../lib/api";
import type { StudyRow } from "../lib/types";
import { ErrorBox, Loading } from "./ui";

export function useStudies() {
  return useApi<{ generated: string; studies: StudyRow[] }>("/api/studies");
}

/** Study selector bound to the URL hash query (?study=...), shared across sections. */
export function getHashParam(k: string): string | null {
  const q = window.location.hash.split("?")[1];
  return q ? new URLSearchParams(q).get(k) : null;
}
export function setHashParam(k: string, v: string) {
  const [base, q] = window.location.hash.split("?");
  const p = new URLSearchParams(q ?? "");
  p.set(k, v);
  history.replaceState(null, "", `${base || "#"}?${p.toString()}`);
}

export default function StudyPicker({ value, onChange }: { value: string | null; onChange: (f: string) => void }) {
  const { data, error, loading } = useStudies();
  useEffect(() => {
    if (data && data.studies.length && (!value || !data.studies.some((s) => s.file === value))) {
      const fromHash = getHashParam("study");
      const pick = data.studies.find((s) => s.file === fromHash) ?? data.studies[0];
      onChange(pick.file);
    }
  }, [data, value, onChange]);
  if (loading && !data) return <Loading what="Lade Studienindex" />;
  if (error) return <ErrorBox error={error} />;
  if (!data?.studies.length) return <ErrorBox error="Noch keine Studien vorhanden (python -m quant_engine studies)." />;
  return (
    <label className="flex items-center gap-2 text-xs text-ink2">
      Studie
      <select className="max-w-md rounded border border-line bg-surface2 px-2 py-1 text-sm text-ink" value={value ?? ""}
        onChange={(e) => { onChange(e.target.value); setHashParam("study", e.target.value); }}>
        {data.studies.map((s) => (
          <option key={s.file} value={s.file}>
            {s.study} · {s.instrument} · {s.timeframe} · {s.verdict.split(" ")[0]}
          </option>
        ))}
      </select>
    </label>
  );
}
