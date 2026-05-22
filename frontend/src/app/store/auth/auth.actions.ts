import { createAction, props } from '@ngrx/store';

export interface LoginCredentials {
  email: string;
  password: string;
  mfa_code?: string;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string | null;
  role: string;
  org_id: string;
  mfa_enabled: boolean;
}

export interface TokenResponse {
  access_token: string;
  expires_in: number;
  requires_mfa: boolean;
  user_id: string;
  org_id: string;
  role: string;
}

export const login = createAction(
  '[Auth] Login',
  props<{ credentials: LoginCredentials }>(),
);

export const loginSuccess = createAction(
  '[Auth] Login Success',
  props<{ token: TokenResponse; user: AuthUser }>(),
);

export const loginFailure = createAction(
  '[Auth] Login Failure',
  props<{ error: string }>(),
);

export const logout = createAction('[Auth] Logout');

export const setMfaRequired = createAction(
  '[Auth] MFA Required',
  props<{ userId: string }>(),
);

export const refreshSuccess = createAction(
  '[Auth] Refresh Token Success',
  props<{ accessToken: string }>(),
);

export const loadCurrentUser = createAction('[Auth] Load Current User');

export const loadCurrentUserSuccess = createAction(
  '[Auth] Load Current User Success',
  props<{ user: AuthUser }>(),
);

export const setAuthInitialized = createAction('[Auth] Set Initialized');
