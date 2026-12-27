import { Link } from "react-router";
import { useHasPermission } from "../hooks/usePermissions";

/**
 * Links its children to the resources that use a source. Just the children when
 * that list would be empty: the source has no records, or the viewer can't read it.
 */
export default function SourceRecordsLink({ source, recordCount, children }) {
  const canReadSource = useHasPermission(`source:read:${source}`);
  if (!recordCount || !canReadSource) return children;

  return (
    <Link
      to={`/?${new URLSearchParams({ page_size: 100, source })}`}
      className="font-medium text-primary underline"
    >
      {children}
    </Link>
  );
}

/** "GEM (2,480)", with the count linked. Just the name while it is unknown. */
export function SourceNameWithCount({ source, name, recordCount }) {
  if (recordCount == null) return name;

  return (
    <>
      {name} (
      <SourceRecordsLink source={source} recordCount={recordCount}>
        {recordCount.toLocaleString()}
      </SourceRecordsLink>
      )
    </>
  );
}
