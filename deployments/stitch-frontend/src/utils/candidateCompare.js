// Helpers for the `compare` object on the merge-candidate detail response:
// one entry per field with a backend-computed status and per-source values
// sorted winner-first. The backend omits null values (a resource with no
// value has no entry) but includes "" as a real value.

export function compareEntry(compare, field) {
  return compare?.find((entry) => entry.field === field) ?? null;
}

export function valueEntryForResource(entry, resourceId) {
  return entry?.values.find((v) => v.resource_id === resourceId) ?? null;
}

const EARTH_RADIUS_KM = 6371;

function toRadians(degrees) {
  return (degrees * Math.PI) / 180;
}

function coordinatesForResource(compare, resourceId) {
  const latitude = valueEntryForResource(
    compareEntry(compare, "latitude"),
    resourceId,
  )?.value;
  const longitude = valueEntryForResource(
    compareEntry(compare, "longitude"),
    resourceId,
  )?.value;
  // Loose null checks: 0 is a real coordinate.
  if (latitude == null || longitude == null) return null;
  return { latitude, longitude };
}

// Great-circle (haversine) distance between a candidate's two resources, using
// the same coordinates the comparison shows. Null when either resource lacks
// coordinates, or when the candidate doesn't have exactly two resources, since
// a larger group has no single distance.
export function distanceBetweenResourcesKm(compare, resourceIds) {
  if (resourceIds?.length !== 2) return null;

  const [from, to] = resourceIds.map((id) =>
    coordinatesForResource(compare, id),
  );
  if (!from || !to) return null;

  const latitudeDelta = toRadians(to.latitude - from.latitude);
  const longitudeDelta = toRadians(to.longitude - from.longitude);
  const a =
    Math.sin(latitudeDelta / 2) ** 2 +
    Math.cos(toRadians(from.latitude)) *
      Math.cos(toRadians(to.latitude)) *
      Math.sin(longitudeDelta / 2) ** 2;
  // Rounding can push `a` just past 1 for opposite points on the globe.
  return 2 * EARTH_RADIUS_KM * Math.asin(Math.sqrt(Math.min(1, a)));
}
