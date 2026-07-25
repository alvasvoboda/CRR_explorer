# Security Boundary

All project work is confined to this Git repository.

- The application uses only repo-local files and public CAISO/OASIS web data,
  including public CAISO real-time price-map pages and associated public assets.
- Package registries may be contacted only to install documented dependencies.
- No proprietary credentials, external filesystem paths, home-directory data, or
  private integrations are required or accessed.
- Raw downloads, normalized data, caches, fixtures, and node geolocation references
  remain inside this repository.
- Node coordinates are never inferred or invented. Unresolved identifiers are
  reported as unmapped.
- Deliberate node-reference refreshes persist their raw inputs and provenance inside
  the repository; routine visualization never requires continuous scraping.
- No proprietary credentials are required for the currently implemented ingestion,
  reference-refresh, matching, or local visualization scope.
