export default function SectionHeader({ title, children }) {
  return (
    <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line pb-2">
      <h2 className="text-left text-base font-semibold text-ink">{title}</h2>
      {children}
    </div>
  );
}
