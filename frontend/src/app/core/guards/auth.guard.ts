import { Injectable } from '@angular/core';
import {
  CanActivate,
  ActivatedRouteSnapshot,
  RouterStateSnapshot,
  Router,
} from '@angular/router';
import { Observable, filter, map, switchMap, take } from 'rxjs';
import { Store } from '@ngrx/store';
import { AppState } from '../../store/app.state';
import { selectAuthInitialized, selectIsAuthenticated } from '../../store/auth/auth.selectors';

/**
 * AuthGuard — waits for session restoration to complete, then redirects
 * unauthenticated users to the login page.
 */
@Injectable({ providedIn: 'root' })
export class AuthGuard implements CanActivate {
  constructor(
    private store: Store<AppState>,
    private router: Router,
  ) {}

  canActivate(
    _route: ActivatedRouteSnapshot,
    state: RouterStateSnapshot,
  ): Observable<boolean> {
    return this.store.select(selectAuthInitialized).pipe(
      filter((initialized) => initialized),
      take(1),
      switchMap(() =>
        this.store.select(selectIsAuthenticated).pipe(
          take(1),
          map((isAuthenticated) => {
            if (isAuthenticated) {
              return true;
            }
            this.router.navigate(['/auth/login'], {
              queryParams: { returnUrl: state.url },
            });
            return false;
          }),
        ),
      ),
    );
  }
}
