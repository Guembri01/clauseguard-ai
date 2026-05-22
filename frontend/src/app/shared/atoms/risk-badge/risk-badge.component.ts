import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

export type RiskLevel = 'critical' | 'high' | 'medium' | 'low';

/**
 * RiskBadgeComponent — color-coded pill badge for compliance gap severity.
 *
 * Colors: critical=red-600, high=orange-500, medium=yellow-500, low=green-500
 */
@Component({
  selector: 'app-risk-badge',
  standalone: true,
  imports: [CommonModule],
  template: `
    <span
      class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold uppercase tracking-[0.1em]"
      [style.background]="tone.bg"
      [style.color]="tone.fg"
      [style.border]="'1px solid ' + tone.border"
      [style.box-shadow]="tone.glow"
    >
      <span class="w-1.5 h-1.5 rounded-full"
            [style.background]="tone.fg"
            [style.box-shadow]="'0 0 6px ' + tone.fg"></span>
      {{ level }}
    </span>
  `,
})
export class RiskBadgeComponent {
  @Input() level: RiskLevel = 'low';

  get tone(): { bg: string; fg: string; border: string; glow: string } {
    switch (this.level) {
      case 'critical': return { bg: 'rgba(244,63,94,0.15)', fg: '#F43F5E', border: 'rgba(244,63,94,0.4)', glow: '0 0 14px rgba(244,63,94,0.35)' };
      case 'high':     return { bg: 'rgba(251,146,60,0.15)', fg: '#FB923C', border: 'rgba(251,146,60,0.4)', glow: '0 0 12px rgba(251,146,60,0.25)' };
      case 'medium':   return { bg: 'rgba(245,158,11,0.15)', fg: '#F59E0B', border: 'rgba(245,158,11,0.4)', glow: 'none' };
      case 'low':
      default:         return { bg: 'rgba(52,211,153,0.15)', fg: '#34D399', border: 'rgba(52,211,153,0.4)', glow: '0 0 12px rgba(52,211,153,0.25)' };
    }
  }
}
