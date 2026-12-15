import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSelector } from 'react-redux';
import { Alert, Box, Button, CircularProgress, Grid, Stack, Typography } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import StatsOverview from '../components/StatsOverview';
import StreakDisplay from '../components/StreakDisplay';
import ActivityCard from '../components/ActivityCard';
import { getActivities, getActivityStats, getErrorMessage } from '../services/api';

export default function Dashboard() {
  const navigate = useNavigate();
  const user = useSelector((state) => state.auth.user);
  const [stats, setStats] = useState(null);
  const [recent, setRecent] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [statsData, activities] = await Promise.all([getActivityStats(), getActivities()]);
      setStats(statsData);
      setRecent(activities.slice(0, 5));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <Box>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        justifyContent="space-between"
        alignItems={{ xs: 'flex-start', sm: 'center' }}
        spacing={2}
        sx={{ mb: 3 }}
      >
        <Box>
          <Typography variant="h4">Welcome back, {user?.name || 'User'} 👋</Typography>
          <Typography color="text.secondary">Here is how your training is going.</Typography>
        </Box>
        <Button variant="contained" size="large" startIcon={<AddIcon />} onClick={() => navigate('/log')}>
          Log Workout
        </Button>
      </Stack>

      {error && (
        <Alert
          severity="error"
          sx={{ mb: 3 }}
          action={
            <Button color="inherit" size="small" onClick={load}>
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
      ) : (
        stats && (
          <Stack spacing={3}>
            <Grid container spacing={2}>
              <Grid item xs={12} lg={8}>
                <StatsOverview stats={stats} />
              </Grid>
              <Grid item xs={12} lg={4}>
                <StreakDisplay streak={stats.current_streak} />
              </Grid>
            </Grid>

            <Box>
              <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.5 }}>
                <Typography variant="h6">Recent activities</Typography>
                {recent.length > 0 && (
                  <Button size="small" onClick={() => navigate('/activities')}>
                    View all
                  </Button>
                )}
              </Stack>
              {recent.length === 0 ? (
                <Alert severity="info" variant="outlined">
                  No workouts logged yet. Log your first one to get personalised coaching.
                </Alert>
              ) : (
                <Grid container spacing={2}>
                  {recent.map((activity) => (
                    <Grid item xs={12} md={6} xl={4} key={activity.id}>
                      <ActivityCard activity={activity} />
                    </Grid>
                  ))}
                </Grid>
              )}
            </Box>
          </Stack>
        )
      )}
    </Box>
  );
}
