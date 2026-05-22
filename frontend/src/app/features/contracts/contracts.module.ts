import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule, Routes } from '@angular/router';
import { ReactiveFormsModule, FormsModule } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTableModule } from '@angular/material/table';
import { MatChipsModule } from '@angular/material/chips';
import { MatPaginatorModule } from '@angular/material/paginator';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatDatepickerModule } from '@angular/material/datepicker';
import { MatNativeDateModule } from '@angular/material/core';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { DragDropModule } from '@angular/cdk/drag-drop';
import { MatDialogModule } from '@angular/material/dialog';
import { MatSnackBarModule } from '@angular/material/snack-bar';
import { MatTabsModule } from '@angular/material/tabs';

import { ContractListComponent } from './contract-list/contract-list.component';
import { ContractUploadComponent } from './contract-upload/contract-upload.component';
import { ContractDetailComponent } from './contract-detail/contract-detail.component';
import { ContractViewerComponent } from './contract-viewer/contract-viewer.component';
import { SharedModule } from '../../shared/shared.module';

const routes: Routes = [
  { path: '', component: ContractListComponent },
  { path: 'upload', component: ContractUploadComponent },
  { path: ':id', component: ContractDetailComponent },
  { path: ':id/view', component: ContractViewerComponent },
];

@NgModule({
  declarations: [
    ContractListComponent,
    ContractUploadComponent,
    ContractDetailComponent,
    ContractViewerComponent,
  ],
  imports: [
    CommonModule,
    ReactiveFormsModule,
    FormsModule,
    RouterModule.forChild(routes),
    SharedModule,
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    MatProgressBarModule,
    MatTableModule,
    MatChipsModule,
    MatPaginatorModule,
    MatInputModule,
    MatSelectModule,
    MatFormFieldModule,
    MatDatepickerModule,
    MatNativeDateModule,
    MatProgressSpinnerModule,
    DragDropModule,
    MatDialogModule,
    MatSnackBarModule,
    MatTabsModule,
  ],
})
export class ContractsModule {}
