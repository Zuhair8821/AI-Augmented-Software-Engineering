import { useMemo, useState } from 'react';
import type { Event } from '@/lib/supabase';
import { formatDateTime, CalendarDays, MapPin, Users, Pencil, Trash2 } from '@/components/ui';


export function EventCard({
  event,
  yesCount,
  onOpen,
  onEdit,
  onDelete,
}: {
  event: Event;
  yesCount: number;
  onOpen: () => void;
  onEdit: () => void;
  onDelete: () => void;
}) {
  const [confirming, setConfirming] = useState(false);
  const full = yesCount >= event.capacity;
  const spotsLeft = Math.max(event.capacity - yesCount, 0);
  const pct = Math.min(Math.round((yesCount / event.capacity) * 100), 100);
  const isPast = useMemo(
    () => new Date(event.starts_at).getTime() < Date.now(),
    [event.starts_at]
  );

  return (
    <div className="group relative flex flex-col rounded-2xl border border-ink-200 bg-white p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:shadow-card-hover">
      <div className="mb-2 flex items-center gap-2">
        {isPast && (
          <span className="rounded-full bg-ink-100 px-2.5 py-0.5 text-xs font-medium text-ink-600">
            Past
          </span>
        )}
        {full && !isPast && (
          <span className="rounded-full bg-clay-100 px-2.5 py-0.5 text-xs font-medium text-clay-700">
            Event full
          </span>
        )}
        {!full && !isPast && (
          <span className="rounded-full bg-moss-100 px-2.5 py-0.5 text-xs font-medium text-moss-700">
            {spotsLeft} {spotsLeft === 1 ? 'spot' : 'spots'} left
          </span>
        )}
      </div>

      <button
        type="button"
        onClick={onOpen}
        className="text-left"
        aria-label={`Open ${event.title}`}
      >
        <h3 className="font-display text-xl font-semibold leading-snug text-ink-900 transition-colors group-hover:text-moss-700">
          {event.title}
        </h3>
      </button>

      {event.description && (
        <p className="mt-1.5 line-clamp-2 text-sm leading-relaxed text-ink-600">
          {event.description}
        </p>
      )}

      <div className="mt-4 space-y-1.5 text-sm text-ink-600">
        <p className="flex items-center gap-2">
          <CalendarDays className="h-4 w-4 shrink-0 text-moss-600" />
          {formatDateTime(event.starts_at)}
        </p>
        <p className="flex items-center gap-2">
          <MapPin className="h-4 w-4 shrink-0 text-moss-600" />
          {event.location}
        </p>
      </div>

      <div className="mt-4">
        <div className="mb-1 flex items-center justify-between text-xs font-medium text-ink-600">
          <span className="flex items-center gap-1.5">
            <Users className="h-3.5 w-3.5" />
            {yesCount} of {event.capacity} going
          </span>
          <span>{pct}%</span>
        </div>
        <div className="h-1.5 overflow-hidden rounded-full bg-ink-100">
          <div
            className={`h-full rounded-full transition-all duration-500 ${
              full ? 'bg-clay-400' : 'bg-moss-500'
            }`}
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      <div className="mt-4 flex items-center justify-between border-t border-ink-100 pt-3">
        <button
          type="button"
          onClick={onOpen}
          className="text-sm font-medium text-moss-700 transition-colors hover:text-moss-800"
        >
          View & RSVP →
        </button>
        <div className="flex gap-1 opacity-60 transition-opacity group-hover:opacity-100">
          <button
            type="button"
            aria-label="Edit event"
            onClick={onEdit}
            className="rounded-lg p-2 text-ink-500 transition-colors hover:bg-ink-100 hover:text-ink-800"
          >
            <Pencil className="h-4 w-4" />
          </button>
          {confirming ? (
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={onDelete}
                className="rounded-lg bg-red-700 px-2.5 py-1.5 text-xs font-medium text-white transition-colors hover:bg-red-800"
              >
                Delete?
              </button>
              <button
                type="button"
                aria-label="Cancel delete"
                onClick={() => setConfirming(false)}
                className="rounded-lg px-2 py-1.5 text-xs text-ink-500 hover:bg-ink-100"
              >
                No
              </button>
            </div>
          ) : (
            <button
              type="button"
              aria-label="Delete event"
              onClick={() => setConfirming(true)}
              className="rounded-lg p-2 text-ink-500 transition-colors hover:bg-ink-100 hover:text-red-700"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
