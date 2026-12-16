import { useEffect } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useDispatch, useSelector } from 'react-redux';
import { Alert, Box, Button, CircularProgress, Typography } from '@mui/material';
import keycloak, { initKeycloak } from './services/keycloak';
import { getErrorMessage, getProfile } from './services/api';
import { authFailed, loginSuccess, persistUserId, profileFailed, setProfile, tokenRefreshed } from './store/authSlice';
import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';
import Dashboard from './pages/Dashboard';
import Profile from './pages/Profile';
import Activities from './pages/Activities';
import LogActivity from './pages/LogActivity';
import Recommendations from './pages/Recommendations';
import KnowledgeBase from './pages/KnowledgeBase';

function userFromToken(parsed) {
  return {
    name: parsed.name || parsed.preferred_username || 'User',
    email: parsed.email || null,
    username: parsed.preferred_username || null,
  };
}

export default function App() {
  const dispatch = useDispatch();
  const { initialized, error } = useSelector((state) => state.auth);

  useEffect(() => {
    let cancelled = false;

    initKeycloak()
      .then(async (authenticated) => {
        if (cancelled) return;
        if (!authenticated) {
          keycloak.login();
          return;
        }
        // Identity always comes from the token's subject claim — never hard-coded.
        const userId = keycloak.tokenParsed.sub;
        persistUserId(userId);
        dispatch(loginSuccess({ token: keycloak.token, userId, user: userFromToken(keycloak.tokenParsed) }));

        keycloak.onTokenExpired = () => {
          keycloak
            .updateToken(30)
            .then(() => dispatch(tokenRefreshed(keycloak.token)))
            .catch(() => keycloak.login());
        };

        // Auto-creates the backend profile from JWT claims on first login.
        try {
          dispatch(setProfile(await getProfile()));
        } catch (err) {
          // Shown as a banner by Layout, so the user isn't left guessing.
          console.error('Failed to load profile:', getErrorMessage(err));
          dispatch(profileFailed(getErrorMessage(err)));
        }
      })
      .catch((err) => {
        if (!cancelled) dispatch(authFailed(err?.message || 'Could not reach the identity provider'));
      });

    return () => {
      cancelled = true;
    };
  }, [dispatch]);

  if (error) {
    return (
      <Box sx={{ display: 'grid', placeItems: 'center', minHeight: '100vh', p: 2 }}>
        <Alert
          severity="error"
          action={
            <Button color="inherit" onClick={() => window.location.reload()}>
              Retry
            </Button>
          }
        >
          Login failed: {error}
        </Alert>
      </Box>
    );
  }

  if (!initialized) {
    return (
      <Box sx={{ display: 'grid', placeItems: 'center', minHeight: '100vh', textAlign: 'center' }}>
        <Box>
          <CircularProgress />
          <Typography color="text.secondary" sx={{ mt: 2 }}>
            Signing you in…
          </Typography>
        </Box>
      </Box>
    );
  }

  return (
    <Routes>
      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="profile" element={<Profile />} />
        <Route path="log" element={<LogActivity />} />
        <Route path="activities" element={<Activities />} />
        <Route path="recommendations" element={<Recommendations />} />
        <Route path="knowledge" element={<KnowledgeBase />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
