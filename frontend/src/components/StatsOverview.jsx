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

export default function StatsOverview({ stats }) {
  return (
    <Grid container spacing={2}>
      <Grid item xs={6} md={3}>
        <StatTile
          icon={<FitnessCenterIcon />}
          label="Total workouts"
          value={formatNumber(stats.total_activities)}
          caption={stats.most_common_type ? `Mostly ${formatActivityType(stats.most_common_type)}` : undefined}
          color="primary.main"
        />
      </Grid>
      <Grid item xs={6} md={3}>
        <StatTile
          icon={<LocalFireDepartmentIcon />}
          label="Total calories"
          value={formatNumber(stats.total_calories_burned)}
          caption="kcal burned"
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
          caption="minutes"
          color="#ab47bc"
        />
      </Grid>
    </Grid>
  );
}
