import axios from 'axios';
import keycloak from './keycloak';

const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
  headers: { 'Content-Type': 'application/json' },
});

// Attach a fresh Bearer token to every request. Identity is never sent any other way.
api.interceptors.request.use(async (config) => {
  if (keycloak.authenticated) {
    try {
      await keycloak.updateToken(30);
    } catch {
      keycloak.login();
      throw new Error('Your session has expired. Redirecting to login…');
    }
    config.headers.Authorization = `Bearer ${keycloak.token}`;
  }
  return config;
});

// No mock data and no swallowed errors: every failure propagates to the caller.

export const getProfile = () => api.get('/users/me').then((r) => r.data);
export const updateProfile = (data) => api.put('/users/profile', data).then((r) => r.data);

/** The browser's IANA time zone, so streaks and periods use the user's own days. */
export const userTimeZone = () => {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  } catch {
    return 'UTC';
  }
};

export const getActivities = () => api.get('/activities').then((r) => r.data);
export const getActivityStats = (period = 'all') =>
  api.get('/activities/stats', { params: { period, tz: userTimeZone() } }).then((r) => r.data);
export const logActivity = (data) => api.post('/activities', data).then((r) => r.data);
export const updateActivity = (activityId, data) =>
  api.put(`/activities/${encodeURIComponent(activityId)}`, data).then((r) => r.data);
export const deleteActivity = (activityId) => api.delete(`/activities/${encodeURIComponent(activityId)}`);

export const getRecommendations = (userId) =>
  api.get(`/recommendations/user/${encodeURIComponent(userId)}`).then((r) => r.data);
export const getRecommendationByActivity = (activityId) =>
  api.get(`/recommendations/activity/${encodeURIComponent(activityId)}`).then((r) => r.data);

export const regenerateRecommendation = (activityId) =>
  api.post(`/recommendations/activity/${encodeURIComponent(activityId)}/regenerate`).then((r) => r.data);

export const queryKnowledge = (query, maxResults = 5, minScore = 0.5) =>
  api
    .post('/recommendations/rag/query', { query, max_results: maxResults, min_score: minScore })
    .then((r) => r.data);
export const getKnowledgeStats = () => api.get('/recommendations/rag/stats').then((r) => r.data);

/** Turn an axios/FastAPI error into a readable message. */
export function getErrorMessage(error) {
  const detail = error?.response?.data?.detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => `${(d.loc || []).slice(1).join('.') || 'request'}: ${d.msg}`).join('; ');
  }
  if (typeof detail === 'string') return detail;
  if (error?.code === 'ECONNABORTED') return 'The request timed out. Please try again.';
  if (error?.response) return `Request failed with status ${error.response.status}`;
  return error?.message || 'Unexpected error';
}

export default api;
