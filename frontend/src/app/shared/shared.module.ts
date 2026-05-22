import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ReplacePipe } from './pipes/replace.pipe';

// Atom components
import { AppButtonComponent } from './atoms/app-button/app-button.component';
import { RiskBadgeComponent } from './atoms/risk-badge/risk-badge.component';
import { ComplianceScoreComponent } from './atoms/compliance-score/compliance-score.component';
import { ClauseTypeBadgeComponent } from './atoms/clause-type-badge/clause-type-badge.component';
import { StatusChipComponent } from './atoms/status-chip/status-chip.component';
import { JurisdictionTagComponent } from './atoms/jurisdiction-tag/jurisdiction-tag.component';
import { VoicePulseComponent } from './atoms/voice-pulse/voice-pulse.component';
import { ProgressRingComponent } from './atoms/progress-ring/progress-ring.component';
import { AppSkeletonComponent } from './atoms/app-skeleton/app-skeleton.component';

// Molecule components
import { ClauseCardComponent } from './molecules/clause-card/clause-card.component';
import { GapCardComponent } from './molecules/gap-card/gap-card.component';
import { RedlineDiffComponent } from './molecules/redline-diff/redline-diff.component';
import { JurisdictionSelectorComponent } from './molecules/jurisdiction-selector/jurisdiction-selector.component';
import { TaskCardComponent } from './molecules/task-card/task-card.component';
import { VoiceQueryBarComponent } from './molecules/voice-query-bar/voice-query-bar.component';
import { ComplianceMeterComponent } from './molecules/compliance-meter/compliance-meter.component';

const ATOMS = [
  AppButtonComponent,
  RiskBadgeComponent,
  ComplianceScoreComponent,
  ClauseTypeBadgeComponent,
  StatusChipComponent,
  JurisdictionTagComponent,
  VoicePulseComponent,
  ProgressRingComponent,
  AppSkeletonComponent,
];

const MOLECULES = [
  ClauseCardComponent,
  GapCardComponent,
  RedlineDiffComponent,
  JurisdictionSelectorComponent,
  TaskCardComponent,
  VoiceQueryBarComponent,
  ComplianceMeterComponent,
];

/** SharedModule — exports all reusable atom and molecule components. */
@NgModule({
  imports: [CommonModule, ...ATOMS, ...MOLECULES, ReplacePipe],
  exports: [...ATOMS, ...MOLECULES, ReplacePipe],
})
export class SharedModule {}
