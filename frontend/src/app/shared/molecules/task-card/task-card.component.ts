import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RiskBadgeComponent } from '../../atoms/risk-badge/risk-badge.component';
import { StatusChipComponent } from '../../atoms/status-chip/status-chip.component';

export interface Task {
  id: string;
  title: string;
  priority: string;
  status: string;
  due_date: string | null;
  assigned_to: string | null;
}

/** TaskCardComponent — Kanban task card with priority badge and due date. */
@Component({
  selector: 'app-task-card',
  standalone: true,
  imports: [CommonModule, RiskBadgeComponent, StatusChipComponent],
  template: `
    <div class="bg-white rounded-lg border border-slate-200 p-3 shadow-sm cursor-grab active:cursor-grabbing hover:shadow-md transition-shadow">
      <div class="flex items-start justify-between gap-2 mb-2">
        <app-risk-badge [level]="$any(task.priority)"></app-risk-badge>
        <span *ngIf="isOverdue" class="text-xs text-red-600 font-semibold">OVERDUE</span>
      </div>
      <p class="text-sm font-medium text-slate-800 line-clamp-2 mb-2">{{ task.title }}</p>
      <div class="flex items-center justify-between text-xs text-slate-500">
        <span *ngIf="task.due_date">Due {{ task.due_date | date:'MMM d' }}</span>
        <span *ngIf="daysRemaining !== null" [class.text-red-600]="daysRemaining < 0">
          {{ daysRemaining < 0 ? Math.abs(daysRemaining) + 'd overdue' : daysRemaining + 'd left' }}
        </span>
      </div>
    </div>
  `,
})
export class TaskCardComponent {
  @Input() task!: Task;

  readonly Math = Math;

  get isOverdue(): boolean {
    return this.task.status === 'overdue';
  }

  get daysRemaining(): number | null {
    if (!this.task.due_date) return null;
    const due = new Date(this.task.due_date).getTime();
    const now = Date.now();
    return Math.floor((due - now) / (1000 * 60 * 60 * 24));
  }
}
