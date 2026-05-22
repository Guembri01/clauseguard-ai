import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

/**
 * StatusChipComponent — small chip showing a status string with contextual color.
 */
@Component({
  selector: 'app-status-chip',
  standalone: true,
  imports: [CommonModule],
  template: `
    <span
      class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold uppercase tracking-wider"
      [style.background]="tone.bg"
      [style.color]="tone.fg"
      [style.border]="'1px solid ' + tone.border"
      [style.box-shadow]="tone.glow"
    >
      <span class="w-1.5 h-1.5 rounded-full"
            [style.background]="tone.fg"
            [style.box-shadow]="'0 0 4px ' + tone.fg"
            [class.cg-ai-pulse]="tone.pulse">
      </span>
      {{ displayLabel }}
    </span>
  `,
})
export class StatusChipComponent {
  @Input() status: string = '';

  private static readonly LABELS: Record<string, string> = {
    uploaded: 'Uploaded',
    pending: 'Pending',
    ocr_processing: 'OCR Processing',
    analysis_running: 'Analysis Running',
    running: 'Running',
    in_progress: 'In Progress',
    ocr_complete: 'OCR Complete',
    analysis_complete: 'Analysis Complete',
    complete: 'Complete',
    in_review: 'In Review',
    failed: 'Failed',
    deleted: 'Deleted',
    overdue: 'Overdue',
    accepted: 'Accepted',
    rejected: 'Rejected',
    remediated: 'Remediated',
    open: 'Open',
    active: 'Active',
    inactive: 'Inactive',
  };

  get displayLabel(): string {
    const s = this.status?.toLowerCase() ?? '';
    return StatusChipComponent.LABELS[s] ?? this.status;
  }

  /** Resolve color tokens directly so we can light the chip with brand glow on dark surfaces. */
  get tone(): { bg: string; fg: string; border: string; glow: string; pulse: boolean } {
    const s = this.status?.toLowerCase() ?? '';
    if (['ocr_processing', 'analysis_running', 'running', 'in_progress'].includes(s)) {
      return { bg: 'rgba(56,189,248,0.12)', fg: '#38BDF8', border: 'rgba(56,189,248,0.3)', glow: '0 0 12px rgba(56,189,248,0.25)', pulse: true };
    }
    if (['ocr_complete', 'analysis_complete', 'complete', 'remediated', 'accepted'].includes(s)) {
      return { bg: 'rgba(52,211,153,0.12)', fg: '#34D399', border: 'rgba(52,211,153,0.3)', glow: '0 0 12px rgba(52,211,153,0.25)', pulse: false };
    }
    if (['in_review', 'open'].includes(s)) {
      return { bg: 'rgba(168,85,247,0.12)', fg: '#A78BFA', border: 'rgba(168,85,247,0.3)', glow: '0 0 12px rgba(168,85,247,0.25)', pulse: false };
    }
    if (['failed', 'deleted', 'overdue', 'rejected'].includes(s)) {
      return { bg: 'rgba(244,63,94,0.12)', fg: '#F43F5E', border: 'rgba(244,63,94,0.3)', glow: '0 0 12px rgba(244,63,94,0.25)', pulse: false };
    }
    if (['inactive'].includes(s)) {
      return { bg: 'rgba(255,255,255,0.04)', fg: '#8B8FB5', border: 'rgba(255,255,255,0.08)', glow: 'none', pulse: false };
    }
    /* default — uploaded / pending / active */
    return { bg: 'rgba(99,102,241,0.12)', fg: '#818CF8', border: 'rgba(99,102,241,0.3)', glow: '0 0 12px rgba(99,102,241,0.25)', pulse: false };
  }
}
