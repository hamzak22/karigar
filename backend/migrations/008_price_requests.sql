-- migrate:up

-- The customer asks a bidder for a lower price, at most three times per bid, and the worker
-- answers. The bid keeps its row (BR-4) and only its amount changes; every step is kept here.
CREATE TABLE bid_price_requests (
  bid_id      bigint NOT NULL REFERENCES bids ON DELETE CASCADE,
  round       smallint NOT NULL CHECK (round BETWEEN 1 AND 3),
  old_amount  int NOT NULL,                                     -- the bid's price when asked
  asked       int NOT NULL CHECK (asked > 0),
  note        varchar(200),
  created_at  timestamptz NOT NULL DEFAULT now(),
  answer      varchar(10) CHECK (answer IN ('AGREED', 'NEW_PRICE', 'KEPT')),  -- null: waiting
  new_amount  int,                                              -- the bid's price after it
  answered_at timestamptz,
  PRIMARY KEY (bid_id, round),
  CONSTRAINT asks_for_less CHECK (asked < old_amount),
  CONSTRAINT answer_recorded CHECK (
    (answer IS NULL) = (answered_at IS NULL) AND (answer IS NULL) = (new_amount IS NULL)),
  CONSTRAINT answer_matches_price CHECK (
    answer IS NULL
    OR (answer = 'AGREED' AND new_amount = asked)
    OR (answer = 'NEW_PRICE' AND new_amount > asked AND new_amount < old_amount)
    OR (answer = 'KEPT' AND new_amount = old_amount))
);
CREATE UNIQUE INDEX one_open_price_request ON bid_price_requests (bid_id) WHERE answer IS NULL;

ALTER TABLE bid_price_requests ENABLE ROW LEVEL SECURITY;  -- as in 001: no Data API access

-- migrate:down

DROP TABLE IF EXISTS bid_price_requests;
