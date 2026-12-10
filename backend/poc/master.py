"""Master data for the sample operation. Every name is made up."""

from app.bookings import Customer, MasterData, TemperatureClass

AMBIENT = TemperatureClass.AMBIENT
CHILLED = TemperatureClass.CHILLED
FROZEN = TemperatureClass.FROZEN

MASTER = MasterData(
    customers={
        "Harbour Fresh Seafoods": Customer("Wetherill Park", frozenset({CHILLED, FROZEN})),
        "Big Sky Bakeries": Customer("Wetherill Park", frozenset({AMBIENT})),
        "Murray Valley Produce": Customer("Griffith", frozenset({CHILLED, AMBIENT})),
        "Kestrel Pharma": Customer("Eastern Creek", frozenset({CHILLED, AMBIENT})),
        "Redgum Hardware Supply": Customer("Wetherill Park", frozenset({AMBIENT})),
        "Southern Dairy Co-op": Customer("Dandenong South", frozenset({CHILLED, FROZEN})),
    },
    suburbs=frozenset(
        {
            "Altona",
            "Arndell Park",
            "Blacktown",
            "Botany",
            "Dandenong South",
            "Eastern Creek",
            "Erskine Park",
            "Griffith",
            "Hemmant",
            "Homebush",
            "Laverton North",
            "Lytton",
            "Minto",
            "Penrith",
            "Regency Park",
            "Rocklea",
            "Somerton",
            "Truganina",
            "Tullamarine",
            "Wetherill Park",
            "Wingfield",
            "Yatala",
        }
    ),
    # A single trailer carries 22 pallets.
    largest_vehicle_pallets=22,
    senders={
        "harbourfresh.example": "Harbour Fresh Seafoods",
        "bigskybakeries.example": "Big Sky Bakeries",
        "murrayvalleyproduce.example": "Murray Valley Produce",
        "kestrelpharma.example": "Kestrel Pharma",
        "redgumhardware.example": "Redgum Hardware Supply",
        "southerndairy.example": "Southern Dairy Co-op",
    },
)
