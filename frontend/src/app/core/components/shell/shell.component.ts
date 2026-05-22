import { Component, HostListener } from '@angular/core';
import { Router } from '@angular/router';
import { Store } from '@ngrx/store';
import { Observable } from 'rxjs';
import { logout } from '../../../store/auth/auth.actions';
import { AuthUser } from '../../../store/auth/auth.actions';
import { selectCurrentUser } from '../../../store/auth/auth.selectors';

interface NavItem {
  label: string;
  icon: string;
  route: string;
  badge?: number;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

@Component({
  selector: 'app-shell',
  templateUrl: './shell.component.html',
})
export class ShellComponent {
  sidebarOpen = false;
  paletteOpen = false;
  notificationsOpen = false;
  askOpen = false;

  user$: Observable<AuthUser | null>;

  sections: NavSection[] = [
    {
      title: 'WORKSPACE',
      items: [
        { label: 'Home',        icon: 'dashboard',   route: '/home' },
        { label: 'Contracts',   icon: 'description', route: '/contracts' },
        { label: 'Compliance',  icon: 'policy',      route: '/compliance' },
        { label: 'Voice Query', icon: 'mic',         route: '/voice' },
      ],
    },
    {
      title: 'INSIGHTS',
      items: [
        { label: 'Analytics', icon: 'analytics', route: '/analytics' },
      ],
    },
    {
      title: 'ADMIN',
      items: [
        { label: 'Billing',  icon: 'payment',              route: '/billing' },
        { label: 'Admin',    icon: 'admin_panel_settings', route: '/admin' },
        { label: 'Settings', icon: 'settings',             route: '/settings' },
      ],
    },
  ];

  constructor(private router: Router, private store: Store) {
    this.user$ = this.store.select(selectCurrentUser);
  }

  @HostListener('document:keydown', ['$event'])
  handleShortcuts(evt: KeyboardEvent): void {
    const isCmdK = (evt.metaKey || evt.ctrlKey) && evt.key.toLowerCase() === 'k';
    if (isCmdK) {
      evt.preventDefault();
      this.paletteOpen = !this.paletteOpen;
      this.askOpen = false;
      this.notificationsOpen = false;
    }
  }

  logout(): void {
    this.store.dispatch(logout());
    this.router.navigate(['/auth/login']);
  }

  isActive(route: string): boolean {
    return this.router.url.startsWith(route);
  }

  get breadcrumb(): { label: string; route: string }[] {
    const segments = this.router.url.split('?')[0].split('/').filter(Boolean);
    if (!segments.length) return [{ label: 'Home', route: '/home' }];
    const map: Record<string, string> = {
      home: 'Home', contracts: 'Contracts', compliance: 'Compliance',
      voice: 'Voice Query', analytics: 'Analytics', billing: 'Billing',
      admin: 'Admin', settings: 'Settings', welcome: 'Welcome',
      auth: 'Authentication', upload: 'Upload', kanban: 'Remediation',
      gaps: 'Gap Analysis', redline: 'Redline', jurisdictions: 'Jurisdictions',
      tenants: 'Tenants', 'mfa-setup': 'MFA Setup',
    };
    const crumbs: { label: string; route: string }[] = [];
    let path = '';
    for (const seg of segments) {
      path += '/' + seg;
      const label = map[seg] ?? (seg.length > 24 ? seg.slice(0, 8) + '…' : seg);
      crumbs.push({ label, route: path });
    }
    return crumbs;
  }

  initial(user: AuthUser | null): string {
    if (!user) return '?';
    const src = user.full_name || user.email || '';
    return (src.trim()[0] || '?').toUpperCase();
  }

  roleLabel(role: string | undefined): string {
    if (!role) return '';
    const map: Record<string, string> = {
      org_admin: 'Org Admin', legal_admin: 'Legal Admin',
      reviewer: 'Reviewer', viewer: 'Viewer',
    };
    return map[role] ?? role;
  }
}
