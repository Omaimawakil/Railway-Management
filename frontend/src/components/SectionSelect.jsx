import { useApi } from "../hooks/useApi";
import { sectionLabel } from "../utils/format";

export default function SectionSelect({ id, value, onChange, placeholder = "All sections" }) {
  const { data } = useApi("/sections");
  const sections = Array.isArray(data) ? data : [];
  return (
    <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{placeholder}</option>
      {sections.map((s) => (
        <option key={s.section_id} value={s.section_id}>{sectionLabel(s)}</option>
      ))}
    </select>
  );
}
