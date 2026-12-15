import { Box, Card, CardContent, Typography } from '@mui/material';

function streakMessage(days) {
  if (days === 0) return 'Log a workout today to start a new streak.';
  if (days === 1) return 'Great start — come back tomorrow to keep it going!';
  if (days < 7) return 'You are building momentum. Keep it up!';
  if (days < 30) return 'Impressive consistency. Remember to schedule recovery.';
  return 'Unstoppable! Make sure easy days are part of the streak.';
}

export default function StreakDisplay({ streak }) {
  const active = streak > 0;
  return (
    <Card
      sx={{
        height: '100%',
        background: active ? 'linear-gradient(135deg, rgba(255,152,0,0.18), rgba(30,30,30,1) 70%)' : undefined,
      }}
    >
      <CardContent sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
        <Box
          component="span"
          role="img"
          aria-label="fire"
          sx={{ fontSize: 48, lineHeight: 1, filter: active ? 'none' : 'grayscale(1) opacity(0.4)' }}
        >
          🔥
        </Box>
        <Box>
          <Typography variant="h4" color={active ? 'secondary.main' : 'text.secondary'}>
            {streak} {streak === 1 ? 'day' : 'days'}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Current streak · {streakMessage(streak)}
          </Typography>
        </Box>
      </CardContent>
    </Card>
  );
}
