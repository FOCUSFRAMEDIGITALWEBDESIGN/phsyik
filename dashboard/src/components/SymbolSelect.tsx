import { SYMBOLS, type Sym } from "../lib/types";
import { Select } from "./ui";

export default function SymbolSelect({ value, onChange }: { value: Sym; onChange: (s: Sym) => void }) {
  return <Select label="Markt" value={value} options={SYMBOLS} onChange={onChange} />;
}
