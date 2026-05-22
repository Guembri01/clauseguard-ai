import { Injectable } from '@angular/core';
import {
  CanActivate,
  ActivatedRouteSnapshot,
  Router,
} from '@angular/router';
import { Observable, filter, map, switchMap, take } from 'rxjs';
import { Store } from '@ngrx/store';
import { AppState } from '../../store/app.state';
import { selectAuthInitialized, selectCurrentUser } from '../../store/auth/auth.selectors';

/**
 * RoleGuard — waits for session restoration, then enforces role-based access.
 *
 * Routes must include `data: { roles: string[] }` to specify allowed roles.
 */
@Injectable({ providedIn: 'root' })
export class RoleGuard implements CanActivate {
  constructor(
    private store: Store<AppState>,
    private router: Router,
  ) {}

  canActivate(route: ActivatedRouteSnapshot): Observable<boolean> {
    const allowedRoles: string[] = route.data['roles'] ?? [];

    return this.store.select(selectAuthInitialized).pipe(
      filter((initialized) => initialized),
      take(1),
      switchMap(() =>
        this.store.select(selectCurrentUser).pipe(
          take(1),
          map((user) => {
            if (!user) {
              this.router.navigate(['/auth/login']);
              return false;
            }
            if (allowedRoles.includes(user.role)) {
              return true;
            }
            this.router.navigate(['/contracts']);
            return false;
          }),
        ),
      ),
    );
  }
}
