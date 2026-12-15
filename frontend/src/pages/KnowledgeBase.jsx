import { useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Grid,
  InputAdornment,
  LinearProgress,
  Slider,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import SearchIcon from '@mui/icons-material/Search';
import FitnessCenterIcon from '@mui/icons-material/FitnessCenter';
import RestaurantIcon from '@mui/icons-material/Restaurant';
import { getErrorMessage, getKnowledgeStats, queryKnowledge } from '../services/api';

const EXAMPLES = ['How much protein do I need?', 'Electrolytes during long runs', 'How to avoid overtraining'];

function ResultCard({ result }) {
  const isDiet = result.category === 'diet';
  const scorePct = Math.round((result.score ?? 0) * 100);
  return (
    <Card>
      <CardContent>
        <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap sx={{ mb: 1.5 }}>
          <Chip
            size="small"
            icon={isDiet ? <RestaurantIcon /> : <FitnessCenterIcon />}
            label={isDiet ? 'Diet' : 'Workout'}
            color={isDiet ? 'secondary' : 'primary'}
            variant="outlined"
          />
          <Typography variant="body2" color="text.secondary">
            {result.source}
            {result.section && ` · ${result.section}`}
          </Typography>
        </Stack>
        <Typography variant="body2" sx={{ whiteSpace: 'pre-line' }}>
          {result.content}
        </Typography>
        <Box sx={{ mt: 2 }}>
          <Stack direction="row" justifyContent="space-between">
            <Typography variant="caption" color="text.secondary">
              Relevance
            </Typography>
            <Typography variant="caption" fontWeight={700}>
              {scorePct}%
            </Typography>
          </Stack>
          <LinearProgress variant="determinate" value={Math.max(0, Math.min(100, scorePct))} sx={{ mt: 0.5 }} />
        </Box>
      </CardContent>
    </Card>
  );
}

export default function KnowledgeBase() {
  const [stats, setStats] = useState(null);
  const [statsError, setStatsError] = useState(null);
  const [query, setQuery] = useState('');
  const [minScore, setMinScore] = useState(0.3);
  const [results, setResults] = useState(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    getKnowledgeStats()
      .then(setStats)
      .catch((err) => setStatsError(getErrorMessage(err)));
  }, []);

  const search = async (text) => {
    const q = (text ?? query).trim();
    if (!q) return;
    setQuery(q);
    setSearching(true);
    setError(null);
    try {
      const data = await queryKnowledge(q, 8, minScore);
      setResults(data.results);
    } catch (err) {
      setError(getErrorMessage(err));
      setResults(null);
    } finally {
      setSearching(false);
    }
  };

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Knowledge Base
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 3 }}>
        Semantic search across the training and nutrition guides your coach uses.
      </Typography>

      {statsError && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {statsError}
        </Alert>
      )}
      {stats && (
        <Grid container spacing={2} sx={{ mb: 3 }}>
          <Grid item xs={12} sm={4}>
            <Card sx={{ height: '100%' }}>
              <CardContent>
                <Typography variant="body2" color="text.secondary">
                  Indexed passages
                </Typography>
                <Typography variant="h4">{stats.total_chunks}</Typography>
              </CardContent>
            </Card>
          </Grid>
          <Grid item xs={12} sm={8}>
            <Card sx={{ height: '100%' }}>
              <CardContent>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  By category
                </Typography>
                <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mb: 1 }}>
                  {Object.entries(stats.by_category).map(([cat, n]) => (
                    <Chip key={cat} label={`${cat}: ${n}`} color={cat === 'diet' ? 'secondary' : 'primary'} />
                  ))}
                </Stack>
                <Typography variant="caption" color="text.secondary">
                  {Object.keys(stats.by_source).length} source documents
                </Typography>
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      )}

      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Box
            component="form"
            onSubmit={(e) => {
              e.preventDefault();
              search();
            }}
            sx={{ display: 'flex', gap: 1.5, flexDirection: { xs: 'column', sm: 'row' } }}
          >
            <TextField
              fullWidth
              placeholder="Ask anything about training, recovery or nutrition…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              inputProps={{ maxLength: 1000 }}
              InputProps={{
                startAdornment: (
                  <InputAdornment position="start">
                    <SearchIcon />
                  </InputAdornment>
                ),
              }}
            />
            <Button type="submit" variant="contained" disabled={searching || !query.trim()} sx={{ minWidth: 120 }}>
              {searching ? <CircularProgress size={22} color="inherit" /> : 'Search'}
            </Button>
          </Box>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ sm: 'center' }} sx={{ mt: 2 }}>
            <Typography variant="body2" color="text.secondary" sx={{ minWidth: 150 }}>
              Minimum relevance: {Math.round(minScore * 100)}%
            </Typography>
            <Slider
              value={minScore}
              min={0}
              max={0.9}
              step={0.05}
              onChange={(_, v) => setMinScore(v)}
              sx={{ maxWidth: 300 }}
              aria-label="Minimum relevance"
            />
          </Stack>
          <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mt: 1 }}>
            {EXAMPLES.map((ex) => (
              <Chip key={ex} label={ex} variant="outlined" onClick={() => search(ex)} />
            ))}
          </Stack>
        </CardContent>
      </Card>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {results &&
        (results.length === 0 ? (
          <Alert severity="info" variant="outlined">
            No passages matched above the minimum relevance. Try rephrasing or lowering the threshold.
          </Alert>
        ) : (
          <Stack spacing={2}>
            {results.map((r) => (
              <ResultCard key={r.id} result={r} />
            ))}
          </Stack>
        ))}
    </Box>
  );
}
