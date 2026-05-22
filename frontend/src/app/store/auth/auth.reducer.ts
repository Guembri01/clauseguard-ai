import { createReducer, on } from '@ngrx/store';
import * as AuthActions from './auth.actions';
import { AuthUser } from './auth.actions';

export interface AuthState {
  user: AuthUser | null;
  accessToken: string | null;
  loading: boolean;
  error: string | null;
  requiresMfa: boolean;
  mfaUserId: string | null;
  initialized: boolean;
}

const hasStoredToken = !!localStorage.getItem('access_token');

const initialState: AuthState = {
  user: null,
  accessToken: localStorage.getItem('access_token'),
  loading: false,
  error: null,
  requiresMfa: false,
  mfaUserId: null,
  initialized: !hasStoredToken, // true immediately when no token; false until loadCurrentUser resolves
};

export const authReducer = createReducer(
  initialState,

  on(AuthActions.login, (state) => ({
    ...state,
    loading: true,
    error: null,
    requiresMfa: false,
  })),

  on(AuthActions.loginSuccess, (state, { token, user }) => {
    localStorage.setItem('access_token', token.access_token);
    return {
      ...state,
      user,
      accessToken: token.access_token,
      loading: false,
      error: null,
      requiresMfa: false,
      initialized: true,
    };
  }),

  on(AuthActions.loginFailure, (state, { error }) => ({
    ...state,
    loading: false,
    error,
    user: null,
    accessToken: null,
    initialized: true,
  })),

  on(AuthActions.setMfaRequired, (state, { userId }) => ({
    ...state,
    loading: false,
    requiresMfa: true,
    mfaUserId: userId,
  })),

  on(AuthActions.logout, () => {
    localStorage.removeItem('access_token');
    return {
      user: null,
      accessToken: null,
      loading: false,
      error: null,
      requiresMfa: false,
      mfaUserId: null,
      initialized: true,
    };
  }),

  on(AuthActions.refreshSuccess, (state, { accessToken }) => {
    localStorage.setItem('access_token', accessToken);
    return { ...state, accessToken };
  }),

  on(AuthActions.loadCurrentUserSuccess, (state, { user }) => ({
    ...state,
    user,
    initialized: true,
  })),

  on(AuthActions.setAuthInitialized, (state) => ({
    ...state,
    initialized: true,
  })),
);

