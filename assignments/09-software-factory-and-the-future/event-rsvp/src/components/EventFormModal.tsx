import { useState } from 'react';
import type { Event } from '@/lib/supabase';
import { createEvent, updateEvent } from '@/lib/store';
import { Button, Field, inputClass } from '@/components/ui';
import { X } from 'lucide-react';

export interface EventFormValues {
  id?: string;
  title: string;
  description: string;
  starts_at: string; // datetime-local value
  location: string;
  capacity: string;
}

export function emptyEventForm(): EventFormValues {
  return { title: '', description: '', starts_at: '', location: '', capacity: '' };
}

export function eventToForm(ev: Event): EventFormValues {
  const d = new Date(ev.starts_at);
  const pad = (n: number) => String(n).padStart(2, '0');
  const local = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours()
  )}:${pad(d.getMinutes())}`;
  return {
    id: ev.id,
    title: ev.title,
    description: ev.description ?? '',
    starts_at: local,
    location: ev.location,
    capacity: String(ev.capacity),
  };
}

function validate(v: EventFormValues, minCapacity: number): Record<string, string> {
  const errors: Record<string, string> = {};
  if (!v.title.trim()) errors.title = 'Please give the event a title.';
  if (!v.starts_at) errors.starts_at = 'Please pick a date and time.';
  else if (isNaN(new Date(v.starts_at).getTime()))
    errors.starts_at = 'That date and time does not look valid.';
  if (!v.location.trim()) errors.location = 'Please add a location.';
  const cap = Number(v.capacity);
  if (!v.capacity.trim()) errors.capacity = 'Please set a capacity.';
  else if (!Number.isInteger(cap) || cap < 1)
    errors.capacity = 'Capacity must be a whole number of at least 1.';
  else if (cap < minCapacity)
    errors.capacity = `Capacity cannot be lower than the ${minCapacity} confirmed "yes" RSVP(s).`;
  return errors;
}

export function EventFormModal({
  initial,
  minCapacity = 1,
  onClose,
  onSaved,
}: {
  initial: EventFormValues;
  minCapacity?: number;
  onClose: () => void;
  onSaved: (id: string) => void;
}) {
  const [values, setValues] = useState<EventFormValues>(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const isEdit = Boolean(initial.id);

  const set = (key: keyof EventFormValues) => (e: { target: { value: string } }) =>
    setValues((v) => ({ ...v, [key]: e.target.value }));

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const errs = validate(values, minCapacity);
    setErrors(errs);
    if (Object.keys(errs).length > 0) return;

    setSaving(true);
    setServerError(null);
    const payload = {
      title: values.title.trim(),
      description: values.description.trim() || null,
      starts_at: new Date(values.starts_at).toISOString(),
      location: values.location.trim(),
      capacity: Number(values.capacity),
    };

    try {
      const savedId = isEdit
        ? await updateEvent(initial.id!, payload)
        : await createEvent(payload);
      onSaved(savedId);
    } catch (err) {
      setServerError(
        err instanceof Error && err.message
          ? err.message
          : 'Something went wrong saving the event. Please try again.'
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-ink-900/50 p-0 backdrop-blur-sm sm:items-center sm:p-6">
      <div className="max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-t-2xl bg-white p-6 shadow-xl sm:rounded-2xl sm:p-8">
        <div className="mb-6 flex items-start justify-between">
          <h2 className="font-display text-2xl font-semibold text-ink-900">
            {isEdit ? 'Edit event' : 'New event'}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1.5 text-ink-500 transition hover:bg-ink-100 hover:text-ink-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <Field label="Title" error={errors.title}>
            <input
              className={inputClass}
              value={values.title}
              onChange={set('title')}
              placeholder="Summer garden party"
            />
          </Field>
          <Field label="Description" error={errors.description}>
            <textarea
              className={`${inputClass} min-h-[88px] resize-y`}
              value={values.description}
              onChange={set('description')}
              placeholder="What should attendees know?"
            />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Date & time" error={errors.starts_at}>
              <input
                type="datetime-local"
                className={inputClass}
                value={values.starts_at}
                onChange={set('starts_at')}
              />
            </Field>
            <Field label="Capacity" error={errors.capacity}>
              <input
                type="number"
                min={minCapacity}
                className={inputClass}
                value={values.capacity}
                onChange={set('capacity')}
                placeholder="50"
              />
            </Field>
          </div>
          <Field label="Location" error={errors.location}>
            <input
              className={inputClass}
              value={values.location}
              onChange={set('location')}
              placeholder="Community hall, Main St"
            />
          </Field>

          {serverError && (
            <p className="rounded-lg bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
              {serverError}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? 'Saving…' : isEdit ? 'Save changes' : 'Create event'}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
