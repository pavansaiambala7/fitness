import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Divider,
  Grid,
  LinearProgress,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Stack,
  Typography,
} from '@mui/material';
import RestaurantIcon from '@mui/icons-material/Restaurant';
import WaterDropIcon from '@mui/icons-material/WaterDrop';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import LightbulbIcon from '@mui/icons-material/Lightbulb';
import HealthAndSafetyIcon from '@mui/icons-material/HealthAndSafety';
import EggIcon from '@mui/icons-material/Egg';
import FiberManualRecordIcon from '@mui/icons-material/FiberManualRecord';
import RefreshIcon from '@mui/icons-material/Refresh';
import { StatusBadge } from './ActivityCard';
import { ActivityIcon, formatActivityType, formatDateTime, formatNumber } from '../utils/activity';

function TextSection({ icon, title, text, color }) {
  if (!text) return null;
  return (
    <Box>
      <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 0.75 }}>
        <Box sx={{ color, display: 'flex' }}>{icon}</Box>
        <Typography variant="subtitle2" fontWeight={700}>
          {title}
        </Typography>
      </Stack>
      <Typography variant="body2" color="text.secondary" sx={{ whiteSpace: 'pre-line' }}>
        {text}
      </Typography>
    </Box>
  );
}

function ListSection({ icon, title, items, color }) {
  if (!items || items.length === 0) return null;
  return (
    <Box>
      <Stack direction="row" spacing={1} alignItems="center">
        <Box sx={{ color, display: 'flex' }}>{icon}</Box>
        <Typography variant="subtitle2" fontWeight={700}>
          {title}
        </Typography>
      </Stack>
      <List dense disablePadding>
        {items.map((item, i) => (
          <ListItem key={i} disableGutters sx={{ alignItems: 'flex-start' }}>
            <ListItemIcon sx={{ minWidth: 20, mt: 1 }}>
              <FiberManualRecordIcon sx={{ fontSize: 8, color }} />
            </ListItemIcon>
            <ListItemText primary={item} primaryTypographyProps={{ variant: 'body2', color: 'text.secondary' }} />
          </ListItem>
        ))}
      </List>
    </Box>
  );
}

function WorkoutDetails({ rec }) {
  const parts = [];
  if (rec.activity_start_time) parts.push(formatDateTime(rec.activity_start_time));
  if (rec.activity_duration_minutes != null) parts.push(`${rec.activity_duration_minutes} min`);
  if (rec.activity_calories_burned != null) parts.push(`${formatNumber(rec.activity_calories_burned)} kcal`);
  return (
    <>
      {parts.length > 0 && (
        <Typography variant="body2" color="text.secondary">
          Workout: {parts.join(' · ')}
        </Typography>
      )}
      <Typography variant="caption" color="text.secondary" component="div">
        Coaching updated {formatDateTime(rec.updated_at || rec.created_at)}
      </Typography>
    </>
  );
}

/**
 * @param {object} props
 * @param {object} props.recommendation  RecommendationResponse
 * @param {Function} [props.onRegenerate]  retry failed coaching / regenerate advice
 * @param {boolean} [props.regenerating]
 */
export default function RecommendationCard({ recommendation: rec, onRegenerate, regenerating = false }) {
  const isFallback = rec.status === 'READY' && rec.advice_source === 'fallback';
  const regenerateButton = (label, props = {}) =>
    onRegenerate && (
      <Button
        size="small"
        color="inherit"
        startIcon={regenerating ? <CircularProgress size={14} color="inherit" /> : <RefreshIcon />}
        disabled={regenerating}
        onClick={onRegenerate}
        {...props}
      >
        {label}
      </Button>
    );

  return (
    <Card>
      <CardContent>
        <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 2 }}>
          <ActivityIcon type={rec.activity_type} color="primary" />
          <Box sx={{ flexGrow: 1 }}>
            <Typography variant="h6">{formatActivityType(rec.activity_type)}</Typography>
            <WorkoutDetails rec={rec} />
          </Box>
          {isFallback && <Chip size="small" variant="outlined" label="General advice" />}
          <StatusBadge status={rec.status} />
        </Stack>

        {rec.status === 'PENDING' && (
          <Box>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
              Your coach is analysing this workout…
              {rec.attempt_count > 0 && ` (retry ${rec.attempt_count})`}
            </Typography>
            <LinearProgress />
          </Box>
        )}

        {rec.status === 'FAILED' && (
          <Alert severity="error" variant="outlined" action={regenerateButton('Retry')}>
            Coaching could not be generated
            {rec.attempt_count > 0 ? ` after ${rec.attempt_count} attempts.` : '.'}
            {rec.error_message && (
              <Typography variant="caption" component="div" sx={{ mt: 0.5, fontFamily: 'monospace' }}>
                {rec.error_message}
              </Typography>
            )}
          </Alert>
        )}

        {rec.status === 'READY' && (
          <Stack spacing={2.5}>
            {isFallback && (
              <Alert severity="info" variant="outlined" action={regenerateButton('Try again')}>
                The AI coach was unavailable, so this is general advice based only on your workout numbers. It
                isn&apos;t personalised.
              </Alert>
            )}
            {rec.recommendation && <Typography variant="body1">{rec.recommendation}</Typography>}
            <Divider />
            {/* Box wrapper: Stack resets child margins, which breaks Grid's negative margin and overflows the card. */}
            <Box>
              <Grid container spacing={2.5}>
                <Grid item xs={12} md={6}>
                  <TextSection icon={<RestaurantIcon />} title="Diet guidance" text={rec.diet_guidance} color="#ff9800" />
                </Grid>
                <Grid item xs={12} md={6}>
                  <TextSection icon={<WaterDropIcon />} title="Hydration plan" text={rec.hydration_plan} color="#29b6f6" />
                </Grid>
                <Grid item xs={12} md={6}>
                  <ListSection icon={<TrendingUpIcon />} title="Improvements" items={rec.improvements} color="#4caf50" />
                </Grid>
                <Grid item xs={12} md={6}>
                  <ListSection icon={<LightbulbIcon />} title="Suggestions" items={rec.suggestions} color="#ffd54f" />
                </Grid>
                <Grid item xs={12} md={6}>
                  <ListSection icon={<HealthAndSafetyIcon />} title="Safety tips" items={rec.safety_tips} color="#ef5350" />
                </Grid>
                <Grid item xs={12} md={6}>
                  <ListSection icon={<EggIcon />} title="Nutrition tips" items={rec.nutrition_tips} color="#ffb74d" />
                </Grid>
              </Grid>
            </Box>
            {!isFallback && onRegenerate && (
              <Box sx={{ textAlign: 'right' }}>{regenerateButton('Regenerate advice', { color: 'primary' })}</Box>
            )}
          </Stack>
        )}
      </CardContent>
    </Card>
  );
}
