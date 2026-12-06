# Week 9 Writeup — The Software Factory: Generate & Critique

## 1. Generation Prompt & Iterations

- **Platform Used:** [bolt.new](https://bolt.new/)
- **Iterations in Bolt:** **1 prompt / 1 iteration** (the app — named *Gatherly* — generated a full React + TypeScript + Tailwind + Supabase app in one pass; all subsequent evaluation and fixes were applied locally post-export).
- **Final Prompt Used** (from `starter/PROMPT.md`):

> Build a small **Event RSVP** web app.
>
> **Entities**
> - `Event`: title, description, date/time, location, capacity (integer).
> - `RSVP`: attendee name, email, status (`yes` / `no`), linked to an event.
>
> **Features**
> - Create, view, edit, and delete events (CRUD).
> - On an event page, a visitor can RSVP `yes` or `no` with their name and email.
> - Enforce capacity: block new `yes` RSVPs once the event is full; show "Event full".
> - Show a live count of `yes` RSVPs vs. capacity on each event.
> - Basic validation (required fields, valid email) and friendly error messages.
>
> **Tech**
> - Any modern full-stack default the generator prefers.
> - Persistent storage (a database or file store).
> - A clean, simple UI that surfaces: list of events, event detail + RSVP form, and a "create event" form.
>
> **Deliverable**
> - A running app with clear instructions to run it locally.

---

## 2. Issues Found & Fixed (Post-Export Audit)

All five issues below were identified by auditing and running the exported code locally and were **fixed by hand / with Antigravity after exporting from Bolt** (rather than by re-prompting Bolt):

### Issue 1 — Hard Startup Crash Without External Supabase Credentials (`src/lib/supabase.ts:6–8`)
- **Before:** `src/lib/supabase.ts` threw `new Error('Missing VITE_SUPABASE_URL or VITE_SUPABASE_ANON_KEY')` at module load time. Because `.env` is gitignored, anyone cloning the repository and running `npm install && npm run dev` immediately hit a blank-screen crash.
- **After:** Refactored `src/lib/supabase.ts` to make the Supabase client optional (`isSupabaseConfigured`) and added `src/lib/store.ts`, which automatically uses Supabase when env vars are set and falls back cleanly to a persistent browser `localStorage` backend (with identical CRUD, cascade delete, `(event_id, email)` upsert, and `"Event full"` enforcement) when env vars are absent. Added `.env.example` and a header badge indicating the active storage mode.

### Issue 2 — Stale RSVP Counts on Event List After Returning from `EventDetail` (`src/App.tsx:98`, `src/components/EventDetail.tsx:98–103`)
- **Before:** Submitting or updating an RSVP updated local state inside `EventDetail`, but `App` never updated `rsvpCounts` or reloaded events on `onBack`. Navigating back to the main list displayed stale `"X of Y going"` numbers and outdated `"spots left"` / `"Event full"` badges until a manual browser refresh.
- **After:** Added an `onRsvpChanged` callback from `App` to `EventDetail` that immediately updates `rsvpCounts[event.id]` on every RSVP submission, and triggered `loadEvents()` on `onBack` to guarantee list consistency.

### Issue 3 — Editing Capacity Below Confirmed `"yes"` RSVPs + Missing Row Lock in SQL Trigger (`src/components/EventFormModal.tsx:43–46`, `supabase/migrations/...:101–108`)
- **Before:** `EventFormModal` only validated `capacity >= 1`, allowing an organizer to lower an event's capacity to `2` even when `5` attendees were already confirmed `"yes"` (leaving the UI showing `"5 of 2 going"`). In addition, Bolt's SQL trigger `enforce_rsvp_capacity()` claimed to enforce capacity under concurrency (`.bolt/memory.md`), yet queried `SELECT capacity FROM events WHERE id = NEW.event_id` without `FOR UPDATE`, allowing concurrent `"yes"` RSVPs at `capacity - 1` to race and overbook.
- **After:** Passed `minCapacity` (current confirmed `"yes"` count) into `EventFormModal` with validation rejecting lower values, enforced the same floor inside `store.updateEvent()`, added a `BEFORE UPDATE OF capacity ON events` trigger (`enforce_event_capacity_floor`), and added `FOR UPDATE` row locking to `enforce_rsvp_capacity()` in the SQL migration.

### Issue 4 — Failing `npm run lint`, Full-Event Form UX, and Silent Delete Failures (`src/components/EventDetail.tsx:4, 83–90`, `src/App.tsx:57–62`)
- **Before:** `npm run lint` exited with code `1` due to an unused `X` import in `EventDetail.tsx:4`. When an event was full, `"Yes, I'll be there"` remained pre-selected with no client-side capacity check before submission, and `handleDelete` in `App.tsx` silently returned on error while leaving stale keys in `rsvpCounts`.
- **After:** Removed the unused import (`npm run lint` now exits `0` with 0 errors), defaulted the RSVP form to `"no"` when full while immediately blocking new `"yes"` submissions with `"Event full"`, updated error matching to `.includes('Event full')`, surfaced delete errors to the user via `actionError`, and cleaned up `rsvpCounts` on delete.

### Issue 5 — Missing Local-Run Documentation (`README.md` & `.env.example`)
- **Before:** Even though `PROMPT.md` required clear local-run instructions, Bolt exported no `README.md` and no `.env.example`.
- **After:** Created `README.md` documenting prerequisites, installation, zero-config local storage vs. optional Supabase `.env` setup, and dev/lint/typecheck/build commands.

### Verification After Fixes
- `npm run lint` → **0 errors** (exit `0`)
- `npm run typecheck` (`tsc --noEmit`) → **0 errors** (exit `0`)
- `npm run build` (`vite build`) → succeeded cleanly (`dist/` bundle generated)
- Served `vite preview` locally and verified HTTP `200` on `http://127.0.0.1:4173/`.

---

## 3. What I Learned

Generating Gatherly in one Bolt prompt produced a polished UI and SQL schema in minutes—far faster than scaffolding React, Tailwind, and CRUD screens by hand—yet the audit proved that speed shifts the bottleneck from writing boilerplate to catching subtle state, validation, and operational gaps (such as missing local fallbacks, stale parent state, and missing `FOR UPDATE` locking). Building by hand forces you to think through data ownership and failure modes up front, whereas generated code often looks complete on the happy path while hiding edge-case bugs just beneath the surface. If this app had to improve itself autonomously with minimal human input, **data invariants and cross-component contracts** (such as capacity enforcement across edits/concurrent RSVPs, schema migrations, and env-dependent persistence) would break first as the agent edits one file without updating another. To prevent that, I would add an automated **end-to-end integration + invariant test gate** (Playwright + store/SQL concurrency tests alongside `eslint` and `tsc`) that blocks every self-generated change unless CRUD, capacity floors, full-event rejection, and zero-config local startup all pass.
