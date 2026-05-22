import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

/**
 * ClauseTypeBadgeComponent — styled badge showing a clause classification.
 */
@Component({
  selector: 'app-clause-type-badge',
  standalone: true,
  imports: [CommonModule],
  template: `
    <span class="inline-flex items-center px-2.5 py-0.5 rounded-md text-[11px] font-semibold tracking-wide"
          style="background:rgba(99,102,241,0.15);color:#A5B4FC;border:1px solid rgba(99,102,241,0.3);">
      {{ displayLabel }}
    </span>
  `,
})
export class ClauseTypeBadgeComponent {
  @Input() clauseType: string = 'other';

  private static readonly ACRONYMS = new Set(['sla', 'dpa', 'nda', 'msa', 'baa', 'gdpr', 'hipaa', 'sox', 'ccpa', 'dora']);

  get displayLabel(): string {
    const raw = (this.clauseType ?? 'other').toLowerCase();
    if (ClauseTypeBadgeComponent.ACRONYMS.has(raw)) return raw.toUpperCase();
    return raw.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
  }
}
