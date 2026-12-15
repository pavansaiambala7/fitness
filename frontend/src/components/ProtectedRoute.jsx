import { useEffect } from 'react';
import { useSelector } from 'react-redux';
import { Box, CircularProgress } from '@mui/material';
import keycloak from '../services/keycloak';

export default function ProtectedRoute({ children }) {
  const { initialized, isAuthenticated } = useSelector((state) => state.auth);

  useEffect(() => {
    if (initialized && !isAuthenticated) keycloak.login();
  }, [initialized, isAuthenticated]);

  if (!isAuthenticated) {
    return (
      <Box sx={{ display: 'grid', placeItems: 'center', minHeight: '100vh' }}>
        <CircularProgress />
      </Box>
    );
  }
  return children;
}
