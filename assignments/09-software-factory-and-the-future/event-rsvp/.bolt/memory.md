# Project memory

## Product intent & audience

- "Gatherly" — a small Event RSVP web app for organizers and visitors.
- Entities: Event (title, description, date/time, location, capacity int) and RSVP (attendee name, email, status yes/no, linked to event).
- Flows: full CRUD for events; event detail page with RSVP form; capacity enforcement; live yes-count vs capacity.

## Brand personality & voice

- Friendly, approachable tone; "friendly error messages" for validation.
- App name: Gatherly.

## Visual design & UX direction

- Warm cream-and-moss color palette; Fraunces (display) + Inter (body) typefaces.
- Events list as a card grid with date, location, live "X of Y going" progress bar, and "Event full" / spots-remaining badges; upcoming events sort before past ones.
- Single-page app: list view + detail view, one component file per screen; create/edit via form modal.
- RSVP form stays visible when event is full so "no" RSVPs are still possible (deliberate UX choice).
- Delete uses a confirmation step; responsive on phones and desktops.

## Decisions, constraints & rationale

- Stack: Vite + React, Supabase for persistent storage.
- Single-tenant, no sign-in; Supabase anon-access RLS policies.
- Capacity enforcement done in the database (constraint blocking "yes" RSVPs at capacity) so it holds under concurrent submissions.
- Re-RSVP with the same email updates the existing response instead of duplicating.
- Deleting an event cascades to its RSVPs.
- Event page shows counts of going, not coming, and spots left, plus a list of respondents.

## Open questions & assumptions

- No authentication; anyone with the URL can create/edit/delete events — may need admin auth later.
- Email validation assumed client-side only; no email verification or uniqueness enforcement beyond upsert-by-email behavior.
- Past events remain viewable; edit restrictions on past events undecided.