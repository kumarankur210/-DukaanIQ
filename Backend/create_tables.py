
from database import Base, engine

# Import all models so SQLAlchemy registers their tables.
from models import (
    Category,
    Product,
    InventoryMovement,
    SalesInvoice,
    SaleItem,
    PurchaseInvoice,
    PurchaseItem,
)


def create_tables():
    Base.metadata.create_all(bind=engine)
    print("All DukaanIQ database tables created successfully.")


if __name__ == "__main__":
    create_tables()
