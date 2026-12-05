-- Cities and service categories (REQ-CAT-1, TBD-5 locked list). Idempotent: safe to re-run.
-- Adding a category or city needs only a new row here (NFR-ADP-1).
-- icon_key = lucide icon name used by the frontend.

INSERT INTO cities (name) VALUES
  ('Islamabad'), ('Rawalpindi'), ('Lahore'), ('Karachi'), ('Peshawar'), ('Swabi')
ON CONFLICT (name) DO NOTHING;

INSERT INTO service_categories (name_en, name_roman_urdu, icon_key) VALUES
  ('Electrician',      'Bijli Mistri',     'zap'),
  ('Plumber',          'Nalkay wala',      'droplets'),
  ('Carpenter',        'Tarkhan',          'hammer'),
  ('AC Repair',        'AC Mistri',        'air-vent'),
  ('Painter',          'Rang Saaz',        'paint-roller'),
  ('Appliance Repair', 'Appliance Mistri', 'washing-machine')
ON CONFLICT (name_en) DO UPDATE
  SET name_roman_urdu = EXCLUDED.name_roman_urdu,
      icon_key        = EXCLUDED.icon_key;
