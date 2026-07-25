# Node Mapping Discovery

Discovery date: July 24, 2026. Only public CAISO/OASIS sources were inspected.

## Public sources inspected

- Today's Outlook — Prices:
  https://www.caiso.com/todays-outlook/prices
- Standalone public Price Map:
  https://wwwmobile.caiso.com/Web.Service.Chart/pricecontourmap.html
- Price Map JSON:
  https://wwwmobile.caiso.com/Web.Service.Chart/api/v3/ChartService/PriceContourMap1
- Region metadata:
  https://wwwmobile.caiso.com/Web.Service.Chart/RegionsV2.json?v=32
- OASIS interface specification:
  https://www.caiso.com/Documents/OASIS-InterfaceSpecification_v4_3_5Clean_Spring2017Release.pdf
- Current and historical pricing-node mapping libraries:
  https://www.caiso.com/library/network-model-changes-and-pricing-node-mapping
  and https://www.caiso.com/library/previous-pricing-node-mapping

## Observed coordinate format

The Price Map JavaScript performs a GET to `PriceContourMap1`. The observed response was
approximately 5 MB of JSON. Nodes occur under `l[*].m[*]` with compact fields:

- `n` — displayed PNode identifier
- `c[0]`, `c[1]` — latitude and longitude
- `p` — type such as `GEN` or `LOAD`
- `a` — region/control-area code
- `t` — object type, observed as `Node`

The payload also contains current market price components. The application uses it only
as a coordinate-bearing reference snapshot; downloaded CRR metrics remain separate.

## Implemented persistence

A deliberate refresh:

1. fetches the public JSON once;
2. writes an immutable timestamp/checksum-named raw file under
   `data/raw/node_reference/`;
3. validates IDs and coordinate bounds;
4. deduplicates identical display-level entries;
5. stores a versioned snapshot;
6. records added, changed, retired, and conflicting nodes;
7. activates the snapshot only after successful validation.

A repo-local CSV import follows the same snapshot and validation path. Routine map use
reads SQLite and does not refetch the public map.

## Mapping/reference files

Live `ATL_PNODE` and `ATL_APNODE` samples were inspected for identifiers and effective
dates. Public Full Network Model `.xls`/`.xlsx` mapping references were identified.
Their columns are not parsed by the application yet. A generic explicit alias CSV
importer exists and is integration-tested with a documented fixture.

## Implemented match logic

For every distinct source, sink, or node identifier:

1. exact Price Map node ID (`1.0` confidence);
2. unique case/separator-normalized ID (`0.95`);
3. explicit exact alias edge (`0.9`);
4. explicit normalized alias edge (`0.8`);
5. ambiguous if multiple identifiers or coordinate records survive;
6. unmatched if no supported target exists.

Results retain candidates and evidence. Uncertain targets never receive coordinates.

## Limitations

- The Price Map endpoint is a public implementation API, not a versioned OASIS contract.
- Display coordinates may be offset for legibility and are not engineering-grade.
- Map coverage may change by market, region, or availability; snapshot absence is not
  proof of physical retirement.
- APNodes may map to many PNodes. Automatic single-coordinate APNode resolution is not
  implemented.
- ATLAS/FNM workbook-specific reconciliation is not implemented.
- Alias confidence values are policy labels, not statistically calibrated probabilities.

The current architecture should be preserved while a future phase adds verified
report-specific CRR normalization and documented APNode/PNode edges.
