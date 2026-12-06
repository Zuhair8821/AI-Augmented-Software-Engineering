import { isSupabaseConfigured, supabase, type Event, type Rsvp } from '@/lib/supabase';

export type RsvpCounts = Record<string, number>;

export interface EventPayload {
  title: string;
  description: string | null;
  starts_at: string;
  location: string;
  capacity: number;
}

export interface RsvpPayload {
  event_id: string;
  name: string;
  email: string;
  status: 'yes' | 'no';
}

const EVENTS_KEY = 'gatherly_events_v1';
const RSVPS_KEY = 'gatherly_rsvps_v1';

export const storageMode: 'supabase' | 'local' = isSupabaseConfigured ? 'supabase' : 'local';

function createId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `id-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function seedLocalIfEmpty(): { events: Event[]; rsvps: Rsvp[] } {
  const existingRaw = localStorage.getItem(EVENTS_KEY);
  if (existingRaw !== null) {
    try {
      const events = JSON.parse(existingRaw) as Event[];
      const rsvps = JSON.parse(localStorage.getItem(RSVPS_KEY) ?? '[]') as Rsvp[];
      return { events, rsvps };
    } catch {
      // Corrupt local storage falls back to a clean seed below.
    }
  }

  const now = new Date();
  const nextWeek = new Date(now.getTime() + 7 * 24 * 60 * 60 * 1000);
  const inTwoWeeks = new Date(now.getTime() + 14 * 24 * 60 * 60 * 1000);
  const ev1Id = createId();
  const ev2Id = createId();

  const seededEvents: Event[] = [
    {
      id: ev1Id,
      title: 'Neighborhood Coffee & Code',
      description: 'Casual Saturday morning meetup to share side projects and swap ideas.',
      starts_at: nextWeek.toISOString(),
      location: 'Cedar Roasters, 42 Oak St',
      capacity: 3,
      created_at: now.toISOString(),
    },
    {
      id: ev2Id,
      title: 'Community Garden Potluck',
      description: 'Bring a dish to share as we kick off the season together.',
      starts_at: inTwoWeeks.toISOString(),
      location: 'Riverside Pavilion',
      capacity: 20,
      created_at: now.toISOString(),
    },
  ];
  const seededRsvps: Rsvp[] = [
    {
      id: createId(),
      event_id: ev1Id,
      name: 'Jamie Rivera',
      email: 'jamie@example.com',
      status: 'yes',
      created_at: now.toISOString(),
    },
  ];

  localStorage.setItem(EVENTS_KEY, JSON.stringify(seededEvents));
  localStorage.setItem(RSVPS_KEY, JSON.stringify(seededRsvps));
  return { events: seededEvents, rsvps: seededRsvps };
}

function saveLocal(events: Event[], rsvps: Rsvp[]): void {
  localStorage.setItem(EVENTS_KEY, JSON.stringify(events));
  localStorage.setItem(RSVPS_KEY, JSON.stringify(rsvps));
}

export async function fetchEventsWithCounts(): Promise<{
  events: Event[];
  rsvpCounts: RsvpCounts;
}> {
  if (supabase) {
    const { data, error } = await supabase
      .from('events')
      .select('*')
      .order('starts_at', { ascending: true });
    if (error) throw new Error(error.message);

    const events = (data ?? []) as Event[];
    const rsvpCounts: RsvpCounts = {};
    if (events.length > 0) {
      const { data: counts, error: countErr } = await supabase
        .from('rsvps')
        .select('event_id, status');
      if (countErr) throw new Error(countErr.message);
      for (const r of counts ?? []) {
        if (r.status === 'yes') {
          rsvpCounts[r.event_id] = (rsvpCounts[r.event_id] ?? 0) + 1;
        }
      }
    }
    return { events, rsvpCounts };
  }

  const { events, rsvps } = seedLocalIfEmpty();
  const rsvpCounts: RsvpCounts = {};
  for (const r of rsvps) {
    if (r.status === 'yes') {
      rsvpCounts[r.event_id] = (rsvpCounts[r.event_id] ?? 0) + 1;
    }
  }
  const ordered = [...events].sort(
    (a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime()
  );
  return { events: ordered, rsvpCounts };
}

export async function createEvent(payload: EventPayload): Promise<string> {
  if (supabase) {
    const { data, error } = await supabase
      .from('events')
      .insert(payload)
      .select('id')
      .maybeSingle();
    if (error) throw new Error(error.message);
    if (!data) throw new Error('Could not save the event.');
    return data.id as string;
  }

  const { events, rsvps } = seedLocalIfEmpty();
  const created: Event = {
    id: createId(),
    ...payload,
    created_at: new Date().toISOString(),
  };
  saveLocal([...events, created], rsvps);
  return created.id;
}

export async function updateEvent(id: string, payload: EventPayload): Promise<string> {
  if (supabase) {
    const { count, error: countErr } = await supabase
      .from('rsvps')
      .select('id', { count: 'exact', head: true })
      .eq('event_id', id)
      .eq('status', 'yes');
    if (countErr) throw new Error(countErr.message);
    const confirmedYes = count ?? 0;
    if (payload.capacity < confirmedYes) {
      throw new Error(
        `Capacity cannot be lower than the ${confirmedYes} confirmed "yes" RSVP(s).`
      );
    }

    const { data, error } = await supabase
      .from('events')
      .update(payload)
      .eq('id', id)
      .select('id')
      .maybeSingle();
    if (error) throw new Error(error.message);
    if (!data) throw new Error('Could not save the event.');
    return data.id as string;
  }

  const { events, rsvps } = seedLocalIfEmpty();
  const confirmedYes = rsvps.filter((r) => r.event_id === id && r.status === 'yes').length;
  if (payload.capacity < confirmedYes) {
    throw new Error(
      `Capacity cannot be lower than the ${confirmedYes} confirmed "yes" RSVP(s).`
    );
  }
  const nextEvents = events.map((ev) => (ev.id === id ? { ...ev, ...payload } : ev));
  saveLocal(nextEvents, rsvps);
  return id;
}

export async function deleteEvent(id: string): Promise<void> {
  if (supabase) {
    const { error } = await supabase.from('events').delete().eq('id', id);
    if (error) throw new Error(error.message);
    return;
  }

  const { events, rsvps } = seedLocalIfEmpty();
  saveLocal(
    events.filter((ev) => ev.id !== id),
    rsvps.filter((r) => r.event_id !== id)
  );
}

export async function fetchRsvps(eventId: string): Promise<Rsvp[]> {
  if (supabase) {
    const { data, error } = await supabase
      .from('rsvps')
      .select('*')
      .eq('event_id', eventId)
      .order('created_at', { ascending: true });
    if (error) throw new Error(error.message);
    return (data ?? []) as Rsvp[];
  }

  const { rsvps } = seedLocalIfEmpty();
  return rsvps
    .filter((r) => r.event_id === eventId)
    .sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
}

export async function upsertRsvp(payload: RsvpPayload): Promise<Rsvp[]> {
  const normalizedEmail = payload.email.trim().toLowerCase();
  const trimmedName = payload.name.trim();

  if (supabase) {
    const existingList = await fetchRsvps(payload.event_id);
    const existing = existingList.find((r) => r.email.toLowerCase() === normalizedEmail);
    const { error } = existing
      ? await supabase
          .from('rsvps')
          .update({ name: trimmedName, status: payload.status })
          .eq('id', existing.id)
      : await supabase.from('rsvps').insert({
          event_id: payload.event_id,
          name: trimmedName,
          email: normalizedEmail,
          status: payload.status,
        });
    if (error) throw new Error(error.message);
    return fetchRsvps(payload.event_id);
  }

  const { events, rsvps } = seedLocalIfEmpty();
  const ev = events.find((e) => e.id === payload.event_id);
  if (!ev) throw new Error('Event not found.');

  const existing = rsvps.find(
    (r) => r.event_id === payload.event_id && r.email.toLowerCase() === normalizedEmail
  );

  if (payload.status === 'yes') {
    const otherYesCount = rsvps.filter(
      (r) => r.event_id === payload.event_id && r.status === 'yes' && r.id !== existing?.id
    ).length;
    if (otherYesCount >= ev.capacity) {
      throw new Error('Event full');
    }
  }

  const nextRsvps = existing
    ? rsvps.map((r) =>
        r.id === existing.id ? { ...r, name: trimmedName, status: payload.status } : r
      )
    : [
        ...rsvps,
        {
          id: createId(),
          event_id: payload.event_id,
          name: trimmedName,
          email: normalizedEmail,
          status: payload.status,
          created_at: new Date().toISOString(),
        },
      ];

  saveLocal(events, nextRsvps);
  return nextRsvps
    .filter((r) => r.event_id === payload.event_id)
    .sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
}
