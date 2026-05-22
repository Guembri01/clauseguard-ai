import { Component, Input, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ClauseTypeBadgeComponent } from '../../atoms/clause-type-badge/clause-type-badge.component';

export interface Clause {
  id: string;
  clause_type: string;
  clause_text: string;
  page_number: number | null;
  classification_confidence: number | null;
}

/** ClauseCardComponent — displays a single extracted clause. */
@Component({
  selector: 'app-clause-card',
  standalone: true,
  imports: [CommonModule, ClauseTypeBadgeComponent],
  template: `
    <div
      class="rounded-lg border p-3 cursor-pointer transition-all hover:shadow-sm"
      [class.border-indigo-400]="selected"
      [class.bg-indigo-50]="selected"
      [class.border-slate-200]="!selected"
      [class.bg-white]="!selected"
      (click)="selected = !selected; clauseSelected.emit(clause)"
    >
      <div class="flex items-center justify-between gap-2 mb-2">
        <app-clause-type-badge [clauseType]="clause.clause_type"></app-clause-type-badge>
        <span *ngIf="clause.page_number" class="text-xs text-slate-400">p. {{ clause.page_number }}</span>
      </div>
      <p class="text-sm text-slate-700 line-clamp-3">{{ clause.clause_text }}</p>
      <div *ngIf="clause.classification_confidence" class="mt-2 text-xs text-slate-400">
        Confidence: {{ (clause.classification_confidence * 100).toFixed(0) }}%
      </div>
    </div>
  `,
})
export class ClauseCardComponent {
  @Input() clause!: Clause;
  @Output() clauseSelected = new EventEmitter<Clause>();
  selected = false;
}
