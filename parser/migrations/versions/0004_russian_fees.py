"""Store the source fee for Russia and its RUB equivalent.

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("opportunities", sa.Column("cost_source_total", sa.Numeric()), schema="parser")
    op.add_column("opportunities", sa.Column("cost_source_currency", sa.String(10)), schema="parser")
    op.add_column("opportunities", sa.Column("cost_fx_date", sa.Date()), schema="parser")
    op.execute("""
        UPDATE parser.opportunities
        SET cost_source_total = cost_total::numeric, cost_source_currency = upper(trim(cost_currency))
        WHERE lower(trim(raw->'opportunity_cost'->>'country')) = 'russia'
          AND cost_total >= 0 AND cost_total < 'Infinity'::double precision
    """)
    op.execute("""
        UPDATE parser.opportunities
        SET cost_total = CASE WHEN cost_source_currency = 'RUB' OR cost_source_total = 0
                              THEN round(cost_source_total, 2)::double precision END,
            cost_currency = CASE WHEN cost_source_total IS NOT NULL
                                      AND (cost_source_currency = 'RUB' OR cost_source_total = 0)
                                 THEN 'RUB' END
    """)
    op.execute("""
        INSERT INTO parser.sync_state(key, value) VALUES ('cbr_rub_rates', NULL)
        ON CONFLICT (key) DO NOTHING
    """)
    op.execute("""
        CREATE VIEW catalog.opportunity_fee_v1 AS
        SELECT opportunity_id, cost_source_total, cost_source_currency, cost_fx_date
        FROM parser.opportunities
    """)
    op.execute("""
        CREATE VIEW catalog.rub_exchange_rate_v1 AS
        SELECT rate.key AS currency, rate.value::numeric AS rub_per_unit,
               (state.value::jsonb->>'date')::date AS effective_date
        -- Изолируем FX-запись до JSON-преобразования; sync_state хранит и другие типы значений.
        FROM (SELECT value FROM parser.sync_state WHERE key = 'cbr_rub_rates' OFFSET 0) AS state
        CROSS JOIN LATERAL jsonb_each_text(state.value::jsonb->'rates') AS rate
    """)
    op.execute("GRANT SELECT ON catalog.opportunity_fee_v1, catalog.rub_exchange_rate_v1 TO catalog_ro")


def downgrade() -> None:
    op.execute("DROP VIEW catalog.rub_exchange_rate_v1")
    op.execute("DROP VIEW catalog.opportunity_fee_v1")
    op.execute("DELETE FROM parser.sync_state WHERE key = 'cbr_rub_rates'")
    op.execute("""
        UPDATE parser.opportunities
        SET cost_total = coalesce(cost_source_total::double precision,
                CASE WHEN jsonb_typeof(raw->'opportunity_cost'->'total') = 'number'
                     THEN (raw->'opportunity_cost'->>'total')::double precision END),
            cost_currency = coalesce(cost_source_currency, left(raw->'opportunity_cost'->>'currency', 10))
    """)
    op.drop_column("opportunities", "cost_fx_date", schema="parser")
    op.drop_column("opportunities", "cost_source_currency", schema="parser")
    op.drop_column("opportunities", "cost_source_total", schema="parser")
