import { marked } from "marked";
import { useMemo, useState } from "react";
import Tabs from "../components/Tabs";
import { DataTable, ErrorBox, Loading, Note } from "../components/ui";
import { useApi } from "../lib/api";
import type { J } from "../lib/types";

const DOCS = [
  { id: "research_log", label: "Research Log" },
  { id: "results", label: "Ergebnisse" },
  { id: "literature", label: "Literatur" },
  { id: "methodology", label: "Methodik" },
  { id: "cost_model", label: "Kostenmodell" },
  { id: "roadmap", label: "Roadmap" },
  { id: "readme", label: "README" },
] as const;
type DocId = (typeof DOCS)[number]["id"];

export default function Reports() {
  const [doc, setDoc] = useState<DocId>("research_log");
  return (
    <div>
      <Tabs tabs={DOCS} value={doc} onChange={setDoc} />
      {doc === "literature" ? <Literature /> : <Doc name={doc} />}
    </div>
  );
}

function Doc({ name }: { name: string }) {
  const { data, error, loading } = useApi<{ markdown: string }>(`/api/docs/${name}`);
  const html = useMemo(() => (data ? (marked.parse(data.markdown, { async: false }) as string) : ""), [data]);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  return <article className="md max-w-5xl rounded-lg border border-line bg-surface p-5" dangerouslySetInnerHTML={{ __html: html }} />;
}

function Literature() {
  const { data, error, loading } = useApi<J>("/api/literature");
  const [q, setQ] = useState("");
  const rows: J[] = useMemo(() => {
    const all: J[] = data?.studies ?? [];
    const s = q.toLowerCase();
    return s ? all.filter((x) => JSON.stringify(x).toLowerCase().includes(s)) : all;
  }, [data, q]);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  return (
    <div className="space-y-3">
      <Note>{data?.note}</Note>
      <input className="w-80 rounded border border-line bg-surface2 px-2 py-1 text-sm text-ink" placeholder="Suche (Autor, Thema, Jahr …)" value={q} onChange={(e) => setQ(e.target.value)} />
      <DataTable rows={rows} cols={[
        { key: "authors", label: "Autoren" }, { key: "year", label: "Jahr", align: "right" },
        { key: "title", label: "Titel", render: (x) => <span className="whitespace-normal">{x.title}</span> },
        { key: "venue", label: "Quelle", render: (x) => <span className="whitespace-normal">{x.venue}</span> },
        { key: "doi", label: "DOI / Link", render: (x) => (x.doi ? <a className="text-s1 underline" href={`https://doi.org/${x.doi}`} target="_blank" rel="noreferrer">{x.doi}</a> : x.url ? <a className="text-s1 underline" href={x.url} target="_blank" rel="noreferrer">Link</a> : "–") },
        { key: "verified", label: "verifiziert", render: (x) => (x.verified ? <span className="text-good">✓</span> : <span className="text-warn">offen</span>) },
        { key: "used_for", label: "verwendet für", render: (x) => <span className="whitespace-normal">{x.used_for}</span> },
      ]} max={200} />
    </div>
  );
}
