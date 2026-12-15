import { useEffect, useState } from 'react';
import { useDispatch } from 'react-redux';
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
  Snackbar,
  TextField,
  Typography,
} from '@mui/material';
import SaveIcon from '@mui/icons-material/Save';
import { getErrorMessage, getProfile, updateProfile } from '../services/api';
import { setProfile } from '../store/authSlice';

const FITNESS_GOALS = [
  { value: 'WEIGHT_LOSS', label: 'Weight loss' },
  { value: 'MUSCLE_GAIN', label: 'Muscle gain' },
  { value: 'ENDURANCE', label: 'Endurance' },
  { value: 'FLEXIBILITY', label: 'Flexibility' },
  { value: 'GENERAL_FITNESS', label: 'General fitness' },
];

const EMPTY_FORM = { age: '', weight_kg: '', height_cm: '', daily_calorie_goal: '', fitness_goal: '' };

const toForm = (p) => ({
  age: p.age ?? '',
  weight_kg: p.weight_kg ?? '',
  height_cm: p.height_cm ?? '',
  daily_calorie_goal: p.daily_calorie_goal ?? '',
  fitness_goal: p.fitness_goal ?? '',
});

const toNumberOrNull = (v, parse) => (v === '' || v === null ? null : parse(v));

export default function Profile() {
  const dispatch = useDispatch();
  const [profile, setLocalProfile] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    getProfile()
      .then((p) => {
        setLocalProfile(p);
        setForm(toForm(p));
        dispatch(setProfile(p));
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, [dispatch]);

  const handleChange = (field) => (e) => setForm((f) => ({ ...f, [field]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const updated = await updateProfile({
        age: toNumberOrNull(form.age, (v) => parseInt(v, 10)),
        weight_kg: toNumberOrNull(form.weight_kg, parseFloat),
        height_cm: toNumberOrNull(form.height_cm, parseFloat),
        daily_calorie_goal: toNumberOrNull(form.daily_calorie_goal, (v) => parseInt(v, 10)),
        fitness_goal: form.fitness_goal || null,
      });
      setLocalProfile(updated);
      setForm(toForm(updated));
      dispatch(setProfile(updated));
      setSaved(true);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <Box sx={{ display: 'grid', placeItems: 'center', py: 8 }}>
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Box sx={{ maxWidth: 720 }}>
      <Typography variant="h4" gutterBottom>
        Profile
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 3 }}>
        Your body metrics personalise protein, carbohydrate and hydration targets in your coaching.
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {profile && (
        <Card sx={{ mb: 2 }}>
          <CardContent>
            <Typography variant="h6">
              {[profile.first_name, profile.last_name].filter(Boolean).join(' ') || 'Your account'}
            </Typography>
            <Typography color="text.secondary">{profile.email || 'No email on file'}</Typography>
          </CardContent>
        </Card>
      )}

      <Card component="form" onSubmit={handleSubmit} noValidate={false}>
        <CardContent>
          <Grid container spacing={2}>
            <Grid item xs={12} sm={6}>
              <TextField
                label="Age"
                type="number"
                fullWidth
                value={form.age}
                onChange={handleChange('age')}
                inputProps={{ min: 10, max: 120, step: 1 }}
                InputProps={{ endAdornment: <InputAdornment position="end">years</InputAdornment> }}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                label="Weight"
                type="number"
                fullWidth
                value={form.weight_kg}
                onChange={handleChange('weight_kg')}
                inputProps={{ min: 0.1, max: 500, step: 0.1 }}
                InputProps={{ endAdornment: <InputAdornment position="end">kg</InputAdornment> }}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                label="Height"
                type="number"
                fullWidth
                value={form.height_cm}
                onChange={handleChange('height_cm')}
                inputProps={{ min: 1, max: 300, step: 0.1 }}
                InputProps={{ endAdornment: <InputAdornment position="end">cm</InputAdornment> }}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                label="Daily calorie goal"
                type="number"
                fullWidth
                value={form.daily_calorie_goal}
                onChange={handleChange('daily_calorie_goal')}
                inputProps={{ min: 1, step: 1 }}
                InputProps={{ endAdornment: <InputAdornment position="end">kcal</InputAdornment> }}
              />
            </Grid>
            <Grid item xs={12}>
              <TextField
                select
                label="Fitness goal"
                fullWidth
                value={form.fitness_goal}
                onChange={handleChange('fitness_goal')}
              >
                <MenuItem value="">
                  <em>Not set</em>
                </MenuItem>
                {FITNESS_GOALS.map((g) => (
                  <MenuItem key={g.value} value={g.value}>
                    {g.label}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>
            <Grid item xs={12}>
              <Button
                type="submit"
                variant="contained"
                size="large"
                startIcon={saving ? <CircularProgress size={18} color="inherit" /> : <SaveIcon />}
                disabled={saving}
              >
                Save profile
              </Button>
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      <Snackbar
        open={saved}
        autoHideDuration={3000}
        onClose={() => setSaved(false)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      >
        <Alert severity="success" variant="filled" onClose={() => setSaved(false)}>
          Profile saved
        </Alert>
      </Snackbar>
    </Box>
  );
}
