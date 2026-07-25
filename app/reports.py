from dataclasses import dataclass


@dataclass(frozen=True)
class ReportDefinition:
    query_name: str
    label: str
    description: str
    version: int = 1
    endpoint: str = "single"
    parameters: tuple[tuple[str, str], ...] = ()


# Names are taken from CAISO's published OASIS interface specification. The parser
# does not assume every historical/current response has an identical column set.
REPORTS = {
    "CRR_CLEARING": ReportDefinition(
        "CRR_CLEARING", "CRR Auction Clearing Prices",
        "Auction clearing prices by APNode for CRR segments.",
        parameters=(("market_name", "ALL"), ("market_term", "ALL"), ("time_of_use", "ALL")),
    ),
    "CRR_INVENTORY": ReportDefinition(
        "CRR_INVENTORY", "CRR Inventory",
        "Daily CRR inventory with source, sink, effective dates, and MW fields.",
        parameters=(("market_name", "ALL"), ("market_term", "ALL"), ("time_of_use", "ALL")),
    ),
    "PUB_CRR_BID_MONTHLY_GRP": ReportDefinition(
        "PUB_CRR_BID_MONTHLY_GRP", "Public CRR bids — monthly",
        "Public bids from monthly CRR auctions.",
        endpoint="group",
    ),
    "PUB_CRR_BID_SEASONAL_GRP": ReportDefinition(
        "PUB_CRR_BID_SEASONAL_GRP", "Public CRR bids — annual/seasonal",
        "Public bids from annual CRR auctions.",
        endpoint="group",
    ),
}
