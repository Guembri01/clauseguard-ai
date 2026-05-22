import { createFeatureSelector, createSelector } from '@ngrx/store';
import { AuthState } from './auth.reducer';

export const selectAuthState = createFeatureSelector<AuthState>('auth');

export const selectCurrentUser = createSelector(
  selectAuthState,
  (state) => state.user,
);

export const selectAccessToken = createSelector(
  selectAuthState,
  (state) => state.accessToken,
);

export const selectIsAuthenticated = createSelector(
  selectAuthState,
  (state) => !!state.accessToken && !!state.user,
);

export const selectAuthLoading = createSelector(
  selectAuthState,
  (state) => state.loading,
);

export const selectAuthError = createSelector(
  selectAuthState,
  (state) => state.error,
);

export const selectRequiresMfa = createSelector(
  selectAuthState,
  (state) => state.requiresMfa,
);

export const selectUserRole = createSelector(
  selectCurrentUser,
  (user) => user?.role ?? null,
);

export const selectAuthInitialized = createSelector(
  selectAuthState,
  (state) => state.initialized,
);
