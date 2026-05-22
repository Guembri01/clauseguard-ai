import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

/** ProgressRingComponent — small SVG progress ring indicator. */
@Component({
  selector: 'app-progress-ring',
  standalone: true,
  imports: [CommonModule],
  template: `
    <svg [attr.width]="size" [attr.height]="size" viewBox="0 0 36 36">
      <path class="text-slate-200" stroke="currentColor" stroke-width="3.8"
        fill="none" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"/>
      <path [attr.stroke]="color" stroke-width="3.8" fill="none"
        stroke-linecap="round"
        [attr.stroke-dasharray]="dashArray"
        d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
        style="transition: stroke-dasharray 0.5s ease;"/>
    </svg>
  `,
})
export class ProgressRingComponent {
  @Input() progress: number = 0;
  @Input() size: number = 36;
  @Input() color: string = '#6366f1';

  get dashArray(): string {
    const pct = Math.max(0, Math.min(100, this.progress));
    return `${pct}, 100`;
  }
}
