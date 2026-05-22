import { Component, OnInit } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';
import { Store } from '@ngrx/store';
import { AppState } from './store/app.state';
import * as AuthActions from './store/auth/auth.actions';

/** Root application component. Sets up i18n and renders the router outlet. */
@Component({
  selector: 'app-root',
  templateUrl: './app.component.html',
  styleUrls: ['./app.component.scss'],
})
export class AppComponent implements OnInit {
  title = 'ClauseGuard AI';

  constructor(private translate: TranslateService, private store: Store<AppState>) {
    translate.addLangs(['en', 'fr']);
    translate.setDefaultLang('en');
  }

  ngOnInit(): void {
    const browserLang = this.translate.getBrowserLang();
    this.translate.use(browserLang?.match(/en|fr/) ? browserLang : 'en');
    if (localStorage.getItem('access_token')) {
      this.store.dispatch(AuthActions.loadCurrentUser());
    } else {
      this.store.dispatch(AuthActions.setAuthInitialized());
    }
  }
}
