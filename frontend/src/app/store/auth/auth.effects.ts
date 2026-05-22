import { Injectable } from '@angular/core';
import { Router } from '@angular/router';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { of, switchMap, map, catchError, tap } from 'rxjs';
import * as AuthActions from './auth.actions';
import { ApiService } from '../../core/services/api.service';

/** NgRx effects for authentication actions. */
@Injectable()
export class AuthEffects {
  /** Handle login action: call API, dispatch success/failure. */
  login$ = createEffect(() =>
    this.actions$.pipe(
      ofType(AuthActions.login),
      switchMap(({ credentials }) =>
        this.api.post<AuthActions.TokenResponse>('/auth/login', credentials).pipe(
          switchMap((token) => {
            if (token.requires_mfa) {
              return of(AuthActions.setMfaRequired({ userId: token.user_id }));
            }
            // Load user profile after successful login
            return this.api.get<AuthActions.AuthUser>('/auth/me').pipe(
              map((user) => AuthActions.loginSuccess({ token, user })),
            );
          }),
          catchError((error) =>
            of(
              AuthActions.loginFailure({
                error: error.error?.message ?? 'Login failed',
              }),
            ),
          ),
        ),
      ),
    ),
  );

  /** Navigate to contracts after successful login. */
  loginSuccess$ = createEffect(
    () =>
      this.actions$.pipe(
        ofType(AuthActions.loginSuccess),
        tap(() => this.router.navigate(['/contracts'])),
      ),
    { dispatch: false },
  );

  /** Navigate to login after logout. */
  logout$ = createEffect(
    () =>
      this.actions$.pipe(
        ofType(AuthActions.logout),
        tap(() => this.router.navigate(['/auth/login'])),
      ),
    { dispatch: false },
  );

  /** Load current user profile on session restore. */
  loadCurrentUser$ = createEffect(() =>
    this.actions$.pipe(
      ofType(AuthActions.loadCurrentUser),
      switchMap(() =>
        this.api.get<AuthActions.AuthUser>('/auth/me').pipe(
          map((user) => AuthActions.loadCurrentUserSuccess({ user })),
          catchError(() => of(AuthActions.logout())),
        ),
      ),
    ),
  );

  constructor(
    private actions$: Actions,
    private api: ApiService,
    private router: Router,
  ) {}
}
