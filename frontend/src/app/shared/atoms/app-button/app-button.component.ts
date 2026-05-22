import { Component, Input, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';

export type ButtonVariant = 'primary' | 'secondary' | 'danger' | 'ghost';

/** AppButtonComponent — styled button with loading state and variants. */
@Component({
  selector: 'app-button',
  standalone: true,
  imports: [CommonModule, MatProgressSpinnerModule],
  template: `
    <button
      [type]="type"
      [disabled]="disabled || loading"
      class="inline-flex items-center justify-center gap-2 px-5 py-2 rounded-full font-medium text-sm transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed"
      [ngClass]="variantClasses"
      (click)="clicked.emit($event)"
    >
      <mat-spinner *ngIf="loading" [diameter]="16" class="opacity-70"></mat-spinner>
      <ng-content></ng-content>
    </button>
  `,
})
export class AppButtonComponent {
  @Input() variant: ButtonVariant = 'primary';
  @Input() loading: boolean = false;
  @Input() disabled: boolean = false;
  @Input() type: 'button' | 'submit' | 'reset' = 'button';
  @Output() clicked = new EventEmitter<MouseEvent>();

  get variantClasses(): Record<string, boolean> {
    return {
      'bg-indigo-600 text-white hover:bg-indigo-700 focus:ring-indigo-500': this.variant === 'primary',
      'bg-white text-slate-700 border border-slate-300 hover:bg-slate-50 focus:ring-slate-400': this.variant === 'secondary',
      'bg-red-600 text-white hover:bg-red-700 focus:ring-red-500': this.variant === 'danger',
      'text-slate-600 hover:bg-slate-100 focus:ring-slate-400': this.variant === 'ghost',
    };
  }
}
