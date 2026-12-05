-- Karigar schema v1: SRS Fig. 8 ERD + business rules as constraints.
-- Format: dbmate (https://github.com/amacneil/dbmate). Each migration runs in one transaction.

-- migrate:up

CREATE TYPE user_role      AS ENUM ('CUSTOMER', 'WORKER');
CREATE TYPE availability   AS ENUM ('AVAILABLE', 'BUSY', 'OFFLINE');
CREATE TYPE job_visibility AS ENUM ('PUBLIC', 'DIRECT');
CREATE TYPE job_status     AS ENUM ('OPEN', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED');
CREATE TYPE fee_type       AS ENUM ('FLAT', 'HOURLY');
CREATE TYPE bid_status     AS ENUM ('PENDING', 'ACCEPTED', 'REJECTED');
CREATE TYPE booking_status AS ENUM ('SCHEDULED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED');

CREATE TABLE cities (
  city_id serial PRIMARY KEY,
  name    varchar(60) NOT NULL UNIQUE
);

CREATE TABLE service_categories (
  category_id     serial PRIMARY KEY,
  name_en         varchar(50) NOT NULL UNIQUE,                 -- REQ-CAT-2
  name_roman_urdu varchar(50) NOT NULL,
  icon_key        varchar(40) NOT NULL
);

CREATE TABLE users (
  user_id       bigserial PRIMARY KEY,
  full_name     varchar(100) NOT NULL CHECK (char_length(btrim(full_name)) > 0),
  email         varchar(120) NOT NULL,
  phone         varchar(15)  NOT NULL CHECK (phone ~ '^\+923[0-9]{9}$'),   -- normalised (REQ-AUTH-3)
  password_hash text NOT NULL,                                            -- Argon2id only (REQ-AUTH-4)
  registered_as user_role NOT NULL,             -- side chosen at sign-up; analytics only (BR-1 revised)
  city_id       int NOT NULL REFERENCES cities,
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX users_email_uq ON users (lower(email));               -- REQ-AUTH-2

CREATE TABLE worker_profiles (
  user_id          bigint PRIMARY KEY REFERENCES users ON DELETE CASCADE,
  bio              varchar(500) NOT NULL DEFAULT '',                    -- REQ-PROF-1
  experience_years smallint NOT NULL DEFAULT 0 CHECK (experience_years BETWEEN 0 AND 60),
  availability     availability NOT NULL DEFAULT 'OFFLINE',             -- REQ-AUTH-5
  avg_rating       numeric(3,2) NOT NULL DEFAULT 0 CHECK (avg_rating BETWEEN 0 AND 5),
  rating_count     int NOT NULL DEFAULT 0 CHECK (rating_count >= 0)
);

CREATE TABLE worker_skills (
  worker_id   bigint REFERENCES worker_profiles (user_id) ON DELETE CASCADE,
  category_id int    REFERENCES service_categories,
  hourly_rate int NOT NULL CHECK (hourly_rate > 0 AND hourly_rate <= 100000),  -- REQ-PROF-3
  PRIMARY KEY (worker_id, category_id)                                         -- REQ-PROF-4
);

CREATE TABLE jobs (
  job_id           bigserial PRIMARY KEY,
  customer_id      bigint NOT NULL REFERENCES users,
  category_id      int    NOT NULL REFERENCES service_categories,
  city_id          int    NOT NULL REFERENCES cities,
  target_worker_id bigint REFERENCES worker_profiles (user_id),
  title            varchar(100)  NOT NULL CHECK (char_length(title) >= 5),          -- REQ-JOB-1
  description      varchar(1000) NOT NULL CHECK (char_length(description) >= 10),
  area             varchar(80)   NOT NULL,
  address_detail   varchar(200),                                -- hidden until booked (BR-10)
  budget           int CHECK (budget > 0),
  visibility       job_visibility NOT NULL,
  status           job_status NOT NULL DEFAULT 'OPEN',          -- REQ-JOB-2
  cancel_note      varchar(200),                                -- REQ-JOB-5 (added to ERD)
  created_at       timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT direct_has_target CHECK ((visibility = 'DIRECT') = (target_worker_id IS NOT NULL)),
  CONSTRAINT no_self_direct CHECK (target_worker_id <> customer_id)          -- BR-1 revised
);

CREATE TABLE bids (
  bid_id      bigserial PRIMARY KEY,
  job_id      bigint NOT NULL REFERENCES jobs,
  worker_id   bigint NOT NULL REFERENCES worker_profiles (user_id),
  amount      int NOT NULL CHECK (amount > 0),                                    -- REQ-BID-1
  fee_type    fee_type NOT NULL,
  eta_minutes int NOT NULL CHECK (eta_minutes IN (30, 60, 120, 240, 480, 1440)),  -- TBD-4
  note        varchar(200),
  status      bid_status NOT NULL DEFAULT 'PENDING',                              -- REQ-BID-4
  created_at  timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT one_bid_per_worker UNIQUE (job_id, worker_id)                       -- REQ-BID-3, BR-4
);

-- BR-1 revised: a worker who also posts jobs must never bid on their own job. The owner lives
-- on another table, so a CHECK cannot see it; this trigger raises a check_violation instead.
CREATE FUNCTION bids_no_self_bid() RETURNS trigger
LANGUAGE plpgsql SET search_path = public AS $$
BEGIN
  IF EXISTS (SELECT 1 FROM jobs WHERE job_id = NEW.job_id AND customer_id = NEW.worker_id) THEN
    RAISE EXCEPTION 'a worker cannot bid on their own job'
      USING ERRCODE = 'check_violation', CONSTRAINT = 'no_self_bid', TABLE = 'bids';
  END IF;
  RETURN NEW;
END
$$;
CREATE TRIGGER no_self_bid BEFORE INSERT OR UPDATE OF job_id, worker_id ON bids
  FOR EACH ROW EXECUTE FUNCTION bids_no_self_bid();

CREATE TABLE bookings (
  booking_id    bigserial PRIMARY KEY,
  job_id        bigint NOT NULL REFERENCES jobs,
  bid_id        bigint NOT NULL REFERENCES bids,
  customer_id   bigint NOT NULL REFERENCES users,
  worker_id     bigint NOT NULL REFERENCES worker_profiles (user_id),
  agreed_price  int NOT NULL CHECK (agreed_price > 0),
  fee_type      fee_type NOT NULL,
  status        booking_status NOT NULL DEFAULT 'SCHEDULED',
  started_at    timestamptz,
  completed_at  timestamptz,
  cancelled_at  timestamptz,                                    -- REQ-LIFE-7 (added to ERD)
  cancelled_by  bigint REFERENCES users,
  cancel_reason varchar(200) CHECK (cancel_reason IS NULL OR char_length(btrim(cancel_reason)) >= 1),
  created_at    timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT one_booking_per_job UNIQUE (job_id),               -- REQ-BOOK-5, BR-6
  CONSTRAINT one_booking_per_bid UNIQUE (bid_id),               -- REQ-BOOK-5
  CONSTRAINT no_self_booking CHECK (customer_id <> worker_id),  -- BR-1 revised
  CONSTRAINT cancel_recorded CHECK (
    (status = 'CANCELLED') = (cancelled_by IS NOT NULL AND cancel_reason IS NOT NULL AND cancelled_at IS NOT NULL)),
  CONSTRAINT started_recorded   CHECK (status NOT IN ('IN_PROGRESS', 'COMPLETED') OR started_at IS NOT NULL),
  CONSTRAINT completed_recorded CHECK ((status = 'COMPLETED') = (completed_at IS NOT NULL))
);

CREATE TABLE reviews (
  review_id   bigserial PRIMARY KEY,
  booking_id  bigint NOT NULL REFERENCES bookings,
  customer_id bigint NOT NULL REFERENCES users,
  worker_id   bigint NOT NULL REFERENCES worker_profiles (user_id),
  rating      smallint NOT NULL CHECK (rating BETWEEN 1 AND 5),                  -- REQ-REV-2
  comment     varchar(500),
  created_at  timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT one_review_per_booking UNIQUE (booking_id),                         -- REQ-REV-3
  CONSTRAINT no_self_review CHECK (customer_id <> worker_id)                     -- BR-1 revised
);

CREATE TABLE notifications (
  notification_id bigserial PRIMARY KEY,
  user_id    bigint NOT NULL REFERENCES users ON DELETE CASCADE,
  type       varchar(30)  NOT NULL,                    -- NEW_BID, BID_ACCEPTED, ... (REQ-NTF-1)
  message    varchar(200) NOT NULL,
  ref_type   varchar(20) CHECK (ref_type IN ('JOB', 'BID', 'BOOKING', 'REVIEW')),
  ref_id     bigint,
  is_read    boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ref_complete CHECK ((ref_type IS NULL) = (ref_id IS NULL))
);

CREATE TABLE saved_jobs (
  worker_id bigint REFERENCES worker_profiles (user_id) ON DELETE CASCADE,
  job_id    bigint REFERENCES jobs ON DELETE CASCADE,
  saved_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (worker_id, job_id)                                                -- REQ-SAVE-2
);

-- Supabase exposes the public schema through its Data API (PostgREST). The app connects as
-- the table owner, which bypasses RLS; enabling RLS with no policies denies the Data API.
ALTER TABLE cities             ENABLE ROW LEVEL SECURITY;
ALTER TABLE service_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE users              ENABLE ROW LEVEL SECURITY;
ALTER TABLE worker_profiles    ENABLE ROW LEVEL SECURITY;
ALTER TABLE worker_skills      ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobs               ENABLE ROW LEVEL SECURITY;
ALTER TABLE bids               ENABLE ROW LEVEL SECURITY;
ALTER TABLE bookings           ENABLE ROW LEVEL SECURITY;
ALTER TABLE reviews            ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications      ENABLE ROW LEVEL SECURITY;
ALTER TABLE saved_jobs         ENABLE ROW LEVEL SECURITY;

-- migrate:down

DROP TABLE IF EXISTS saved_jobs, notifications, reviews, bookings, bids, jobs,
  worker_skills, worker_profiles, users, service_categories, cities;
DROP FUNCTION IF EXISTS bids_no_self_bid();
DROP TYPE IF EXISTS booking_status, bid_status, fee_type, job_status, job_visibility,
  availability, user_role;
