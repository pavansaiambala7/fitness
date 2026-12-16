import { useCallback, useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { Alert, Box, Button, CircularProgress, Stack, Typography } from '@mui/material';
import RecommendationCard from '../components/RecommendationCard';
import { getErrorMessage, getRecommendations, regenerateRecommendation } from '../services/api';

const POLL_INTERVAL_MS = 5000;

export default function Recommendations() {
  const userId = useSelector((state) => state.auth.userId);
  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [regeneratingId, setRegeneratingId] = useState(null);

  const load = useCallback(
    async (initial = false) => {
      if (initial) setLoading(true);
      try {
        setRecommendations(await getRecommendations(userId));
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

  const handleRegenerate = async (rec) => {
    setRegeneratingId(rec.activity_id);
    try {
      const updated = await regenerateRecommendation(rec.activity_id);
      setRecommendations((list) => list.map((r) => (r.id === updated.id ? updated : r)));
      setError(null);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setRegeneratingId(null);
    }
  };

  const hasPending = recommendations.some((r) => r.status === 'PENDING');
  useEffect(() => {
    if (!hasPending || error) return undefined;
    const id = setInterval(() => load(false), POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [hasPending, error, load]);

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Recommendations
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 3 }}>
        Coaching generated from your workouts, profile and the fitness knowledge base.
      </Typography>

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
      ) : recommendations.length === 0 ? (
        !error && (
          <Alert severity="info" variant="outlined">
            No recommendations yet. Log a workout and your coach will analyse it within a few seconds.
          </Alert>
        )
      ) : (
        <Stack spacing={2}>
          {recommendations.map((rec) => (
            <RecommendationCard
              key={rec.id}
              recommendation={rec}
              onRegenerate={() => handleRegenerate(rec)}
              regenerating={regeneratingId === rec.activity_id}
            />
          ))}
        </Stack>
      )}
    </Box>
  );
}
