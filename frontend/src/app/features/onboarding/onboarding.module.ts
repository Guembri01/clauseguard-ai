import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule, Routes } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { OnboardingComponent } from './onboarding.component';

const routes: Routes = [{ path: '', component: OnboardingComponent }];

@NgModule({
  declarations: [OnboardingComponent],
  imports: [CommonModule, RouterModule.forChild(routes), MatIconModule],
})
export class OnboardingModule {}
