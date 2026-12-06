/*
# Create events and rsvps tables

1. New Tables
- `events`
  - `id` (uuid, primary key)
  - `title` (text, not null) - event name
  - `description` (text, nullable) - details about the event
  - `starts_at` (timestamptz, not null) - when the event happens
  - `location` (text, not null) - where the event happens
  - `capacity` (integer, not null, check > 0) - maximum number of "yes" attendees
  - `created_at` (timestamp, defaults to now)
- `rsvps`
  - `id` (uuid, primary key)
  - `event_id` (uuid, not null, foreign key to events, cascade delete)
  - `name` (text, not null) - attendee name
  - `email` (text, not null) - attendee email
  - `status` (text, not null, 'yes' or 'no') - attendee response
  - `created_at` (timestamp, defaults to now)
  - unique on (event_id, email) so the same email re-submitting updates its RSVP

2. Indexes
- Index on `rsvps.event_id` for fast per-event lookups.

3. Security
- Enable RLS on both tables.
- Grant SELECT/INSERT/UPDATE/DELETE to `anon` + `authenticated` (single-tenant app, no sign-in).
- Policies allow anon + authenticated CRUD because the data is intentionally public/shared.

4. Capacity enforcement
- Trigger `enforce_rsvp_capacity`: before insert or update on `rsvps`, if status = 'yes'
  and the event already has `capacity` "yes" RSVPs (excluding this row), raise an error.
  This is the source of truth for "Event full", independent of the UI.
*/

CREATE TABLE IF NOT EXISTS events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title text NOT NULL,
  description text,
  starts_at timestamptz NOT NULL,
  location text NOT NULL,
  capacity integer NOT NULL CHECK (capacity > 0),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS rsvps (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  event_id uuid NOT NULL REFERENCES events(id) ON DELETE CASCADE,
  name text NOT NULL,
  email text NOT NULL,
  status text NOT NULL CHECK (status IN ('yes', 'no')),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (event_id, email)
);

CREATE INDEX IF NOT EXISTS idx_rsvps_event_id ON rsvps (event_id);

ALTER TABLE events ENABLE ROW LEVEL SECURITY;
ALTER TABLE rsvps ENABLE ROW LEVEL SECURITY;

GRANT SELECT, INSERT, UPDATE, DELETE ON events TO anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON rsvps TO anon, authenticated;

DROP POLICY IF EXISTS "Public can view events" ON events;
CREATE POLICY "Public can view events" ON events
FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "Public can create events" ON events;
CREATE POLICY "Public can create events" ON events
FOR INSERT TO anon, authenticated WITH CHECK (true);

DROP POLICY IF EXISTS "Public can update events" ON events;
CREATE POLICY "Public can update events" ON events
FOR UPDATE TO anon, authenticated USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS "Public can delete events" ON events;
CREATE POLICY "Public can delete events" ON events
FOR DELETE TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "Public can view rsvps" ON rsvps;
CREATE POLICY "Public can view rsvps" ON rsvps
FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "Public can create rsvps" ON rsvps;
CREATE POLICY "Public can create rsvps" ON rsvps
FOR INSERT TO anon, authenticated WITH CHECK (true);

DROP POLICY IF EXISTS "Public can update rsvps" ON rsvps;
CREATE POLICY "Public can update rsvps" ON rsvps
FOR UPDATE TO anon, authenticated USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS "Public can delete rsvps" ON rsvps;
CREATE POLICY "Public can delete rsvps" ON rsvps
FOR DELETE TO anon, authenticated USING (true);

CREATE OR REPLACE FUNCTION enforce_rsvp_capacity() RETURNS trigger AS $$
DECLARE
  event_capacity integer;
  yes_count integer;
BEGIN
  IF NEW.status = 'yes' THEN
    -- Lock the parent event row to serialize concurrent "yes" RSVPs for this event.
    SELECT capacity INTO event_capacity FROM events WHERE id = NEW.event_id FOR UPDATE;
    SELECT count(*) INTO yes_count FROM rsvps
      WHERE event_id = NEW.event_id AND status = 'yes' AND id <> NEW.id;
    IF yes_count >= event_capacity THEN
      RAISE EXCEPTION 'Event full';
    END IF;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_enforce_rsvp_capacity ON rsvps;
CREATE TRIGGER trg_enforce_rsvp_capacity
BEFORE INSERT OR UPDATE ON rsvps
FOR EACH ROW EXECUTE FUNCTION enforce_rsvp_capacity();

CREATE OR REPLACE FUNCTION enforce_event_capacity_floor() RETURNS trigger AS $$
DECLARE
  yes_count integer;
BEGIN
  IF NEW.capacity < OLD.capacity THEN
    SELECT count(*) INTO yes_count FROM rsvps
      WHERE event_id = NEW.id AND status = 'yes';
    IF NEW.capacity < yes_count THEN
      RAISE EXCEPTION 'Capacity cannot be lower than confirmed yes RSVPs (%).', yes_count;
    END IF;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_enforce_event_capacity_floor ON events;
CREATE TRIGGER trg_enforce_event_capacity_floor
BEFORE UPDATE OF capacity ON events
FOR EACH ROW EXECUTE FUNCTION enforce_event_capacity_floor();
