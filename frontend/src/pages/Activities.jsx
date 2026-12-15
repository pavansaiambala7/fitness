import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSelector } from 'react-redux';
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogContent,
  Grid,
  IconButton,
  Snackbar,
  Stack,
  Typography,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import CloseIcon from '@mui/icons-material/Close';
import ActivityCard from '../components/ActivityCard';
import RecommendationCard from '../components/RecommendationCard';
import { getActivities, getErrorMessage, getRecommendationByActivity, getRecommendations } from '../services/api';

const POLL_INTERVAL_MS = 5000;

export default function Activities() {
  const navigate = useNavigate();
  const userId = useSelector((state) => state.auth.userId);
  const [activities, setActivities] = useState([]);
  const [statusByActivity, setStatusByActivity] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selected, setSelected] = useState(null);
  const [notice, setNotice] = useState(null);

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

  // Poll while any activity is still waiting for its recommendation.
  const hasPending = useMemo(
    () => activities.some((a) => !['READY', 'FAILED'].includes(statusByActivity[a.id])),
    [activities, statusByActivity],
  );
  useEffect(() => {
    if (!hasPending || error) return undefined;
    const id = setInterval(() => load(false), POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [hasPending, error, load]);

  const handleOpen = async (activity) => {
    const status = statusByActivity[activity.id];
    if (status === 'FAILED') {
      setNotice({ severity: 'error', text: 'Coaching failed for this workout. See Recommendations for details.' });
      return;
    }
    if (status !== 'READY') {
      setNotice({ severity: 'info', text: 'Your coach is still working on this one. It will be ready shortly.' });
      return;
    }
    try {
      setSelected(await getRecommendationByActivity(activity.id));
    } catch (err) {
      setNotice({ severity: 'error', text: getErrorMessage(err) });
    }
  };

  return (
    <Box>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 3 }}>
        <Typography variant="h4">Activities</Typography>
        <Button variant="contained" startIcon={<AddIcon />} onClick={() => navigate('/log')}>
          Log Workout
        </Button>
      </Stack>

      {error && (
        <Alert
          severity="error"
          sx={{ mb: 2 }}
          action={
            <Button color="inherit" size="small" onClick={() => load(true)}>
              Retry
            </Button>
          }
        >
          {error}
        </Alert>
      )}

      {loading ? (
        <Box sx={{ display: 'grid', placeItems: 'center', py: 8 }}>
          <CircularProgress />
        </Box>
      ) : activities.length === 0 ? (
        !error && (
          <Alert severity="info" variant="outlined">
            You haven&apos;t logged any workouts yet.
          </Alert>
        )
      ) : (
        <Grid container spacing={2}>
          {activities.map((activity) => (
            <Grid item xs={12} md={6} xl={4} key={activity.id}>
              <ActivityCard
                activity={activity}
                showStatus
                status={statusByActivity[activity.id]}
                onClick={() => handleOpen(activity)}
              />
            </Grid>
          ))}
        </Grid>
      )}

      <Dialog open={Boolean(selected)} onClose={() => setSelected(null)} maxWidth="md" fullWidth>
        <IconButton
          onClick={() => setSelected(null)}
          aria-label="Close"
          sx={{ position: 'absolute', right: 8, top: 8, zIndex: 1 }}
        >
          <CloseIcon />
        </IconButton>
        <DialogContent sx={{ p: 0 }}>{selected && <RecommendationCard recommendation={selected} />}</DialogContent>
      </Dialog>

      <Snackbar
        open={Boolean(notice)}
        autoHideDuration={4000}
        onClose={() => setNotice(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      >
        {notice ? (
          <Alert severity={notice.severity} variant="filled" onClose={() => setNotice(null)}>
            {notice.text}
          </Alert>
        ) : (
          <span />
        )}
      </Snackbar>
    </Box>
  );
}
