-- Indexes for the hot read paths (NFR-PERF-1, NFR-PERF-7) and the worker search view.

-- migrate:up

-- Job feed: public open jobs by city + category, newest first; direct requests by target
CREATE INDEX jobs_feed_idx      ON jobs (city_id, category_id, created_at DESC)
  WHERE status = 'OPEN' AND visibility = 'PUBLIC';
CREATE INDEX jobs_direct_idx    ON jobs (target_worker_id) WHERE status = 'OPEN' AND visibility = 'DIRECT';
CREATE INDEX jobs_customer_idx  ON jobs (customer_id, created_at DESC);

CREATE INDEX bids_worker_idx    ON bids (worker_id, created_at DESC);
CREATE INDEX bids_pending_idx   ON bids (job_id) WHERE status = 'PENDING';

CREATE INDEX bookings_customer_idx ON bookings (customer_id, status);
CREATE INDEX bookings_worker_idx   ON bookings (worker_id, status);

CREATE INDEX reviews_worker_idx ON reviews (worker_id, created_at DESC);

CREATE INDEX skills_category_idx ON worker_skills (category_id, worker_id);
CREATE INDEX workers_rating_idx  ON worker_profiles (avg_rating DESC, rating_count DESC);
CREATE INDEX users_city_idx ON users (city_id);

CREATE INDEX notif_user_idx   ON notifications (user_id, created_at DESC);
CREATE INDEX notif_unread_idx ON notifications (user_id) WHERE NOT is_read;

-- Worker search (F9): one row per worker skill; only workers with a skill appear (REQ-SRCH-2).
-- Phone number deliberately excluded (BR-10).
CREATE VIEW v_worker_search AS
SELECT u.user_id        AS worker_id,
       u.full_name,
       u.city_id,
       ci.name          AS city_name,
       wp.bio,
       wp.experience_years,
       wp.availability,
       wp.avg_rating,
       wp.rating_count,
       ws.category_id,
       sc.name_en,
       sc.name_roman_urdu,
       sc.icon_key,
       ws.hourly_rate
FROM users u
JOIN worker_profiles    wp ON wp.user_id = u.user_id
JOIN worker_skills      ws ON ws.worker_id = u.user_id
JOIN service_categories sc ON sc.category_id = ws.category_id
JOIN cities             ci ON ci.city_id = u.city_id;  -- a worker profile makes a worker

-- migrate:down

DROP VIEW IF EXISTS v_worker_search;
DROP INDEX IF EXISTS jobs_feed_idx, jobs_direct_idx, jobs_customer_idx, bids_worker_idx,
  bids_pending_idx, bookings_customer_idx, bookings_worker_idx, reviews_worker_idx,
  skills_category_idx, workers_rating_idx, users_city_idx, notif_user_idx, notif_unread_idx;
