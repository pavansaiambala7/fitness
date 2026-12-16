import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Alert, Box, Button, Card, CardContent, CircularProgress, Stack, Typography } from '@mui/material';
import SendIcon from '@mui/icons-material/Send';
import { getErrorMessage, logActivity } from '../services/api';
import ActivityFormFields, { emptyActivityForm, formToPayload } from '../components/ActivityFormFields';

// The draft survives the login redirect when the session expires mid-form.
const DRAFT_KEY = 'fitness_log_draft';

function loadDraft() {
  try {
    const draft = JSON.parse(sessionStorage.getItem(DRAFT_KEY));
    if (draft && typeof draft === 'object') return { ...emptyActivityForm(), ...draft };
  } catch {
    // ignore a corrupt draft
  }
  return null;
}

const isBlank = (form) => !form.duration_minutes && !form.calories_burned && !form.additional_metrics.trim();

export default function LogActivity() {
  const navigate = useNavigate();
  const [restored] = useState(loadDraft);
  const [form, setForm] = useState(() => restored || emptyActivityForm());
  const [fieldErrors, setFieldErrors] = useState({});
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (isBlank(form)) sessionStorage.removeItem(DRAFT_KEY);
    else sessionStorage.setItem(DRAFT_KEY, JSON.stringify(form));
  }, [form]);

  const handleChange = (field, value) => {
    setForm((f) => ({ ...f, [field]: value }));
    setFieldErrors((e) => ({ ...e, [field]: undefined }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    const { payload, errors } = formToPayload(form);
    setFieldErrors(errors);
    if (!payload) return;

    setSubmitting(true);
    try {
      await logActivity(payload);
      sessionStorage.removeItem(DRAFT_KEY);
      navigate('/activities');
    } catch (err) {
      setError(getErrorMessage(err));
      setSubmitting(false);
    }
  };

  const discardDraft = () => {
    sessionStorage.removeItem(DRAFT_KEY);
    setForm(emptyActivityForm());
    setFieldErrors({});
  };

  return (
    <Box sx={{ maxWidth: 720 }}>
      <Typography variant="h4" gutterBottom>
        Log a workout
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 3 }}>
        Your AI coach will analyse it and prepare diet, hydration and training recommendations.
      </Typography>

      {restored && !isBlank(restored) && (
        <Alert severity="info" sx={{ mb: 2 }}>
          We restored the workout you were entering before.
        </Alert>
      )}

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      <Card component="form" onSubmit={handleSubmit}>
        <CardContent>
          <ActivityFormFields form={form} errors={fieldErrors} onChange={handleChange} />
          <Stack direction="row" spacing={2} sx={{ mt: 2 }}>
            <Button
              type="submit"
              variant="contained"
              size="large"
              disabled={submitting}
              startIcon={submitting ? <CircularProgress size={18} color="inherit" /> : <SendIcon />}
            >
              Log workout
            </Button>
            {!isBlank(form) && (
              <Button color="inherit" onClick={discardDraft} disabled={submitting}>
                Clear
              </Button>
            )}
          </Stack>
        </CardContent>
      </Card>
    </Box>
  );
}
