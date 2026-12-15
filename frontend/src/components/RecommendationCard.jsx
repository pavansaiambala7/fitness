import {
  Alert,
  Box,
  Card,
  CardContent,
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
import { StatusBadge } from './ActivityCard';
import { ActivityIcon, formatActivityType, formatDateTime } from '../utils/activity';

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

export default function RecommendationCard({ recommendation: rec }) {
  return (
    <Card>
      <CardContent>
        <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 2 }}>
          <ActivityIcon type={rec.activity_type} color="primary" />
          <Box sx={{ flexGrow: 1 }}>
            <Typography variant="h6">{formatActivityType(rec.activity_type)}</Typography>
            <Typography variant="caption" color="text.secondary">
              {formatDateTime(rec.created_at)}
            </Typography>
          </Box>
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
          <Alert severity="error" variant="outlined">
            Coaching could not be generated after {rec.attempt_count} attempts.
            {rec.error_message && (
              <Typography variant="caption" component="div" sx={{ mt: 0.5, fontFamily: 'monospace' }}>
                {rec.error_message}
              </Typography>
            )}
          </Alert>
        )}

        {rec.status === 'READY' && (
          <Stack spacing={2.5}>
            {rec.recommendation && <Typography variant="body1">{rec.recommendation}</Typography>}
            <Divider />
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
          </Stack>
        )}
      </CardContent>
    </Card>
  );
}
