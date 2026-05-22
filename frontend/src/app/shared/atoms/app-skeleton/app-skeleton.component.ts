import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

/** AppSkeletonComponent — animated skeleton placeholder for loading states. */
@Component({
  selector: 'app-skeleton',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div
      class="animate-pulse bg-slate-200 rounded"
      [style.width]="width"
      [style.height]="height"
    ></div>
  `,
})
export class AppSkeletonComponent {
  @Input() width: string = '100%';
  @Input() height: string = '16px';
}
