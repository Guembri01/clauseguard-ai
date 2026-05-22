import { Injectable } from '@angular/core';
import {
  HttpInterceptor,
  HttpRequest,
  HttpHandler,
  HttpEvent,
  HttpErrorResponse,
} from '@angular/common/http';
import { Observable, throwError, BehaviorSubject, filter, take, switchMap, catchError } from 'rxjs';
import { Store } from '@ngrx/store';
import { AppState } from '../../store/app.state';
import { selectAccessToken } from '../../store/auth/auth.selectors';
import * as AuthActions from '../../store/auth/auth.actions';
import { ApiService } from '../services/api.service';
import { environment } from '../../../environments/environment';

/**
 * AuthInterceptor — attaches JWT to all API requests.
 *
 * On 401 responses, attempts a silent token refresh and retries
 * the original request. On persistent 401 (refresh failed), dispatches logout.
 */
@Injectable()
export class AuthInterceptor implements HttpInterceptor {
  private isRefreshing = false;
  private refreshTokenSubject = new BehaviorSubject<string | null>(null);

  constructor(
    private store: Store<AppState>,
    private apiService: ApiService,
  ) {}

  intercept(
    req: HttpRequest<unknown>,
    next: HttpHandler,
  ): Observable<HttpEvent<unknown>> {
    // Skip auth header for auth endpoints
    if (req.url.includes('/auth/login') || req.url.includes('/auth/register')) {
      return next.handle(req);
    }

    let token: string | null = null;
    this.store
      .select(selectAccessToken)
      .pipe(take(1))
      .subscribe((t) => (token = t));

    const authReq = this.addToken(req, token);

    return next.handle(authReq).pipe(
      catchError((error: HttpErrorResponse) => {
        if (error.status === 401) {
          return this.handle401(req, next);
        }
        return throwError(() => error);
      }),
    );
  }

  private addToken(req: HttpRequest<unknown>, token: string | null): HttpRequest<unknown> {
    if (!token) return req;
    return req.clone({
      setHeaders: { Authorization: `Bearer ${token}` },
    });
  }

  private handle401(
    req: HttpRequest<unknown>,
    next: HttpHandler,
  ): Observable<HttpEvent<unknown>> {
    if (this.isRefreshing) {
      return this.refreshTokenSubject.pipe(
        filter((token): token is string => token !== null),
        take(1),
        switchMap((token) => next.handle(this.addToken(req, token))),
      );
    }

    this.isRefreshing = true;
    this.refreshTokenSubject.next(null);

    return this.apiService.post<{ access_token: string }>('/auth/refresh', {}).pipe(
      switchMap((response) => {
        this.isRefreshing = false;
        const newToken = response.access_token;
        this.refreshTokenSubject.next(newToken);
        this.store.dispatch(AuthActions.refreshSuccess({ accessToken: newToken }));
        return next.handle(this.addToken(req, newToken));
      }),
      catchError((err) => {
        this.isRefreshing = false;
        this.store.dispatch(AuthActions.logout());
        return throwError(() => err);
      }),
    );
  }
}
