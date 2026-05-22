import { Component, Input, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { RiskBadgeComponent } from '../../atoms/risk-badge/risk-badge.component';
import { StatusChipComponent } from '../../atoms/status-chip/status-chip.component';
import { RedlineDiffComponent } from '../redline-diff/redline-diff.component';
import { ComplianceGap } from '../../../store/analysis/analysis.actions';

/**
 * GapCardComponent — expandable card showing a compliance gap with redline diff.
 */
@Component({
  selector: 'app-gap-card',
  standalone: true,
  imports: [
    CommonModule,
    MatButtonModule,
    MatIconModule,
    RiskBadgeComponent,
    StatusChipComponent,
    RedlineDiffComponent,
  ],
  template: `
    <div class="rounded-xl border bg-white shadow-sm" [ngClass]="borderClass">
      <div class="p-4 cursor-pointer" (click)="expanded = !expanded">
        <div class="flex items-start justify-between gap-3">
          <div class="flex items-start gap-3 min-w-0">
            <app-risk-badge [level]="gap.risk_level"></app-risk-badge>
            <div class="min-w-0">
              <p class="text-sm font-medium text-slate-800 truncate">{{ gap.title || formatGapType(gap.gap_type) }}</p>
              <p class="text-xs text-slate-500 mt-0.5 line-clamp-2">{{ gap.gpt_explanation }}</p>
            </div>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            <app-status-chip [status]="gap.status"></app-status-chip>
            <mat-icon class="text-slate-400 text-sm" style="font-size:18px">
              {{ expanded ? 'expand_less' : 'expand_more' }}
            </mat-icon>
          </div>
        </div>
      </div>

      <div *ngIf="expanded" class="border-t px-4 pb-4 pt-3 space-y-4">
        <!-- Explanation -->
        <p class="text-sm text-slate-700">{{ gap.gpt_explanation }}</p>

        <!-- Redline diff if available -->
        <app-redline-diff
          *ngIf="gap.redline_suggestion && originalText"
          [original]="originalText"
          [suggested]="gap.redline_suggestion"
        ></app-redline-diff>

        <!-- Actions -->
        <div class="flex gap-2 flex-wrap">
          <button mat-stroked-button color="primary"
            [disabled]="gap.status === 'accepted'"
            (click)="$event.stopPropagation(); accept.emit(gap.id)">
            {{ gap.status === 'accepted' ? 'Accepted' : 'Accept' }}
          </button>
          <button mat-stroked-button color="warn"
            [disabled]="gap.status === 'rejected'"
            (click)="$event.stopPropagation(); reject.emit(gap.id)">
            {{ gap.status === 'rejected' ? 'Rejected' : 'Reject' }}
          </button>
          <button mat-stroked-button
            (click)="$event.stopPropagation(); createTask.emit(gap.id)">
            Create Task
          </button>
        </div>
      </div>
    </div>
  `,
})
export class GapCardComponent {
  @Input() gap!: ComplianceGap;
  @Input() originalText?: string;
  @Output() accept = new EventEmitter<string>();
  @Output() reject = new EventEmitter<string>();
  @Output() createTask = new EventEmitter<string>();

  expanded = false;

  formatGapType(gapType: string): string {
    return (gapType ?? '').replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
  }

  get borderClass(): Record<string, boolean> {
    return {
      'border-red-200': this.gap.risk_level === 'critical',
      'border-orange-200': this.gap.risk_level === 'high',
      'border-yellow-200': this.gap.risk_level === 'medium',
      'border-green-200': this.gap.risk_level === 'low',
    };
  }
}
