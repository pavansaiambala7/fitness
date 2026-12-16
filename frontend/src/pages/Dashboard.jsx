import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSelector } from 'react-redux';
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Grid,
  Stack,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import StatsOverview from '../components/StatsOverview';
import StreakDisplay from '../components/StreakDisplay';
import CalorieGoalCard from '../components/CalorieGoalCard';
import ActivityCard from '../components/ActivityCard';
import CoachingDialog from '../components/CoachingDialog';
import useActivityCoaching from '../hooks/useActivityCoaching';
import { getActivityStats, getErrorMessage } from '../services/api';

const PERIODS = [
  { value: 'week', label: 'This week' },
  { value: 'month', label: 'This month' },
  { value: 'all', label: 'All time' },
];

export default function Dashboard() {
  const navigate = useNavigate();
  const user = useSelector((state) => state.auth.user);
  const userId = useSelector((state) => state.auth.userId);
  const { activities, statuses, loading: activitiesLoading, error: activitiesError, reload } = useActivityCoaching(userId);
  const [period, setPeriod] = useState('week');
  const [stats, setStats] = useState(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [statsError, setStatsError] = useState(null);
  const [selected, setSelected] = useState(null);

  const loadStats = useCallback(async () => {
    setStatsLoading(true);
    setStatsError(null);
    try {
      setStats(await getActivityStats(period));
    } catch (err) {
      setStatsError(getErrorMessage(err));
    } finally {
      setStatsLoading(false);
    }
  }, [period]);

  useEffect(() => {
    loadStats();
  }, [loadStats]);

  const refresh = useCallback(() => reload(false), [reload]);
  const recent = activities.slice(0, 5);
  const error = statsError || activitiesError;
  const loading = (statsLoading && !stats) || activitiesLoading;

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
            <Button
              color="inherit"
              size="small"
              onClick={() => {
                loadStats();
                reload(true);
              }}
            >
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
            <ToggleButtonGroup
              exclusive
              size="small"
              value={period}
              onChange={(_e, value) => value && setPeriod(value)}
              aria-label="Stats period"
            >
              {PERIODS.map((p) => (
                <ToggleButton key={p.value} value={p.value}>
                  {p.label}
                </ToggleButton>
              ))}
            </ToggleButtonGroup>
            <Box>
              <Grid container spacing={2} sx={{ opacity: statsLoading ? 0.6 : 1 }}>
                <Grid item xs={12} lg={8}>
                  <StatsOverview stats={stats} />
                </Grid>
                <Grid item xs={12} sm={6} lg={4}>
                  <Stack spacing={2} sx={{ height: '100%' }}>
                    <StreakDisplay streak={stats.current_streak} />
                    <CalorieGoalCard burned={stats.today_calories_burned} goal={stats.daily_calorie_goal} />
                  </Stack>
                </Grid>
              </Grid>
            </Box>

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
                      <ActivityCard
                        activity={activity}
                        showStatus
                        status={statuses[activity.id]}
                        onClick={() => setSelected(activity)}
                      />
                    </Grid>
                  ))}
                </Grid>
              )}
            </Box>
          </Stack>
        )
      )}

      <CoachingDialog
        activity={selected}
        status={selected ? statuses[selected.id] : undefined}
        onClose={() => setSelected(null)}
        onChanged={refresh}
      />
    </Box>
  );
}
