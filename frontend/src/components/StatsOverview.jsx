import { Box, Card, CardContent, Grid, Typography } from '@mui/material';
import FitnessCenterIcon from '@mui/icons-material/FitnessCenter';
import LocalFireDepartmentIcon from '@mui/icons-material/LocalFireDepartment';
import SpeedIcon from '@mui/icons-material/Speed';
import TimerIcon from '@mui/icons-material/Timer';
import { formatActivityType, formatNumber } from '../utils/activity';

function StatTile({ icon, label, value, caption, color }) {
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, color, mb: 1 }}>
          {icon}
          <Typography variant="body2" color="text.secondary">
            {label}
          </Typography>
        </Box>
        <Typography variant="h4">{value}</Typography>
        {caption && (
          <Typography variant="caption" color="text.secondary">
            {caption}
          </Typography>
        )}
      </CardContent>
    </Card>
  );
}

const PERIOD_NAMES = { week: 'last week', month: 'last month' };

/** "+3 vs last week" style comparison, or the fallback caption for all-time stats. */
function compare(stats, key, unit, fallback) {
  const previous = stats.previous_period;
  if (!previous) return fallback;
  const diff = stats[key] - previous[key];
  const sign = diff > 0 ? '+' : diff < 0 ? '−' : '±';
  return `${sign}${formatNumber(Math.abs(diff))}${unit} vs ${PERIOD_NAMES[stats.period] || 'previous'}`;
}

export default function StatsOverview({ stats }) {
  return (
    <Grid container spacing={2}>
      <Grid item xs={6} md={3}>
        <StatTile
          icon={<FitnessCenterIcon />}
          label="Total workouts"
          value={formatNumber(stats.total_activities)}
          caption={compare(
            stats,
            'total_activities',
            '',
            stats.most_common_type ? `Mostly ${formatActivityType(stats.most_common_type)}` : undefined,
          )}
          color="primary.main"
        />
      </Grid>
      <Grid item xs={6} md={3}>
        <StatTile
          icon={<LocalFireDepartmentIcon />}
          label="Total calories"
          value={formatNumber(stats.total_calories_burned)}
          caption={compare(stats, 'total_calories_burned', ' kcal', 'kcal burned')}
          color="secondary.main"
        />
      </Grid>
      <Grid item xs={6} md={3}>
        <StatTile
          icon={<SpeedIcon />}
          label="Avg per workout"
          value={formatNumber(Math.round(stats.avg_calories_per_activity))}
          caption="kcal"
          color="#29b6f6"
        />
      </Grid>
      <Grid item xs={6} md={3}>
        <StatTile
          icon={<TimerIcon />}
          label="Time trained"
          value={formatNumber(stats.total_duration_minutes)}
          caption={compare(stats, 'total_duration_minutes', ' min', 'minutes')}
          color="#ab47bc"
        />
      </Grid>
    </Grid>
  );
}
