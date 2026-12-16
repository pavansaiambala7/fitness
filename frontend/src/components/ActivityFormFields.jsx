import { Box, Grid, InputAdornment, MenuItem, TextField } from '@mui/material';
import { ACTIVITY_TYPES, ActivityIcon, formatActivityType } from '../utils/activity';

// Keep in step with the backend (FITNESS_MAX_CALORIES_PER_MINUTE).
export const MAX_CALORIES_PER_MINUTE = 25;

/** A Date formatted for <input type="datetime-local"> in local time. */
export function toLocalInput(date = new Date()) {
  const d = new Date(date);
  d.setSeconds(0, 0);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export const emptyActivityForm = () => ({
  type: 'RUNNING',
  duration_minutes: '',
  calories_burned: '',
  start_time: toLocalInput(),
  additional_metrics: '',
});

export const activityToForm = (a) => ({
  type: a.type,
  duration_minutes: String(a.duration_minutes),
  calories_burned: String(a.calories_burned),
  start_time: toLocalInput(a.start_time),
  additional_metrics: a.additional_metrics ? JSON.stringify(a.additional_metrics, null, 2) : '',
});

/**
 * Validate the form and build the API payload.
 * @returns {{ payload?: object, errors: Record<string, string> }}
 */
export function formToPayload(form) {
  const errors = {};
  const duration = parseInt(form.duration_minutes, 10);
  const calories = parseInt(form.calories_burned, 10);
  const start = new Date(form.start_time);

  if (Number.isNaN(start.getTime())) {
    errors.start_time = 'Enter a valid start time';
  } else if (start.getTime() > Date.now() + 60 * 1000) {
    errors.start_time = "Start time can't be in the future";
  }
  if (duration > 0 && calories > duration * MAX_CALORIES_PER_MINUTE) {
    errors.calories_burned = `That's over ${MAX_CALORIES_PER_MINUTE} kcal/min for ${duration} min. Check the calories and duration.`;
  }

  let additionalMetrics = null;
  const raw = (form.additional_metrics || '').trim();
  if (raw) {
    try {
      additionalMetrics = JSON.parse(raw);
      if (additionalMetrics === null || typeof additionalMetrics !== 'object' || Array.isArray(additionalMetrics)) {
        errors.additional_metrics = 'Additional metrics must be a JSON object, e.g. {"distance_km": 5}';
      }
    } catch {
      errors.additional_metrics = 'Invalid JSON';
    }
  }

  if (Object.keys(errors).length) return { errors };
  return {
    errors,
    payload: {
      type: form.type,
      duration_minutes: duration,
      calories_burned: calories,
      start_time: start.toISOString(),
      additional_metrics: additionalMetrics,
    },
  };
}

/** The workout fields, shared by the log form and the edit dialog. */
export default function ActivityFormFields({ form, errors = {}, onChange }) {
  const handle = (field) => (e) => onChange(field, e.target.value);
  return (
    <Grid container spacing={2}>
      <Grid item xs={12}>
        <TextField select required label="Activity type" fullWidth value={form.type} onChange={handle('type')}>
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
          onChange={handle('duration_minutes')}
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
          onChange={handle('calories_burned')}
          error={Boolean(errors.calories_burned)}
          helperText={errors.calories_burned}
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
          onChange={handle('start_time')}
          error={Boolean(errors.start_time)}
          helperText={errors.start_time}
          inputProps={{ max: toLocalInput() }}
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
          onChange={handle('additional_metrics')}
          error={Boolean(errors.additional_metrics)}
          helperText={errors.additional_metrics || 'Any extra data such as distance, heart rate or sets/reps.'}
          InputProps={{ sx: { fontFamily: 'monospace' } }}
        />
      </Grid>
    </Grid>
  );
}
