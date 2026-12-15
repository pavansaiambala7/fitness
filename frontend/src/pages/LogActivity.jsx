import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  Grid,
  InputAdornment,
  MenuItem,
  TextField,
  Typography,
} from '@mui/material';
import SendIcon from '@mui/icons-material/Send';
import { getErrorMessage, logActivity } from '../services/api';
import { ACTIVITY_TYPES, ActivityIcon, formatActivityType } from '../utils/activity';

/** Current local time formatted for <input type="datetime-local">. */
function nowLocal() {
  const d = new Date();
  d.setSeconds(0, 0);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export default function LogActivity() {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    type: 'RUNNING',
    duration_minutes: '',
    calories_burned: '',
    start_time: nowLocal(),
    additional_metrics: '',
  });
  const [metricsError, setMetricsError] = useState(null);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (field) => (e) => {
    setForm((f) => ({ ...f, [field]: e.target.value }));
    if (field === 'additional_metrics') setMetricsError(null);
  };

  const parseMetrics = () => {
    const raw = form.additional_metrics.trim();
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
      throw new Error('Additional metrics must be a JSON object, e.g. {"distance_km": 5}');
    }
    return parsed;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    let additionalMetrics;
    try {
      additionalMetrics = parseMetrics();
    } catch (err) {
      setMetricsError(err instanceof SyntaxError ? 'Invalid JSON' : err.message);
      return;
    }

    setSubmitting(true);
    try {
      await logActivity({
        type: form.type,
        duration_minutes: parseInt(form.duration_minutes, 10),
        calories_burned: parseInt(form.calories_burned, 10),
        start_time: new Date(form.start_time).toISOString(),
        additional_metrics: additionalMetrics,
      });
      navigate('/activities');
    } catch (err) {
      setError(getErrorMessage(err));
      setSubmitting(false);
    }
  };

  return (
    <Box sx={{ maxWidth: 720 }}>
      <Typography variant="h4" gutterBottom>
        Log a workout
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 3 }}>
        Your AI coach will analyse it and prepare diet, hydration and training recommendations.
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      <Card component="form" onSubmit={handleSubmit}>
        <CardContent>
          <Grid container spacing={2}>
            <Grid item xs={12}>
              <TextField select required label="Activity type" fullWidth value={form.type} onChange={handleChange('type')}>
                {ACTIVITY_TYPES.map((t) => (
                  <MenuItem key={t} value={t}>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
                      <ActivityIcon type={t} fontSize="small" color="primary" />
                      {formatActivityType(t)}
                    </Box>
                  </MenuItem>
                ))}
              </TextField>
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                required
                label="Duration"
                type="number"
                fullWidth
                value={form.duration_minutes}
                onChange={handleChange('duration_minutes')}
                inputProps={{ min: 1, max: 1440, step: 1 }}
                InputProps={{ endAdornment: <InputAdornment position="end">min</InputAdornment> }}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                required
                label="Calories burned"
                type="number"
                fullWidth
                value={form.calories_burned}
                onChange={handleChange('calories_burned')}
                inputProps={{ min: 1, max: 20000, step: 1 }}
                InputProps={{ endAdornment: <InputAdornment position="end">kcal</InputAdornment> }}
              />
            </Grid>
            <Grid item xs={12}>
              <TextField
                required
                label="Start time"
                type="datetime-local"
                fullWidth
                value={form.start_time}
                onChange={handleChange('start_time')}
                InputLabelProps={{ shrink: true }}
              />
            </Grid>
            <Grid item xs={12}>
              <TextField
                label="Additional metrics (optional JSON)"
                fullWidth
                multiline
                minRows={3}
                placeholder='{"distance_km": 5.2, "avg_heart_rate": 148}'
                value={form.additional_metrics}
                onChange={handleChange('additional_metrics')}
                error={Boolean(metricsError)}
                helperText={metricsError || 'Any extra data such as distance, heart rate or sets/reps.'}
                InputProps={{ sx: { fontFamily: 'monospace' } }}
              />
            </Grid>
            <Grid item xs={12}>
              <Button
                type="submit"
                variant="contained"
                size="large"
                disabled={submitting}
                startIcon={submitting ? <CircularProgress size={18} color="inherit" /> : <SendIcon />}
              >
                Log workout
              </Button>
            </Grid>
          </Grid>
        </CardContent>
      </Card>
    </Box>
  );
}
