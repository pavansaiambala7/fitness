import { createSlice } from '@reduxjs/toolkit';

const USER_ID_KEY = 'fitness_user_id';

// The access token is kept in memory only. The cached user id is a UI convenience;
// the backend never trusts it and derives identity from the token's `sub` claim.
const initialState = {
  initialized: false,
  isAuthenticated: false,
  token: null,
  userId: localStorage.getItem(USER_ID_KEY) || null,
  user: null, // { name, email, username } from the token
  profile: null, // backend /api/users/me response
  profileError: null, // why the profile could not be loaded at startup
  error: null,
};

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    loginSuccess(state, action) {
      const { token, userId, user } = action.payload;
      state.initialized = true;
      state.isAuthenticated = true;
      state.token = token;
      state.userId = userId;
      state.user = user;
      state.error = null;
    },
    tokenRefreshed(state, action) {
      state.token = action.payload;
    },
    setProfile(state, action) {
      state.profile = action.payload;
      state.profileError = null;
    },
    profileFailed(state, action) {
      state.profileError = action.payload || 'Could not load your profile';
    },
    authFailed(state, action) {
      state.initialized = true;
      state.isAuthenticated = false;
      state.token = null;
      state.error = action.payload || 'Authentication failed';
    },
    logout(state) {
      state.isAuthenticated = false;
      state.token = null;
      state.userId = null;
      state.user = null;
      state.profile = null;
    },
  },
});

export const persistUserId = (userId) => {
  if (userId) localStorage.setItem(USER_ID_KEY, userId);
  else localStorage.removeItem(USER_ID_KEY);
};

export const { loginSuccess, tokenRefreshed, setProfile, profileFailed, authFailed, logout } = authSlice.actions;
export default authSlice.reducer;
