import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import URL

from database import BASE_DIR, Base, engine
import models


# Load local SQL Server configuration.
# Existing PowerShell DATABASE_URL remains the Neon target.
load_dotenv(BASE_DIR / ".env")

source_url = URL.create(
    "mssql+pyodbc",
    host=os.getenv("DB_SERVER"),
    database=os.getenv("DB_NAME"),
    query={
        "driver": os.getenv("DB_DRIVER"),
        "trusted_connection": "yes",
        "TrustServerCertificate": "yes",
    },
)

source_engine = create_engine(source_url, pool_pre_ping=True)

tables = Base.metadata.sorted_tables


def get_count(connection, table):
    return connection.execute(
        select(func.count()).select_from(table)
    ).scalar_one()


def migrate():
    if engine.dialect.name != "postgresql":
        raise RuntimeError("Target database is not PostgreSQL.")

    print("Checking source and target databases...")

    with source_engine.connect() as source_conn:
        with engine.connect() as target_conn:
            for table in tables:
                source_count = get_count(source_conn, table)
                target_count = get_count(target_conn, table)

                print(
                    f"{table.name}: "
                    f"Source={source_count}, Neon={target_count}"
                )

                if target_count != 0:
                    raise RuntimeError(
                        f"Neon table {table.name} is not empty. "
                        "Migration stopped to prevent duplicates."
                    )

        expected_counts = {}

        print("\nStarting migration...")

        with engine.begin() as target_conn:
            for table in tables:
                rows = source_conn.execute(
                    select(table)
                ).mappings().all()

                expected_counts[table.name] = len(rows)

                if rows:
                    target_conn.execute(
                        table.insert(),
                        [dict(row) for row in rows],
                    )

                print(
                    f"Migrated {table.name}: {len(rows)} records"
                )

                # Reset PostgreSQL auto-increment sequences.
                primary_keys = list(table.primary_key.columns)

                if len(primary_keys) == 1:
                    pk = primary_keys[0]

                    if rows:
                        sequence = target_conn.execute(
                            text(
                                "SELECT pg_get_serial_sequence("
                                ":table_name, :column_name)"
                            ),
                            {
                                "table_name": f'"{table.name}"',
                                "column_name": pk.name,
                            },
                        ).scalar()

                        if sequence:
                            max_id = max(
                                row[pk.name] for row in rows
                            )

                            target_conn.execute(
                                text(
                                    "SELECT setval("
                                    "CAST(:sequence_name AS regclass), "
                                    ":max_id, true)"
                                ),
                                {
                                    "sequence_name": sequence,
                                    "max_id": max_id,
                                },
                            )

            print("\nVerifying migrated records...")

            for table in tables:
                actual = get_count(target_conn, table)
                expected = expected_counts[table.name]

                print(
                    f"{table.name}: "
                    f"Expected={expected}, Neon={actual}"
                )

                if actual != expected:
                    raise RuntimeError(
                        f"Count mismatch in {table.name}. "
                        "Migration transaction will be rolled back."
                    )

    print("\nMigration completed and verified successfully.")


try:
    migrate()
finally:
    source_engine.dispose()
