import { Injectable } from '@angular/core';
import {
  HttpInterceptor,
  HttpRequest,
  HttpHandler,
  HttpEvent,
  HttpErrorResponse,
} from '@angular/common/http';
import { Observable, throwError, catchError } from 'rxjs';
import { MatSnackBar } from '@angular/material/snack-bar';
import { Router } from '@angular/router';
import { Store } from '@ngrx/store';
import { AppState } from '../../store/app.state';
import * as AuthActions from '../../store/auth/auth.actions';

/**
 * ErrorInterceptor — global HTTP error handling.
 *
 * Displays user-friendly error messages via MatSnackBar and
 * handles 403 by redirecting to the login page.
 */
@Injectable()
export class ErrorInterceptor implements HttpInterceptor {
  constructor(
    private snackBar: MatSnackBar,
    private router: Router,
    private store: Store<AppState>,
  ) {}

  /** Endpoints whose failures are handled inline by their callers (graceful fallbacks),
   *  so we suppress the global snackbar to avoid scary "An unexpected error occurred"
   *  toasts on screens that already degrade gracefully (charts, demo fallbacks, etc.). */
  private readonly silentPatterns = [
    '/auth/',         // handled by login/register components
    '/analytics/',    // dashboards show demo fallback data on error
    '/billing/usage', // billing page shows quota fallback
    '/admin/',        // admin pages show empty-states
  ];

  intercept(
    req: HttpRequest<unknown>,
    next: HttpHandler,
  ): Observable<HttpEvent<unknown>> {
    return next.handle(req).pipe(
      catchError((error: HttpErrorResponse) => {
        let message = 'An unexpected error occurred';
        let isFatal = error.status >= 500 || error.status === 0;

        if (error.error?.message) {
          message = error.error.message;
        } else if (error.status === 0) {
          message = 'Cannot connect to server. Please check your connection.';
        } else if (error.status === 403) {
          message = 'You do not have permission to perform this action';
          this.store.dispatch(AuthActions.logout());
          this.router.navigate(['/auth/login']);
          isFatal = false; // we handled it with a redirect — no toast needed
        } else if (error.status === 429) {
          message = 'Too many requests. Please slow down.';
          isFatal = true;
        } else if (error.status >= 500) {
          message = 'Server error. Please try again later.';
        }

        // Suppress snackbar for endpoints that handle their own failure paths,
        // OR for any 404 (caller decides what to do) — only show for true server-side
        // failures (5xx) and network errors (status 0).
        const isSilentEndpoint = this.silentPatterns.some((p) => req.url.includes(p));
        const isClientHandled = error.status >= 400 && error.status < 500 && error.status !== 429;

        if (!isSilentEndpoint && !isClientHandled && isFatal) {
          this.snackBar.open(message, 'Dismiss', {
            duration: 5000,
            horizontalPosition: 'right',
            verticalPosition: 'top',
            panelClass: ['error-snackbar'],
          });
        }

        return throwError(() => error);
      }),
    );
  }
}
