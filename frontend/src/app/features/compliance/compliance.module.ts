import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule, Routes } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { DragDropModule } from '@angular/cdk/drag-drop';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatSelectModule } from '@angular/material/select';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatDialogModule } from '@angular/material/dialog';
import { MatInputModule } from '@angular/material/input';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';

import { ComplianceDashboardComponent } from './compliance-dashboard/compliance-dashboard.component';
import { GapAnalysisComponent } from './gap-analysis/gap-analysis.component';
import { RedlineReviewComponent } from './redline-review/redline-review.component';
import { RemediationKanbanComponent } from './remediation-kanban/remediation-kanban.component';
import { SharedModule } from '../../shared/shared.module';

const routes: Routes = [
  { path: '', component: ComplianceDashboardComponent },
  { path: 'gaps/:contractId/:runId', component: GapAnalysisComponent },
  { path: 'redline/:contractId/:runId/:gapId', component: RedlineReviewComponent },
  { path: 'kanban', component: RemediationKanbanComponent },
];

@NgModule({
  declarations: [
    ComplianceDashboardComponent,
    GapAnalysisComponent,
    RedlineReviewComponent,
    RemediationKanbanComponent,
  ],
  imports: [
    CommonModule,
    FormsModule,
    RouterModule.forChild(routes),
    SharedModule,
    DragDropModule,
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatSelectModule,
    MatProgressBarModule,
    MatDialogModule,
    MatInputModule,
    MatFormFieldModule,
    MatProgressSpinnerModule,
  ],
})
export class ComplianceModule {}
