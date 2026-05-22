import { Component, Input } from '@angular/core';
import { CommonModule, DecimalPipe } from '@angular/common';

/** ComplianceMeterComponent — horizontal bar showing compliance percentage. */
@Component({
  selector: 'app-compliance-meter',
  standalone: true,
  imports: [CommonModule, DecimalPipe],
  template: `
    <div class="space-y-1">
      <div class="flex justify-between text-xs">
        <span class="text-slate-600">{{ label }}</span>
        <span [ngClass]="scoreTextClass" class="font-semibold">{{ score | number:'1.1-1' }}%</span>
      </div>
      <div class="h-2 bg-slate-100 rounded-full overflow-hidden">
        <div
          class="h-full rounded-full transition-all duration-700"
          [ngClass]="barClass"
          [style.width.%]="score"
        ></div>
      </div>
    </div>
  `,
})
export class ComplianceMeterComponent {
  @Input() score: number = 0;
  @Input() label: string = '';

  get barClass(): string {
    if (this.score >= 71) return 'bg-green-500';
    if (this.score >= 41) return 'bg-yellow-500';
    return 'bg-red-500';
  }

  get scoreTextClass(): string {
    if (this.score >= 71) return 'text-green-600';
    if (this.score >= 41) return 'text-yellow-600';
    return 'text-red-600';
  }
}
