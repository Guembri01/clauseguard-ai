import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

/**
 * JurisdictionTagComponent — small tag showing jurisdiction name.
 */
@Component({
  selector: 'app-jurisdiction-tag',
  standalone: true,
  imports: [CommonModule],
  template: `
    <span class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-purple-50 text-purple-700 border border-purple-200">
      {{ jurisdiction || name }}
    </span>
  `,
})
export class JurisdictionTagComponent {
  @Input() name: string = '';
  @Input() jurisdiction: string = '';
}
