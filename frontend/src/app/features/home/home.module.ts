import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule, Routes } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { ComplianceScoreComponent } from '../../shared/atoms/compliance-score/compliance-score.component';
import { StatusChipComponent } from '../../shared/atoms/status-chip/status-chip.component';
import { RiskBadgeComponent } from '../../shared/atoms/risk-badge/risk-badge.component';
import { HomeComponent } from './home.component';

const routes: Routes = [{ path: '', component: HomeComponent }];

@NgModule({
  declarations: [HomeComponent],
  imports: [
    CommonModule,
    RouterModule.forChild(routes),
    MatIconModule,
    ComplianceScoreComponent,
    StatusChipComponent,
    RiskBadgeComponent,
  ],
})
export class HomeModule {}
