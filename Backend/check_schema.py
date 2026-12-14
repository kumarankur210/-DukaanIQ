
from sqlalchemy import inspect
from database import engine

inspector = inspect(engine)

tables = [
    "Sales",
    "SalesInvoices",
    "SaleItems",
    "PurchaseInvoices",
    "PurchaseItems",
]

for table in tables:
    print("\n" + "=" * 55)
    print("TABLE:", table)
    print("=" * 55)

    if not inspector.has_table(table):
        print("Table does not exist")
        continue

    print("\nCOLUMNS:")
    for column in inspector.get_columns(table):
        print(
            column["name"],
            "|",
            column["type"],
            "| nullable:",
            column["nullable"]
        )

    print("\nFOREIGN KEYS:")
    for fk in inspector.get_foreign_keys(table):
        print(
            fk["constrained_columns"],
            "->",
            fk["referred_table"],
            fk["referred_columns"]
        )
