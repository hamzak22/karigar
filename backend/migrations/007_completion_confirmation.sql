-- migrate:up

-- done_at: when the worker last marked the work done. The customer then has 48 hours to confirm
-- it (services/bookings.CONFIRM_WITHIN). not_done_reason: why they last sent it back.
-- Bookings completed before this migration have neither.
ALTER TABLE bookings ADD COLUMN done_at timestamptz;
ALTER TABLE bookings ADD COLUMN not_done_reason varchar(200)
  CHECK (not_done_reason IS NULL OR char_length(btrim(not_done_reason)) >= 1);
ALTER TABLE bookings ADD CONSTRAINT done_recorded
  CHECK (status <> 'AWAITING_CONFIRMATION' OR (started_at IS NOT NULL AND done_at IS NOT NULL));

-- For the job that completes bookings nobody confirmed.
CREATE INDEX bookings_awaiting ON bookings (done_at) WHERE status = 'AWAITING_CONFIRMATION';

-- migrate:down

DROP INDEX IF EXISTS bookings_awaiting;
-- The old rules know only completed work, so what is waiting counts as completed.
UPDATE jobs SET status = 'COMPLETED'
  WHERE job_id IN (SELECT job_id FROM bookings WHERE status = 'AWAITING_CONFIRMATION');
UPDATE bookings SET status = 'COMPLETED', completed_at = now()
  WHERE status = 'AWAITING_CONFIRMATION';
ALTER TABLE bookings DROP CONSTRAINT done_recorded;
ALTER TABLE bookings DROP COLUMN not_done_reason;
ALTER TABLE bookings DROP COLUMN done_at;
