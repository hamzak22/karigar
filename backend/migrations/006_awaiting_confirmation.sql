-- migrate:up

-- The worker says the work is done; the customer confirms it. On its own, because PostgreSQL
-- cannot use a new enum value in the transaction that adds it. The rest is in 007.
ALTER TYPE booking_status ADD VALUE 'AWAITING_CONFIRMATION' BEFORE 'COMPLETED';

-- migrate:down

-- Nothing: PostgreSQL cannot remove an enum value, and an unused one does no harm.
SELECT 1;
