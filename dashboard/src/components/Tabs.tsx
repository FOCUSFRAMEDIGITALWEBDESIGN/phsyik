export default function Tabs<T extends string>({ tabs, value, onChange }: { tabs: readonly { id: T; label: string }[]; value: T; onChange: (t: T) => void }) {
  return (
    <div className="mb-4 flex flex-wrap gap-1 border-b border-line">
      {tabs.map((t) => (
        <button key={t.id} onClick={() => onChange(t.id)}
          className={`-mb-px border-b-2 px-3 py-1.5 text-sm ${t.id === value ? "border-s1 text-ink" : "border-transparent text-ink2 hover:text-ink"}`}>
          {t.label}
        </button>
      ))}
    </div>
  );
}
