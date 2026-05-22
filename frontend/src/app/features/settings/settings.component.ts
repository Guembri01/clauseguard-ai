import { Component } from '@angular/core';
import { Store } from '@ngrx/store';
import { Observable } from 'rxjs';
import { AuthUser } from '../../store/auth/auth.actions';
import { selectCurrentUser } from '../../store/auth/auth.selectors';

interface Tab {
  id: 'profile' | 'security' | 'team' | 'prefs' | 'api-keys';
  label: string;
  icon: string;
}

@Component({
  selector: 'app-settings',
  templateUrl: './settings.component.html',
})
export class SettingsComponent {
  user$: Observable<AuthUser | null>;
  active: Tab['id'] = 'profile';

  preferences = {
    theme: 'dark',
    density: 'comfortable',
    notifyCritical: true,
    notifyAnalysisComplete: true,
    notifyWeeklyDigest: false,
    timezone: 'Europe/Paris',
    language: 'en',
  };

  apiKeys = [
    { id: '1', label: 'Production CI', prefix: 'cg_live_a1b2…', created: '2026-04-18', lastUsed: '2026-05-20 09:14' },
    { id: '2', label: 'Staging integration', prefix: 'cg_test_c4d5…', created: '2026-03-02', lastUsed: '2026-05-19 22:01' },
  ];

  team = [
    { name: 'QA Reviewer', email: 'qa@clauseguard-demo.com', role: 'Org Admin', initial: 'Q', status: 'Active' },
    { name: 'Jane Compliance', email: 'jane@clauseguard-demo.com', role: 'Legal Admin', initial: 'J', status: 'Active' },
    { name: 'Marcus Reviewer', email: 'marcus@clauseguard-demo.com', role: 'Reviewer', initial: 'M', status: 'Active' },
    { name: 'Priya Viewer', email: 'priya@clauseguard-demo.com', role: 'Viewer', initial: 'P', status: 'Invited' },
  ];

  tabs: Tab[] = [
    { id: 'profile',  label: 'Profile',       icon: 'person' },
    { id: 'security', label: 'Security',      icon: 'lock' },
    { id: 'team',     label: 'Team',          icon: 'group' },
    { id: 'prefs',    label: 'Preferences',   icon: 'tune' },
    { id: 'api-keys', label: 'API Keys',      icon: 'key' },
  ];

  constructor(private store: Store) {
    this.user$ = this.store.select(selectCurrentUser);
  }
}
