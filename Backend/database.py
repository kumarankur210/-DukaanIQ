
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import declarative_base, sessionmaker

# Load local environment variables.
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Production: Neon PostgreSQL
database_url = os.getenv("DATABASE_URL")

if database_url:
    # Normalize PostgreSQL URLs for the psycopg 3 driver.
    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://",
            "postgresql+psycopg://",
            1
        )
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1
        )

    engine = create_engine(
        database_url,
        pool_pre_ping=True
    )

# Local development: SQL Server Express
else:
    server = os.getenv("DB_SERVER")
    database = os.getenv("DB_NAME")
    driver = os.getenv("DB_DRIVER")

    if not all([server, database, driver]):
        raise ValueError(
            "Database configuration missing. "
            "Set DATABASE_URL for PostgreSQL or "
            "DB_SERVER, DB_NAME and DB_DRIVER for SQL Server."
        )

    connection_url = URL.create(
        "mssql+pyodbc",
        host=server,
        database=database,
        query={
            "driver": driver,
            "trusted_connection": "yes",
            "TrustServerCertificate": "yes"
        }
    )

    engine = create_engine(
        connection_url,
        pool_pre_ping=True
    )

# Database models
Base = declarative_base()

# Database sessions
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)
