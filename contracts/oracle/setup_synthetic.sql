-- Run as IDCMS_OWNER inside an isolated Oracle Free/Developer test database.
-- Create users separately as SYS/DBA. This script contains synthetic data only.

CREATE TABLE customer_current (
    external_customer_id VARCHAR2(64) PRIMARY KEY,
    source_revision NUMBER(10) NOT NULL,
    display_name VARCHAR2(128) NOT NULL,
    preferred_language VARCHAR2(16) NOT NULL,
    updated_at_utc TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE ilrep_current (
    external_account_id VARCHAR2(64) PRIMARY KEY,
    report_date DATE NOT NULL,
    source_revision NUMBER(10) NOT NULL,
    oldest_unpaid_due_date DATE,
    overdue_amount_aed NUMBER(19, 2) NOT NULL,
    outstanding_amount_aed NUMBER(19, 2) NOT NULL,
    currency VARCHAR2(3) NOT NULL,
    updated_at_utc TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT ilrep_currency_ck CHECK (currency = 'AED'),
    CONSTRAINT ilrep_amount_ck CHECK (
        overdue_amount_aed >= 0 AND outstanding_amount_aed >= 0
    )
);

INSERT INTO customer_current VALUES (
    'DEMO-C-001', 1, 'Synthetic Customer 001', 'en',
    TO_TIMESTAMP_TZ('2027-01-04 08:00:00 +00:00', 'YYYY-MM-DD HH24:MI:SS TZH:TZM')
);

INSERT INTO ilrep_current VALUES (
    'DEMO-A-001', DATE '2027-01-04', 1, DATE '2026-11-20',
    1500.00, 5000.00, 'AED',
    TO_TIMESTAMP_TZ('2027-01-04 08:00:00 +00:00', 'YYYY-MM-DD HH24:MI:SS TZH:TZM')
);

CREATE OR REPLACE VIEW idcms_owner.v_customer_current AS
SELECT external_customer_id, source_revision, display_name, preferred_language, updated_at_utc
FROM customer_current;

CREATE OR REPLACE VIEW idcms_owner.v_ilrep_current AS
SELECT external_account_id, report_date, source_revision, oldest_unpaid_due_date,
       overdue_amount_aed, outstanding_amount_aed, currency, updated_at_utc
FROM ilrep_current;

GRANT SELECT ON idcms_owner.v_customer_current TO idcms_reader;
GRANT SELECT ON idcms_owner.v_ilrep_current TO idcms_reader;

COMMIT;
