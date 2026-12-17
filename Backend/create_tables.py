
from database import Base, engine

# Import every model so SQLAlchemy registers all tables.
from models import (
    Category,
    Product,
    InventoryMovement,
    Customer,
    Sale,
    SaleItem,
    PurchaseInvoice,
    PurchaseItem,
)


def create_tables():
    Base.metadata.create_all(bind=engine)
    print("All DukaanIQ database tables created successfully.")


if __name__ == "__main__":
    create_tables()
