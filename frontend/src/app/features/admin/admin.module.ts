import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule, Routes } from '@angular/router';
import { FormsModule, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialogModule } from '@angular/material/dialog';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatSnackBarModule } from '@angular/material/snack-bar';

import { JurisdictionLibraryComponent } from './jurisdiction-library/jurisdiction-library.component';
import { TenantManagementComponent } from './tenant-management/tenant-management.component';
import { SharedModule } from '../../shared/shared.module';
import { RoleGuard } from '../../core/guards/role.guard';

const routes: Routes = [
  {
    path: 'jurisdictions',
    component: JurisdictionLibraryComponent,
    canActivate: [RoleGuard],
    data: { roles: ['org_admin', 'admin', 'super_admin'] },
  },
  {
    path: 'tenants',
    component: TenantManagementComponent,
    canActivate: [RoleGuard],
    data: { roles: ['org_admin', 'admin', 'super_admin'] },
  },
  { path: '', redirectTo: 'jurisdictions', pathMatch: 'full' },
];

@NgModule({
  declarations: [JurisdictionLibraryComponent, TenantManagementComponent],
  imports: [
    CommonModule,
    FormsModule,
    ReactiveFormsModule,
    RouterModule.forChild(routes),
    SharedModule,
    MatButtonModule,
    MatIconModule,
    MatTableModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatChipsModule,
    MatDialogModule,
    MatSlideToggleModule,
    MatSnackBarModule,
  ],
})
export class AdminModule {}
