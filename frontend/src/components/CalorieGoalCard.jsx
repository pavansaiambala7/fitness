import { useNavigate } from 'react-router-dom';
import { Box, Button, Card, CardContent, LinearProgress, Typography } from '@mui/material';
import FlagIcon from '@mui/icons-material/Flag';
import { formatNumber } from '../utils/activity';

/** Today's calories burned against the profile's daily calorie goal. */
export default function CalorieGoalCard({ burned, goal }) {
  const navigate = useNavigate();
  const pct = goal ? Math.round((100 * burned) / goal) : 0;
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, color: 'secondary.main', mb: 1 }}>
          <FlagIcon />
          <Typography variant="body2" color="text.secondary">
            Today&apos;s calorie goal
          </Typography>
        </Box>
        {goal ? (
          <>
            <Typography variant="h5">
              {formatNumber(burned)} / {formatNumber(goal)} kcal
            </Typography>
            <LinearProgress
              variant="determinate"
              value={Math.min(pct, 100)}
              color={pct >= 100 ? 'success' : 'secondary'}
              sx={{ my: 1, height: 8, borderRadius: 4 }}
            />
            <Typography variant="caption" color="text.secondary">
              {pct >= 100 ? 'Goal reached. Nice work!' : `${pct}% of your daily goal burned`}
            </Typography>
          </>
        ) : (
          <>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
              Set a daily calorie goal to track today&apos;s progress against it.
            </Typography>
            <Button size="small" onClick={() => navigate('/profile')}>
              Set a goal
            </Button>
          </>
        )}
      </CardContent>
    </Card>
  );
}
