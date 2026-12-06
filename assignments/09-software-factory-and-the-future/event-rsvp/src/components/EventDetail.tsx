import { useEffect, useState } from 'react';
import type { Event, Rsvp } from '@/lib/supabase';
import { isEventFull } from '@/lib/supabase';
import { fetchRsvps, upsertRsvp } from '@/lib/store';
import { Button, Field, inputClass, formatDateTime, CalendarDays, MapPin, Users } from '@/components/ui';
import { ArrowLeft, Check, CircleX } from 'lucide-react';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function EventDetail({
  event,
  onBack,
  onRsvpChanged,
}: {
  event: Event;
  onBack: () => void;
  onRsvpChanged?: (yesCount: number) => void;
}) {
  const [rsvps, setRsvps] = useState<Rsvp[]>([]);
  const [loading, setLoading] = useState(true);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [status, setStatus] = useState<'yes' | 'no'>('yes');
  const [formError, setFormError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetchRsvps(event.id)
      .then((data) => {
        if (cancelled) return;
        setRsvps(data);
        const initialYes = data.filter((r) => r.status === 'yes').length;
        if (isEventFull(event, initialYes)) {
          setStatus('no');
        }
        setLoading(false);
      })
      .catch(() => {
        if (cancelled) return;
        setFormError('Could not load RSVPs. Please refresh the page.');
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [event]);

  const yesCount = rsvps.filter((r) => r.status === 'yes').length;
  const noCount = rsvps.filter((r) => r.status === 'no').length;
  const full = isEventFull(event, yesCount);
  const spotsLeft = Math.max(event.capacity - yesCount, 0);

  async function submitRsvp(e: React.FormEvent) {
    e.preventDefault();
    setSuccessMsg(null);

    if (!name.trim()) {
      setFormError('Please enter your name.');
      return;
    }
    if (!email.trim()) {
      setFormError('Please enter your email.');
      return;
    }
    if (!EMAIL_RE.test(email.trim())) {
      setFormError('Please enter a valid email address.');
      return;
    }

    const trimmedEmail = email.trim().toLowerCase();
    const existing = rsvps.find((r) => r.email.toLowerCase() === trimmedEmail);
    const alreadyGoing = existing?.status === 'yes';

    if (status === 'yes' && full && !alreadyGoing) {
      setFormError('Event full — no more "yes" RSVPs can be accepted.');
      return;
    }

    setFormError(null);
    setSubmitting(true);

    try {
      const updated = await upsertRsvp({
        event_id: event.id,
        name: name.trim(),
        email: trimmedEmail,
        status,
      });
      setRsvps(updated);
      const nextYesCount = updated.filter((r) => r.status === 'yes').length;
      onRsvpChanged?.(nextYesCount);
      setSuccessMsg(
        status === 'yes'
          ? "You're on the list! See you there."
          : "RSVP saved — sorry you can't make it."
      );
      if (isEventFull(event, nextYesCount)) {
        setStatus('no');
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : '';
      if (msg.includes('Event full')) {
        setFormError('Event full — no more "yes" RSVPs can be accepted.');
      } else {
        setFormError('Something went wrong saving your RSVP. Please try again.');
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <button
        type="button"
        onClick={onBack}
        className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-ink-600 transition-colors hover:text-ink-900"
      >
        <ArrowLeft className="h-4 w-4" /> All events
      </button>

      <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-card sm:p-8">
        <h1 className="font-display text-3xl font-semibold leading-tight text-ink-900 sm:text-4xl">
          {event.title}
        </h1>

        <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-sm text-ink-600">
          <span className="flex items-center gap-2">
            <CalendarDays className="h-4 w-4 text-moss-600" />
            {formatDateTime(event.starts_at)}
          </span>
          <span className="flex items-center gap-2">
            <MapPin className="h-4 w-4 text-moss-600" />
            {event.location}
          </span>
        </div>

        {event.description && (
          <p className="mt-5 leading-relaxed text-ink-700">{event.description}</p>
        )}

        <div className="mt-6 flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-moss-100 px-3.5 py-1.5 text-sm font-medium text-moss-800">
            <Check className="h-4 w-4" /> {yesCount} going
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-ink-100 px-3.5 py-1.5 text-sm font-medium text-ink-700">
            <CircleX className="h-4 w-4" /> {noCount} can't come
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-clay-100 px-3.5 py-1.5 text-sm font-medium text-clay-800">
            <Users className="h-4 w-4" />
            {full ? 'Event full' : `${spotsLeft} of ${event.capacity} spots left`}
          </span>
        </div>
      </div>

      <div className="mt-8 grid gap-8 md:grid-cols-[1fr_320px]">
        <div>
          <h2 className="font-display text-xl font-semibold text-ink-900">RSVP to this event</h2>
          {full && (
            <p className="mt-2 rounded-lg bg-clay-50 px-3.5 py-2.5 text-sm text-clay-800">
              Event full — new "yes" RSVPs are closed, but you can still RSVP "no" or update an
              existing response.
            </p>
          )}
          <form onSubmit={submitRsvp} className="mt-4 space-y-4" noValidate>
            <Field label="Your name">
              <input
                className={inputClass}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Jamie Rivera"
              />
            </Field>
            <Field label="Email">
              <input
                type="email"
                className={inputClass}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
              />
            </Field>
            <div>
              <span className="mb-1.5 block text-sm font-medium text-ink-800">
                Are you coming?
              </span>
              <div className="flex gap-2">
                {(['yes', 'no'] as const).map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => setStatus(s)}
                    className={`flex-1 rounded-lg border px-4 py-2.5 text-sm font-medium transition-all duration-150 ${
                      status === s
                        ? s === 'yes'
                          ? 'border-moss-600 bg-moss-600 text-white shadow-sm'
                          : 'border-ink-700 bg-ink-700 text-white shadow-sm'
                        : 'border-ink-200 bg-white text-ink-700 hover:border-ink-300'
                    }`}
                  >
                    {s === 'yes' ? "Yes, I'll be there" : "No, I can't make it"}
                  </button>
                ))}
              </div>
            </div>

            {formError && (
              <p className="rounded-lg bg-red-50 px-3.5 py-2.5 text-sm text-red-700">{formError}</p>
            )}
            {successMsg && (
              <p className="rounded-lg bg-moss-50 px-3.5 py-2.5 text-sm text-moss-800">
                {successMsg}
              </p>
            )}

            <Button type="submit" disabled={submitting}>
              {submitting ? 'Sending…' : 'Send RSVP'}
            </Button>
          </form>
        </div>

        <aside>
          <h3 className="font-display text-lg font-semibold text-ink-900">Who's responded</h3>
          {loading ? (
            <p className="mt-3 text-sm text-ink-500">Loading…</p>
          ) : rsvps.length === 0 ? (
            <p className="mt-3 text-sm text-ink-500">No RSVPs yet — be the first!</p>
          ) : (
            <ul className="mt-3 space-y-2">
              {rsvps.map((r) => (
                <li
                  key={r.id}
                  className="flex items-center justify-between rounded-lg border border-ink-100 bg-white px-3.5 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink-900">{r.name}</p>
                    <p className="truncate text-xs text-ink-500">{r.email}</p>
                  </div>
                  <span
                    className={`ml-3 shrink-0 rounded-full px-2.5 py-0.5 text-xs font-medium ${
                      r.status === 'yes'
                        ? 'bg-moss-100 text-moss-800'
                        : 'bg-ink-100 text-ink-600'
                    }`}
                  >
                    {r.status === 'yes' ? 'Going' : "Can't come"}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </aside>
      </div>
    </div>
  );
}
