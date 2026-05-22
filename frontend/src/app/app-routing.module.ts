import { NgModule } from '@angular/core';
import { RouterModule, Routes } from '@angular/router';
import { AuthGuard } from './core/guards/auth.guard';
import { RoleGuard } from './core/guards/role.guard';
import { ShellComponent } from './core/components/shell/shell.component';

/** Application lazy-loaded route configuration. */
const routes: Routes = [
  {
    path: 'auth',
    loadChildren: () =>
      import('./features/auth/auth.module').then((m) => m.AuthModule),
  },
  {
    path: '',
    component: ShellComponent,
    canActivate: [AuthGuard],
    children: [
      {
        path: 'home',
        loadChildren: () =>
          import('./features/home/home.module').then((m) => m.HomeModule),
      },
      {
        path: 'contracts',
        loadChildren: () =>
          import('./features/contracts/contracts.module').then((m) => m.ContractsModule),
      },
      {
        path: 'compliance',
        loadChildren: () =>
          import('./features/compliance/compliance.module').then((m) => m.ComplianceModule),
      },
      {
        path: 'voice',
        loadChildren: () =>
          import('./features/voice-query/voice-query.module').then((m) => m.VoiceQueryModule),
      },
      {
        path: 'analytics',
        loadChildren: () =>
          import('./features/analytics/analytics.module').then((m) => m.AnalyticsModule),
      },
      {
        path: 'billing',
        loadChildren: () =>
          import('./features/billing/billing.module').then((m) => m.BillingModule),
      },
      {
        path: 'admin',
        canActivate: [RoleGuard],
        data: { roles: ['org_admin'] },
        loadChildren: () =>
          import('./features/admin/admin.module').then((m) => m.AdminModule),
      },
      {
        path: 'settings',
        loadChildren: () =>
          import('./features/settings/settings.module').then((m) => m.SettingsModule),
      },
      {
        path: 'welcome',
        loadChildren: () =>
          import('./features/onboarding/onboarding.module').then((m) => m.OnboardingModule),
      },
      { path: '', redirectTo: 'home', pathMatch: 'full' },
    ],
  },
  { path: '**', redirectTo: 'home' },
];

@NgModule({
  imports: [RouterModule.forRoot(routes, { scrollPositionRestoration: 'enabled' })],
  exports: [RouterModule],
})
export class AppRoutingModule {}
