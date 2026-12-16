"""Master data for the sample operation. Every company name is made up; the suburbs and postcodes
are real (checked against github.com/matthewproctor/australianpostcodes) so the state rule is
tested on real geography.
"""

from app.bookings import Customer, Lane, MasterData, Place, ServiceProfile, TemperatureClass

AMBIENT = TemperatureClass.AMBIENT
CHILLED = TemperatureClass.CHILLED
FROZEN = TemperatureClass.FROZEN
STORAGE = ServiceProfile.STORAGE
CROSS_DOCK = ServiceProfile.CROSS_DOCK

PLACES = {
    "Acacia Ridge": Place("4110", "QLD"),
    "Altona": Place("3018", "VIC"),
    "Arndell Park": Place("2148", "NSW"),
    "Blacktown": Place("2148", "NSW"),
    "Botany": Place("2019", "NSW"),
    "Brendale": Place("4500", "QLD"),
    "Campbellfield": Place("3061", "VIC"),
    "Canning Vale": Place("6155", "WA"),
    "Dandenong South": Place("3175", "VIC"),
    "Derrimut": Place("3026", "VIC"),
    "Eastern Creek": Place("2766", "NSW"),
    "Erskine Park": Place("2759", "NSW"),
    "Fyshwick": Place("2609", "ACT"),
    "Gepps Cross": Place("5094", "SA"),
    "Griffith": Place("2680", "NSW"),
    "Hemmant": Place("4174", "QLD"),
    "Homebush": Place("2140", "NSW"),
    "Kewdale": Place("6105", "WA"),
    "Laverton North": Place("3026", "VIC"),
    "Lytton": Place("4178", "QLD"),
    "Minto": Place("2566", "NSW"),
    "Moorebank": Place("2170", "NSW"),
    "Penrith": Place("2750", "NSW"),
    "Regency Park": Place("5010", "SA"),
    "Rocklea": Place("4106", "QLD"),
    "Smithfield": Place("2164", "NSW"),
    "Somerton": Place("3062", "VIC"),
    "Truganina": Place("3029", "VIC"),
    "Tullamarine": Place("3043", "VIC"),
    "Wetherill Park": Place("2164", "NSW"),
    "Wingfield": Place("5013", "SA"),
    "Yatala": Place("4207", "QLD"),
}

CUSTOMERS = {
    "Harbour Fresh Seafoods": Customer("Wetherill Park", frozenset({CHILLED, FROZEN})),
    "Big Sky Bakeries": Customer("Wetherill Park", frozenset({AMBIENT})),
    "Murray Valley Produce": Customer("Griffith", frozenset({CHILLED, AMBIENT})),
    "Kestrel Pharma": Customer("Eastern Creek", frozenset({CHILLED, AMBIENT})),
    "Redgum Hardware Supply": Customer("Wetherill Park", frozenset({AMBIENT})),
    "Southern Dairy Co-op": Customer("Dandenong South", frozenset({CHILLED, FROZEN})),
    # Keeps frozen stock in SLIC's Truganina store; its emails only say what is coming in.
    "Polar Pantry Foods": Customer("Campbellfield", frozenset({FROZEN, CHILLED}), STORAGE),
    # Containers from the port are split across SLIC's Arndell Park dock the same day.
    "Tasman Fresh Imports": Customer("Botany", frozenset({CHILLED}), CROSS_DOCK),
    "Coastal Grocers": Customer("Moorebank", frozenset({CHILLED, AMBIENT, FROZEN})),
    "Ridgeway Cold Stores": Customer("Derrimut", frozenset({FROZEN}), STORAGE),
    "Northgate Foodmart": Customer("Brendale", frozenset({CHILLED, AMBIENT})),
    "Lakeside Pharmacy Depot": Customer("Acacia Ridge", frozenset({CHILLED, AMBIENT})),
    "Summit Hospitality Supply": Customer("Gepps Cross", frozenset({CHILLED, FROZEN})),
    "Harvest Lane Organics": Customer("Yatala", frozenset({CHILLED}), CROSS_DOCK),
    "Bluegum Beverages": Customer("Smithfield", frozenset({AMBIENT})),
    "Ironbark Meats": Customer("Canning Vale", frozenset({CHILLED, FROZEN})),
    "Glacier Ice Co": Customer("Tullamarine", frozenset({FROZEN})),
    "Saltbush Dairy": Customer("Somerton", frozenset({CHILLED})),
}

# times_used is made up for the sample; with SLIC's data it is counted from past bookings.
LANES = (
    Lane("Harbour Fresh Seafoods", "Wetherill Park", "Eastern Creek", FROZEN, 14, 40),
    Lane("Harbour Fresh Seafoods", "Wetherill Park", "Laverton North", FROZEN, 18, 12),
    Lane("Big Sky Bakeries", "Wetherill Park", "Blacktown", AMBIENT, 6, 52),
    Lane("Big Sky Bakeries", "Wetherill Park", "Penrith", AMBIENT, 8, 20),
    Lane("Murray Valley Produce", "Griffith", "Homebush", CHILLED, 20, 35),
    Lane("Murray Valley Produce", "Griffith", "Somerton", CHILLED, 22, 10),
    Lane("Kestrel Pharma", "Eastern Creek", "Minto", CHILLED, 4, 25),
    Lane("Kestrel Pharma", "Eastern Creek", "Hemmant", CHILLED, 3, 18),
    Lane("Redgum Hardware Supply", "Wetherill Park", "Erskine Park", AMBIENT, 10, 22),
    Lane("Redgum Hardware Supply", "Wetherill Park", "Regency Park", AMBIENT, 8, 15),
    Lane("Southern Dairy Co-op", "Dandenong South", "Laverton North", CHILLED, 18, 30),
    Lane("Southern Dairy Co-op", "Dandenong South", "Botany", CHILLED, 20, 14),
    Lane("Polar Pantry Foods", "Campbellfield", "Truganina", FROZEN, 16, 26),
    Lane("Tasman Fresh Imports", "Botany", "Arndell Park", CHILLED, 12, 30),
    Lane("Coastal Grocers", "Moorebank", "Penrith", CHILLED, 10, 33),
    Lane("Coastal Grocers", "Moorebank", "Acacia Ridge", AMBIENT, 22, 8),
    Lane("Ridgeway Cold Stores", "Derrimut", "Truganina", FROZEN, 20, 18),
    Lane("Northgate Foodmart", "Brendale", "Rocklea", CHILLED, 6, 28),
    Lane("Northgate Foodmart", "Brendale", "Yatala", AMBIENT, 9, 12),
    Lane("Lakeside Pharmacy Depot", "Acacia Ridge", "Hemmant", CHILLED, 2, 20),
    Lane("Lakeside Pharmacy Depot", "Acacia Ridge", "Lytton", AMBIENT, 4, 9),
    Lane("Summit Hospitality Supply", "Gepps Cross", "Wingfield", CHILLED, 7, 24),
    Lane("Summit Hospitality Supply", "Gepps Cross", "Kewdale", FROZEN, 22, 6),
    Lane("Harvest Lane Organics", "Yatala", "Lytton", CHILLED, 10, 16),
    Lane("Bluegum Beverages", "Smithfield", "Homebush", AMBIENT, 12, 30),
    Lane("Bluegum Beverages", "Smithfield", "Fyshwick", AMBIENT, 22, 14),
    Lane("Ironbark Meats", "Canning Vale", "Kewdale", CHILLED, 8, 22),
    Lane("Glacier Ice Co", "Tullamarine", "Altona", FROZEN, 5, 27),
    Lane("Saltbush Dairy", "Somerton", "Dandenong South", CHILLED, 14, 19),
    Lane("Saltbush Dairy", "Somerton", "Regency Park", CHILLED, 18, 7),
)

MASTER = MasterData(
    customers=CUSTOMERS,
    suburbs=frozenset(PLACES),
    # A single trailer carries 22 pallets.
    largest_vehicle_pallets=22,
    senders={
        "harbourfresh.example": "Harbour Fresh Seafoods",
        "bigskybakeries.example": "Big Sky Bakeries",
        "murrayvalleyproduce.example": "Murray Valley Produce",
        "kestrelpharma.example": "Kestrel Pharma",
        "redgumhardware.example": "Redgum Hardware Supply",
        "southerndairy.example": "Southern Dairy Co-op",
        "polarpantry.example": "Polar Pantry Foods",
        "tasmanfresh.example": "Tasman Fresh Imports",
        "coastalgrocers.example": "Coastal Grocers",
        "ridgewaycold.example": "Ridgeway Cold Stores",
        "northgatefoodmart.example": "Northgate Foodmart",
        "lakesidepharmacy.example": "Lakeside Pharmacy Depot",
        "summithospitality.example": "Summit Hospitality Supply",
        "harvestlane.example": "Harvest Lane Organics",
        "bluegumbev.example": "Bluegum Beverages",
        "ironbarkmeats.example": "Ironbark Meats",
        "glacierice.example": "Glacier Ice Co",
        "saltbushdairy.example": "Saltbush Dairy",
    },
    places=PLACES,
    lanes=LANES,
)
