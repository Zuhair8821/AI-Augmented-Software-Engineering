import { useCallback, useEffect, useState } from 'react';
import type { Event } from '@/lib/supabase';
import {
  deleteEvent,
  fetchEventsWithCounts,
  storageMode,
  type RsvpCounts,
} from '@/lib/store';
import { EventCard } from '@/components/EventCard';
import { EventFormModal, emptyEventForm, eventToForm } from '@/components/EventFormModal';
import type { EventFormValues } from '@/components/EventFormModal';
import { EventDetail } from '@/components/EventDetail';
import { Button } from '@/components/ui';
import { CalendarDays, Database, Plus } from 'lucide-react';

export default function App() {
  const [events, setEvents] = useState<Event[]>([]);
  const [rsvpCounts, setRsvpCounts] = useState<RsvpCounts>({});
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [formMode, setFormMode] = useState<'closed' | 'new' | 'edit'>('closed');
  const [editForm, setEditForm] = useState<EventFormValues>(emptyEventForm());
  const [editMinCapacity, setEditMinCapacity] = useState<number>(1);

  const loadEvents = useCallback(async () => {
    try {
      const { events: rows, rsvpCounts: counts } = await fetchEventsWithCounts();
      setLoadError(null);
      setEvents(rows);
      setRsvpCounts(counts);
    } catch {
      setLoadError('Could not load events. Please refresh the page.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadEvents();
  }, [loadEvents]);

  const selected = events.find((e) => e.id === selectedId) ?? null;

  async function handleDelete(id: string) {
    setActionError(null);
    try {
      await deleteEvent(id);
      setEvents((prev) => prev.filter((e) => e.id !== id));
      setRsvpCounts((prev) => {
        const next = { ...prev };
        delete next[id];
        return next;
      });
      if (selectedId === id) setSelectedId(null);
    } catch {
      setActionError('Could not delete that event. Please try again.');
    }
  }

  function openEdit(ev: Event) {
    setEditForm(eventToForm(ev));
    setEditMinCapacity(Math.max(1, rsvpCounts[ev.id] ?? 0));
    setFormMode('edit');
  }

  const sortedEvents = [...events].sort((a, b) => {
    const aPast = new Date(a.starts_at).getTime() < Date.now();
    const bPast = new Date(b.starts_at).getTime() < Date.now();
    if (aPast !== bPast) return aPast ? 1 : -1;
    return new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime();
  });

  return (
    <div className="min-h-screen bg-ink-50 text-ink-900">
      <header className="sticky top-0 z-40 border-b border-ink-200/70 bg-ink-50/90 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-4 sm:px-6">
          <button
            type="button"
            onClick={() => setSelectedId(null)}
            className="flex items-center gap-2.5"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-moss-600 text-white">
              <CalendarDays className="h-5 w-5" />
            </span>
            <span className="font-display text-xl font-semibold tracking-tight">Gatherly</span>
          </button>
          <div className="flex items-center gap-3">
            <span
              className="hidden items-center gap-1.5 rounded-full border border-ink-200 bg-white px-2.5 py-1 text-xs font-medium text-ink-600 sm:inline-flex"
              title={
                storageMode === 'supabase'
                  ? 'Connected to Supabase'
                  : 'Running with persistent browser localStorage (no Supabase env vars required)'
              }
            >
              <Database className="h-3.5 w-3.5 text-moss-600" />
              {storageMode === 'supabase' ? 'Supabase' : 'Local storage'}
            </span>
            <Button
              onClick={() => {
                setEditMinCapacity(1);
                setFormMode('new');
              }}
            >
              <Plus className="h-4 w-4" /> New event
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-10">
        {actionError && (
          <p className="mb-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">
            {actionError}
          </p>
        )}

        {selected ? (
          <EventDetail
            event={selected}
            onBack={() => {
              setSelectedId(null);
              loadEvents();
            }}
            onRsvpChanged={(yesCount) =>
              setRsvpCounts((prev) => ({ ...prev, [selected.id]: yesCount }))
            }
          />
        ) : loading ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {[0, 1, 2].map((i) => (
              <div
                key={i}
                className="h-56 animate-pulse rounded-2xl border border-ink-200 bg-white/70"
              />
            ))}
          </div>
        ) : loadError ? (
          <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{loadError}</p>
        ) : sortedEvents.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-ink-300 bg-white/60 px-6 py-16 text-center">
            <CalendarDays className="mx-auto h-10 w-10 text-ink-300" />
            <h2 className="mt-4 font-display text-xl font-semibold text-ink-900">
              No events yet
            </h2>
            <p className="mx-auto mt-2 max-w-sm text-ink-600">
              Create your first event and start collecting RSVPs in seconds.
            </p>
            <div className="mt-6">
              <Button
                onClick={() => {
                  setEditMinCapacity(1);
                  setFormMode('new');
                }}
              >
                <Plus className="h-4 w-4" /> Create event
              </Button>
            </div>
          </div>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {sortedEvents.map((ev) => (
              <EventCard
                key={ev.id}
                event={ev}
                yesCount={rsvpCounts[ev.id] ?? 0}
                onOpen={() => setSelectedId(ev.id)}
                onEdit={() => openEdit(ev)}
                onDelete={() => handleDelete(ev.id)}
              />
            ))}
          </div>
        )}
      </main>

      {formMode !== 'closed' && (
        <EventFormModal
          initial={formMode === 'edit' ? editForm : emptyEventForm()}
          minCapacity={formMode === 'edit' ? editMinCapacity : 1}
          onClose={() => setFormMode('closed')}
          onSaved={() => {
            setFormMode('closed');
            loadEvents();
          }}
        />
      )}
    </div>
  );
}
