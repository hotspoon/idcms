-- Synthetic Oracle owner schema used only by the protected integration harness.
-- The application principal receives SELECT on views and no base-table or DML grant.

CREATE OR REPLACE VIEW idcms_owner.v_customer_current AS
SELECT external_customer_id, source_revision, display_name, preferred_language, updated_at_utc
FROM idcms_owner.customer_current;

CREATE OR REPLACE VIEW idcms_owner.v_ilrep_current AS
SELECT external_account_id, report_date, source_revision, oldest_unpaid_due_date,
       overdue_amount_aed, outstanding_amount_aed, currency, updated_at_utc
FROM idcms_owner.ilrep_current;

GRANT SELECT ON idcms_owner.v_customer_current TO idcms_reader;
GRANT SELECT ON idcms_owner.v_ilrep_current TO idcms_reader;
