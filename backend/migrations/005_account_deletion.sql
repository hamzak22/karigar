-- migrate:up

-- Deleting an account anonymises it (TBD-6): the row stays, so bookings and reviews keep both
-- sides, but nothing in it identifies the person. A deleted account has no phone number; every
-- other account still must have one (REQ-AUTH-3).
ALTER TABLE users ADD COLUMN deleted_at timestamptz;
ALTER TABLE users ALTER COLUMN phone DROP NOT NULL;
ALTER TABLE users ADD CONSTRAINT phone_until_deleted
  CHECK (phone IS NOT NULL OR deleted_at IS NOT NULL);

-- migrate:down

-- Fails if an account has been deleted: its phone number is gone and cannot be put back.
ALTER TABLE users DROP CONSTRAINT phone_until_deleted;
ALTER TABLE users ALTER COLUMN phone SET NOT NULL;
ALTER TABLE users DROP COLUMN deleted_at;
