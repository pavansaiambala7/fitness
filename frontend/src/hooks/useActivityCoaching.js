import { useCallback, useEffect, useMemo, useState } from 'react';
import { getActivities, getErrorMessage, getRecommendations } from '../services/api';

const POLL_INTERVAL_MS = 5000;
// A workout with no recommendation row after this long will not get one on its own
// (for example its event was dead-lettered), so stop showing it as pending.
export const STALLED_AFTER_MS = 2 * 60 * 1000;

/**
 * Coaching status for an activity: READY / FAILED / PENDING from its recommendation,
 * or STALLED when no recommendation exists long after the workout was logged.
 */
export function coachingStatus(activity, statusByActivity, now = Date.now()) {
  const status = statusByActivity[activity.id];
  if (status) return status;
  const loggedAt = new Date(activity.updated_at || activity.created_at).getTime();
  return now - loggedAt > STALLED_AFTER_MS ? 'STALLED' : 'PENDING';
}

/** Loads the user's activities and their coaching statuses, polling while any are pending. */
export default function useActivityCoaching(userId) {
  const [activities, setActivities] = useState([]);
  const [statusByActivity, setStatusByActivity] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const load = useCallback(
    async (initial = false) => {
      if (initial) setLoading(true);
      try {
        const [acts, recs] = await Promise.all([getActivities(), getRecommendations(userId)]);
        setActivities(acts);
        setStatusByActivity(Object.fromEntries(recs.map((r) => [r.activity_id, r.status])));
        setError(null);
      } catch (err) {
        setError(getErrorMessage(err));
      } finally {
        if (initial) setLoading(false);
      }
    },
    [userId],
  );

  useEffect(() => {
    load(true);
  }, [load]);

  const statuses = useMemo(() => {
    const now = Date.now();
    return Object.fromEntries(activities.map((a) => [a.id, coachingStatus(a, statusByActivity, now)]));
  }, [activities, statusByActivity]);

  const hasPending = useMemo(() => Object.values(statuses).some((s) => s === 'PENDING'), [statuses]);
  useEffect(() => {
    if (!hasPending || error) return undefined;
    const id = setInterval(() => load(false), POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [hasPending, error, load]);

  return { activities, statuses, loading, error, reload: load };
}
