# CAISO OASIS Report Discovery

Discovery and live validation were limited to public CAISO/OASIS sources.

## What is implemented

The application has a configurable SingleZip/GroupZip fetcher, 31-day date chunking,
raw response caching, ZIP/CSV/XML parsing, OASIS error recognition, ingestion audit
records, source-row preservation, and a conservative common projection.

Registered report entries:

- `CRR_CLEARING` — auction clearing prices by APNode.
- `CRR_INVENTORY` — daily CRR inventory.
- `PUB_CRR_BID_MONTHLY_GRP` — candidate monthly public-bid group.
- `PUB_CRR_BID_SEASONAL_GRP` — candidate annual/seasonal public-bid group.

## Live observations

A public `CRR_CLEARING` request for January 1–2, 2020 succeeded and returned 9,516 CSV
rows. Observed columns included:

`MARKET_NAME`, `APNODE_ID`, `APNODE_ID_PRICE`, `TIME_OF_USE`,
`START_DATE_GMT`, `END_DATE_GMT`, and `XML_DATA_ITEM`.

The common projection recognizes `APNODE_ID`, its price, and date aliases. Full rows
remain available in `raw_json`.

A current `CRR_INVENTORY` request returned OASIS error 1001 with the selector pattern
shown in the older public specification. Inventory is therefore fixture-tested but not
claimed as a currently working live report.

The published specification is inconsistent about the monthly bid group spelling:
`PUB_CRR_BID_MONTHLY_GRP` appears in one place and
`PUB_CRR_BID_MTHLY_GRP` in an example. Neither public-bid group is claimed as
live-validated.

## Node/reference reports inspected

Bounded live requests for July 20–21, 2026 returned ZIP/CSV:

- `ATL_PNODE`: PNode identifiers, type/description, effective dates, and
  convergence-bidding fields; no coordinates.
- `ATL_APNODE`: APNode identifiers, type, `CRR_SOURCE_SINK`, effective dates, and
  convergence-bidding fields; no coordinates.

The specification also identifies `ATL_LDF`, `ATL_RESOURCE`, `ATL_LAP`, and `ATL_HUB`
as candidate reference reports. Their current schemas are not implemented or assumed.

## Defensive schema policy

Different CRR families are not flattened into a claimed universal schema. Header names
are normalized mechanically, selected common aliases are projected for search/map use,
and every source field remains in sorted JSON. Unknown or changed fields are therefore
visible instead of discarded.

## Remaining uncertainties

- Current Inventory market-name and selector behavior.
- Current monthly/seasonal public-bid GroupZip IDs and parameters.
- Historical retention and schema variation.
- Report-specific meaning and units for metrics.
- APNode-to-PNode mapping semantics across network-model vintages.

## Public sources

- OASIS interface specification:
  https://www.caiso.com/Documents/OASIS-InterfaceSpecification_v5_1_2Clean_Fall2017Release.pdf
- OASIS portal:
  https://www.caiso.com/systems-applications/portals-applications/open-access-same-time-information-system-oasis
- CRR Inventory change notice:
  https://www.caiso.com/notices/changes-to-the-open-access-same-time-information-system-oasis-congestion-revenue-right-crr-inventory-report
- Network-model mapping library:
  https://www.caiso.com/library/network-model-changes-and-pricing-node-mapping
