import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSelector } from 'react-redux';
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Grid,
  Snackbar,
  Stack,
  Typography,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import ActivityCard from '../components/ActivityCard';
import ActivityFormFields, { activityToForm, formToPayload } from '../components/ActivityFormFields';
import CoachingDialog from '../components/CoachingDialog';
import useActivityCoaching from '../hooks/useActivityCoaching';
import { deleteActivity, getErrorMessage, updateActivity } from '../services/api';
import { formatActivityType, formatDateTime } from '../utils/activity';

function EditActivityDialog({ activity, onClose, onSaved }) {
  const [form, setForm] = useState(() => activityToForm(activity));
  const [fieldErrors, setFieldErrors] = useState({});
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  const handleChange = (field, value) => {
    setForm((f) => ({ ...f, [field]: value }));
    setFieldErrors((e) => ({ ...e, [field]: undefined }));
  };

  const handleSave = async (e) => {
    e.preventDefault();
    const { payload, errors } = formToPayload(form);
    setFieldErrors(errors);
    if (!payload) return;
    setSaving(true);
    setError(null);
    try {
      await updateActivity(activity.id, payload);
      onSaved();
    } catch (err) {
      setError(getErrorMessage(err));
      setSaving(false);
    }
  };

  return (
    <Dialog open onClose={onClose} maxWidth="sm" fullWidth PaperProps={{ component: 'form', onSubmit: handleSave }}>
      <DialogTitle>Edit workout</DialogTitle>
      <DialogContent>
        <DialogContentText sx={{ mb: 2 }}>
          Saving changes regenerates the coaching for this workout and updates your stats.
        </DialogContentText>
        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}
        <ActivityFormFields form={form} errors={fieldErrors} onChange={handleChange} />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={saving}>
          Cancel
        </Button>
        <Button
          type="submit"
          variant="contained"
          disabled={saving}
          startIcon={saving ? <CircularProgress size={16} color="inherit" /> : undefined}
        >
          Save
        </Button>
      </DialogActions>
    </Dialog>
  );
}

export default function Activities() {
  const navigate = useNavigate();
  const userId = useSelector((state) => state.auth.userId);
  const { activities, statuses, loading, error, reload } = useActivityCoaching(userId);
  const [selected, setSelected] = useState(null);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const refresh = useCallback(() => reload(false), [reload]);

  const handleDelete = async () => {
    setBusy(true);
    try {
      await deleteActivity(deleting.id);
      setNotice({ severity: 'success', text: 'Workout deleted' });
      setDeleting(null);
      reload(false);
    } catch (err) {
      setNotice({ severity: 'error', text: getErrorMessage(err) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Box>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 3 }}>
        <Typography variant="h4">Activities</Typography>
        <Button variant="contained" startIcon={<AddIcon />} onClick={() => navigate('/log')}>
          Log Workout
        </Button>
      </Stack>

      {error && (
        <Alert
          severity="error"
          sx={{ mb: 2 }}
          action={
            <Button color="inherit" size="small" onClick={() => reload(true)}>
              Retry
            </Button>
          }
        >
          {error}
        </Alert>
      )}

      {loading ? (
        <Box sx={{ display: 'grid', placeItems: 'center', py: 8 }}>
          <CircularProgress />
        </Box>
      ) : activities.length === 0 ? (
        !error && (
          <Alert severity="info" variant="outlined">
            You haven&apos;t logged any workouts yet.
          </Alert>
        )
      ) : (
        <Grid container spacing={2}>
          {activities.map((activity) => (
            <Grid item xs={12} md={6} xl={4} key={activity.id}>
              <ActivityCard
                activity={activity}
                showStatus
                status={statuses[activity.id]}
                onClick={() => setSelected(activity)}
                onEdit={() => setEditing(activity)}
                onDelete={() => setDeleting(activity)}
              />
            </Grid>
          ))}
        </Grid>
      )}

      <CoachingDialog
        activity={selected}
        status={selected ? statuses[selected.id] : undefined}
        onClose={() => setSelected(null)}
        onChanged={refresh}
      />

      {editing && (
        <EditActivityDialog
          activity={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            setNotice({ severity: 'success', text: 'Workout updated. Your coaching is being regenerated.' });
            reload(false);
          }}
        />
      )}

      <Dialog open={Boolean(deleting)} onClose={() => !busy && setDeleting(null)}>
        <DialogTitle>Delete this workout?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            {deleting &&
              `${formatActivityType(deleting.type)} on ${formatDateTime(deleting.start_time)} and its coaching will be removed. Your stats and streak will be updated. This can't be undone.`}
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeleting(null)} disabled={busy}>
            Cancel
          </Button>
          <Button color="error" variant="contained" onClick={handleDelete} disabled={busy}>
            Delete
          </Button>
        </DialogActions>
      </Dialog>

      <Snackbar
        open={Boolean(notice)}
        autoHideDuration={4000}
        onClose={() => setNotice(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      >
        {notice ? (
          <Alert severity={notice.severity} variant="filled" onClose={() => setNotice(null)}>
            {notice.text}
          </Alert>
        ) : (
          <span />
        )}
      </Snackbar>
    </Box>
  );
}
