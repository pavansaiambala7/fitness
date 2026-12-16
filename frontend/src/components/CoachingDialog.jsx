import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogContent,
  IconButton,
  LinearProgress,
  Typography,
} from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import RefreshIcon from '@mui/icons-material/Refresh';
import RecommendationCard from './RecommendationCard';
import { getErrorMessage, getRecommendationByActivity, regenerateRecommendation } from '../services/api';
import { formatActivityType, formatDateTime } from '../utils/activity';

const POLL_INTERVAL_MS = 5000;

/**
 * Shows the coaching for one workout, with retry/regenerate, and polls while it is pending.
 *
 * @param {object} props
 * @param {object|null} props.activity  the workout to show; null closes the dialog
 * @param {string} [props.status]       READY / FAILED / PENDING / STALLED
 * @param {Function} props.onClose
 * @param {Function} [props.onChanged]  called after a retry so the caller can refresh its list
 */
export default function CoachingDialog({ activity, status, onClose, onChanged }) {
  const [rec, setRec] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [regenerating, setRegenerating] = useState(false);
  const activityId = activity?.id;

  const fetchRec = useCallback(async () => {
    try {
      setRec(await getRecommendationByActivity(activityId));
      setError(null);
    } catch (err) {
      if (err?.response?.status === 404) setRec(null);
      else setError(getErrorMessage(err));
    }
  }, [activityId]);

  useEffect(() => {
    setRec(null);
    setError(null);
    if (!activityId) return;
    setLoading(true);
    fetchRec().finally(() => setLoading(false));
  }, [activityId, fetchRec]);

  const pending = activityId && (rec ? rec.status === 'PENDING' : status === 'PENDING');
  useEffect(() => {
    if (!pending) return undefined;
    const id = setInterval(async () => {
      await fetchRec();
      onChanged?.();
    }, POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [pending, fetchRec, onChanged]);

  const handleRegenerate = async () => {
    setRegenerating(true);
    setError(null);
    try {
      setRec(await regenerateRecommendation(activityId));
      onChanged?.();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setRegenerating(false);
    }
  };

  let body;
  if (loading) {
    body = (
      <Box sx={{ display: 'grid', placeItems: 'center', py: 6 }}>
        <CircularProgress />
      </Box>
    );
  } else if (rec) {
    body = <RecommendationCard recommendation={rec} onRegenerate={handleRegenerate} regenerating={regenerating} />;
  } else if (activity) {
    // No recommendation row: either still queued, or it never started.
    const stalled = status === 'STALLED';
    body = (
      <Box sx={{ p: 3 }}>
        <Typography variant="h6">{formatActivityType(activity.type)}</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          {formatDateTime(activity.start_time)} · {activity.duration_minutes} min · {activity.calories_burned} kcal
        </Typography>
        {stalled ? (
          <Alert
            severity="error"
            variant="outlined"
            action={
              <Button
                color="inherit"
                size="small"
                startIcon={regenerating ? <CircularProgress size={14} color="inherit" /> : <RefreshIcon />}
                disabled={regenerating}
                onClick={handleRegenerate}
              >
                Retry
              </Button>
            }
          >
            Coaching for this workout didn&apos;t start. Retry to generate it now.
          </Alert>
        ) : (
          <>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
              Your coach is analysing this workout…
            </Typography>
            <LinearProgress />
          </>
        )}
      </Box>
    );
  }

  return (
    <Dialog open={Boolean(activity)} onClose={onClose} maxWidth="md" fullWidth>
      <IconButton onClick={onClose} aria-label="Close" sx={{ position: 'absolute', right: 8, top: 8, zIndex: 1 }}>
        <CloseIcon />
      </IconButton>
      <DialogContent sx={{ p: 0 }}>
        {error && (
          <Alert severity="error" sx={{ m: 2, mr: 7 }}>
            {error}
          </Alert>
        )}
        {body}
      </DialogContent>
    </Dialog>
  );
}
