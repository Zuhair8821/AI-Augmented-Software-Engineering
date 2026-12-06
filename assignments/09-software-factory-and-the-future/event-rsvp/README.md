# Gatherly — Event RSVP App

A React + TypeScript + Vite Event RSVP web app initially generated with [bolt.new](https://bolt.new/) and audited/hardened locally.

## Features
- **Event CRUD:** Create, view, edit, and delete events (`title`, `description`, `starts_at`, `location`, `capacity`).
- **RSVP Flow:** Visitors RSVP `yes` or `no` by name and email (re-submitting with the same email updates their response instead of duplicating).
- **Capacity Enforcement:** Live `yes` RSVP count vs. capacity on both event cards and event detail pages; blocks new `"yes"` RSVPs once full (`"Event full"`), and prevents editing an event's capacity below its current confirmed `"yes"` RSVPs.
- **Persistent Storage:** Works out of the box locally using persistent browser `localStorage`, or automatically switches to Supabase when environment variables are provided.

---

## Prerequisites
- **Node.js** 18+ (verified on Node.js `v24.14.0`)
- **npm** 9+ (verified on npm `11.9.0`)

---

## Installation

```bash
cd assignments/09-software-factory-and-the-future/event-rsvp
npm install
```

---

## Environment Variables (Optional)

By default, Gatherly runs with **zero external configuration** using persistent browser `localStorage` (seeded with two sample events on first launch).

To connect Gatherly to a **Supabase** PostgreSQL backend instead:
1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Fill in your Supabase project values in `.env`:
   ```env
   VITE_SUPABASE_URL=https://<your-project-ref>.supabase.co
   VITE_SUPABASE_ANON_KEY=<your-anon-key>
   ```
3. Apply the schema & capacity-enforcement triggers in `supabase/migrations/20261206202147_create_events_and_rsvps.sql` to your Supabase database.

*(Never commit `.env` to Git; it is ignored by `.gitignore`.)*

---

## Running & Verifying Locally

```bash
npm run dev        # Start local Vite dev server (default: http://localhost:5173)
npm run lint       # Run ESLint across the codebase
npm run typecheck  # Run TypeScript type checking (tsc --noEmit)
npm run build      # Build production bundle into dist/
npm run preview    # Preview the production build locally
```

---

## Project Structure
- `src/App.tsx` — Event list, create/edit/delete orchestration, storage mode indicator
- `src/components/EventCard.tsx` — Event summary card with live capacity progress bar and delete confirmation
- `src/components/EventDetail.tsx` — Event detail view, RSVP form, validation, capacity enforcement, and attendee list
- `src/components/EventFormModal.tsx` — Create/edit event modal with capacity floor validation
- `src/lib/supabase.ts` — Optional Supabase client initialization and shared types
- `src/lib/store.ts` — Unified persistence layer (Supabase when configured, persistent `localStorage` fallback otherwise)
- `supabase/migrations/20261206202147_create_events_and_rsvps.sql` — PostgreSQL schema, RLS policies, `FOR UPDATE` row-locked capacity trigger, and capacity-floor trigger
- `writeup.md` — Generation prompt, audit findings, fixes, and Week 9 reflection
