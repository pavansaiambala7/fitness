import { Avatar, Box, Card, CardActionArea, CardContent, Chip, CircularProgress, Stack, Typography } from '@mui/material';
import AccessTimeIcon from '@mui/icons-material/AccessTime';
import LocalFireDepartmentIcon from '@mui/icons-material/LocalFireDepartment';
import { ActivityIcon, formatActivityType, formatDateTime, formatNumber } from '../utils/activity';

const STATUS_PROPS = {
  PENDING: { label: 'Coaching pending', color: 'warning' },
  READY: { label: 'Coaching ready', color: 'success' },
  FAILED: { label: 'Coaching failed', color: 'error' },
};

export function StatusBadge({ status }) {
  const props = STATUS_PROPS[status] || STATUS_PROPS.PENDING;
  return (
    <Chip
      size="small"
      variant="outlined"
      color={props.color}
      label={props.label}
      icon={status === 'PENDING' || !status ? <CircularProgress size={12} color="inherit" /> : undefined}
    />
  );
}

/**
 * @param {object} props
 * @param {object} props.activity  ActivityResponse
 * @param {string} [props.status]  recommendation status; omit to hide the badge
 * @param {boolean} [props.showStatus]
 * @param {Function} [props.onClick]
 */
export default function ActivityCard({ activity, status, showStatus = false, onClick }) {
  const content = (
    <CardContent>
      <Stack direction="row" spacing={2} alignItems="center">
        <Avatar sx={{ bgcolor: 'rgba(76,175,80,0.15)', color: 'primary.main', width: 48, height: 48 }}>
          <ActivityIcon type={activity.type} />
        </Avatar>
        <Box sx={{ flexGrow: 1, minWidth: 0 }}>
          <Typography variant="subtitle1" fontWeight={700} noWrap>
            {formatActivityType(activity.type)}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {formatDateTime(activity.start_time)}
          </Typography>
        </Box>
        {showStatus && <StatusBadge status={status} />}
      </Stack>
      <Stack direction="row" spacing={3} sx={{ mt: 2 }}>
        <Stack direction="row" spacing={0.75} alignItems="center">
          <AccessTimeIcon fontSize="small" color="primary" />
          <Typography variant="body2">{activity.duration_minutes} min</Typography>
        </Stack>
        <Stack direction="row" spacing={0.75} alignItems="center">
          <LocalFireDepartmentIcon fontSize="small" color="secondary" />
          <Typography variant="body2">{formatNumber(activity.calories_burned)} kcal</Typography>
        </Stack>
      </Stack>
    </CardContent>
  );

  return <Card>{onClick ? <CardActionArea onClick={onClick}>{content}</CardActionArea> : content}</Card>;
}
