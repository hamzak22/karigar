-- migrate:up

-- Help & support: requests from users to the Karigar team. There is no staff role in the app;
-- the team answers from the Supabase dashboard by setting `status` and `reply`. The trigger
-- keeps `updated_at` current so the user can see when a request last changed.
CREATE TABLE support_tickets (
  ticket_id  bigserial PRIMARY KEY,
  user_id    bigint NOT NULL REFERENCES users ON DELETE CASCADE,
  topic      varchar(20) NOT NULL CHECK (topic IN ('ACCOUNT', 'JOB', 'BOOKING', 'PAYMENT',
                                                   'SAFETY', 'APP_PROBLEM', 'OTHER')),
  subject    varchar(100)  NOT NULL CHECK (length(btrim(subject)) >= 3),
  message    varchar(2000) NOT NULL CHECK (length(btrim(message)) >= 10),
  booking_id bigint REFERENCES bookings ON DELETE SET NULL,     -- optional: what it is about
  status     varchar(20) NOT NULL DEFAULT 'OPEN'
               CHECK (status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED')),
  reply      varchar(2000),                                     -- written by the team
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX support_user_idx  ON support_tickets (user_id, created_at DESC);  -- "my requests"
CREATE INDEX support_queue_idx ON support_tickets (created_at)                 -- the team's queue
  WHERE status <> 'RESOLVED';

CREATE FUNCTION support_tickets_touch() RETURNS trigger
LANGUAGE plpgsql SET search_path = public AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END;
$$;

CREATE TRIGGER support_tickets_touch BEFORE UPDATE ON support_tickets
  FOR EACH ROW EXECUTE FUNCTION support_tickets_touch();

ALTER TABLE support_tickets ENABLE ROW LEVEL SECURITY;

-- migrate:down

DROP TABLE IF EXISTS support_tickets;
DROP FUNCTION IF EXISTS support_tickets_touch();
