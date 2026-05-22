import { Component, OnInit } from '@angular/core';
import {
  CdkDragDrop,
  moveItemInArray,
  transferArrayItem,
} from '@angular/cdk/drag-drop';
import { ApiService } from '../../../core/services/api.service';

export interface RemediationTask {
  id: string;
  contract_id: string;
  gap_id: string | null;
  title: string;
  description: string | null;
  status: 'pending' | 'in_progress' | 'in_review' | 'complete' | 'overdue';
  priority: 'critical' | 'high' | 'medium' | 'low';
  assigned_to: string | null;
  assignee_name: string | null;
  due_date: string | null;
  contract_title: string;
}

export interface KanbanColumn {
  id: string;
  label: string;
  status: RemediationTask['status'];
  tasks: RemediationTask[];
  color: string;
  icon: string;
}

@Component({
  selector: 'app-remediation-kanban',
  templateUrl: './remediation-kanban.component.html',
  styleUrls: ['./remediation-kanban.component.scss'],
})
export class RemediationKanbanComponent implements OnInit {
  loading = true;

  columns: KanbanColumn[] = [
    {
      id: 'pending',
      label: 'Pending',
      status: 'pending',
      tasks: [],
      color: 'bg-gray-100 border-gray-200',
      icon: 'schedule',
    },
    {
      id: 'in_progress',
      label: 'In Progress',
      status: 'in_progress',
      tasks: [],
      color: 'bg-blue-50 border-blue-200',
      icon: 'autorenew',
    },
    {
      id: 'in_review',
      label: 'In Review',
      status: 'in_review',
      tasks: [],
      color: 'bg-yellow-50 border-yellow-200',
      icon: 'rate_review',
    },
    {
      id: 'complete',
      label: 'Complete',
      status: 'complete',
      tasks: [],
      color: 'bg-green-50 border-green-200',
      icon: 'check_circle',
    },
  ];

  get columnIds(): string[] {
    return this.columns.map((c) => c.id);
  }

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.api.get<{ items: RemediationTask[] }>('/tasks').subscribe({
      next: ({ items }) => {
        this.distributeTasksToColumns(items);
        this.loading = false;
      },
      error: () => {
        this.loading = false;
      },
    });
  }

  private distributeTasksToColumns(tasks: RemediationTask[]): void {
    const statusMap: Record<string, RemediationTask[]> = {
      pending: [],
      in_progress: [],
      in_review: [],
      complete: [],
      overdue: [],
    };

    for (const task of tasks) {
      const bucket = statusMap[task.status] ?? statusMap['pending'];
      bucket.push(task);
    }

    // Map overdue tasks into pending column with overdue marker
    statusMap['pending'].push(...statusMap['overdue']);

    for (const col of this.columns) {
      col.tasks = statusMap[col.status] ?? [];
    }
  }

  drop(event: CdkDragDrop<RemediationTask[]>, targetColumn: KanbanColumn): void {
    if (event.previousContainer === event.container) {
      moveItemInArray(event.container.data, event.previousIndex, event.currentIndex);
    } else {
      const task = event.previousContainer.data[event.previousIndex];
      transferArrayItem(
        event.previousContainer.data,
        event.container.data,
        event.previousIndex,
        event.currentIndex,
      );
      this.updateTaskStatus(task, targetColumn.status);
    }
  }

  private updateTaskStatus(
    task: RemediationTask,
    newStatus: RemediationTask['status'],
  ): void {
    task.status = newStatus;
    this.api.patch(`/tasks/${task.id}`, { status: newStatus }).subscribe();
  }

  daysUntilDue(dueDate: string | null): number | null {
    if (!dueDate) return null;
    const due = new Date(dueDate);
    const now = new Date();
    const diff = Math.ceil((due.getTime() - now.getTime()) / (1000 * 60 * 60 * 24));
    return diff;
  }

  isOverdue(task: RemediationTask): boolean {
    const days = this.daysUntilDue(task.due_date);
    return days !== null && days < 0;
  }

  getDueLabel(dueDate: string | null): string {
    const days = this.daysUntilDue(dueDate);
    if (days === null) return '';
    if (days < 0) return `${Math.abs(days)}d overdue`;
    if (days === 0) return 'Due today';
    if (days === 1) return 'Due tomorrow';
    return `${days}d left`;
  }

  trackByTask(_: number, task: RemediationTask): string {
    return task.id;
  }

  trackByColumn(_: number, col: KanbanColumn): string {
    return col.id;
  }
}
