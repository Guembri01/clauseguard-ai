import { Component, Input, OnChanges, ElementRef, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';

/**
 * ComplianceScoreComponent — SVG circular gauge showing a compliance percentage.
 *
 * Color interpolation: 0-40% red, 41-70% yellow/orange, 71-100% green.
 */
@Component({
  selector: 'app-compliance-score',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="flex flex-col items-center gap-1 relative">
      <!-- Soft halo behind the gauge (only on hero sizes) -->
      <div *ngIf="size >= 120"
           class="absolute inset-0 pointer-events-none"
           style="filter:blur(20px);opacity:.45;z-index:0;"
           [style.background]="'radial-gradient(circle, ' + scoreColor + '55 0%, transparent 70%)'">
      </div>

      <svg [attr.width]="size" [attr.height]="size"
           [attr.viewBox]="'0 0 ' + size + ' ' + size"
           style="position:relative;z-index:1;">
        <defs>
          <linearGradient [attr.id]="'cg-score-grad-' + uid" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%"   [attr.stop-color]="scoreColor" />
            <stop offset="100%" [attr.stop-color]="scoreColorEnd" />
          </linearGradient>
          <filter [attr.id]="'cg-score-glow-' + uid" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="2" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        <!-- Background ring -->
        <circle
          [attr.cx]="center"
          [attr.cy]="center"
          [attr.r]="radius"
          fill="none"
          stroke="rgba(255,255,255,0.08)"
          [attr.stroke-width]="strokeWidth"
        />
        <!-- Score arc with gradient + glow -->
        <circle
          [attr.cx]="center"
          [attr.cy]="center"
          [attr.r]="radius"
          fill="none"
          [attr.stroke]="'url(#cg-score-grad-' + uid + ')'"
          [attr.stroke-width]="strokeWidth"
          stroke-linecap="round"
          [attr.stroke-dasharray]="circumference"
          [attr.stroke-dashoffset]="dashOffset"
          [attr.transform]="'rotate(-90 ' + center + ' ' + center + ')'"
          [attr.filter]="size >= 120 ? 'url(#cg-score-glow-' + uid + ')' : null"
          style="transition: stroke-dashoffset 0.8s cubic-bezier(0.22, 1, 0.36, 1);"
        />
        <!-- Score text -->
        <text
          [attr.x]="center"
          [attr.y]="center + 6"
          text-anchor="middle"
          class="font-bold"
          [attr.font-size]="fontSize"
          [attr.fill]="scoreColor"
          style="font-family:var(--cg-font-display);letter-spacing:-0.02em;"
        >
          {{ displayScore }}%
        </text>
      </svg>
      <span *ngIf="jurisdiction"
            class="text-xs text-center max-w-[80px] truncate"
            style="color:var(--cg-text-3);">
        {{ jurisdiction }}
      </span>
    </div>
  `,
})
export class ComplianceScoreComponent implements OnChanges {
  @Input() score: number = 0;
  @Input() jurisdiction?: string;
  @Input() size: number = 80;

  readonly strokeWidth = 8;
  /** Unique id per instance — required so SVG <defs> gradients don't collide across the page. */
  readonly uid = Math.random().toString(36).slice(2, 9);

  /** Normalised 0-100 score — auto-detects when backend sends 0-1 fractions. */
  private get normalisedScore(): number {
    const s = Number(this.score) || 0;
    return s > 0 && s <= 1 ? s * 100 : s;
  }

  get center(): number { return this.size / 2; }
  get radius(): number { return (this.size - this.strokeWidth) / 2; }
  get circumference(): number { return 2 * Math.PI * this.radius; }
  get dashOffset(): number {
    const pct = Math.max(0, Math.min(100, this.normalisedScore));
    return this.circumference * (1 - pct / 100);
  }
  get displayScore(): string {
    return (Math.round(this.normalisedScore * 10) / 10).toFixed(1);
  }
  get fontSize(): number { return this.size * 0.22; }

  get scoreColor(): string {
    const pct = this.normalisedScore;
    if (pct >= 71) return '#34D399';   // emerald (matches --cg-low / success)
    if (pct >= 41) return '#F59E0B';   // amber  (--cg-medium)
    return '#F43F5E';                  // ruby   (--cg-critical)
  }

  /** Slightly darker end-stop for the linear gradient on the arc. */
  get scoreColorEnd(): string {
    const pct = this.normalisedScore;
    if (pct >= 71) return '#10B981';
    if (pct >= 41) return '#D97706';
    return '#BE123C';
  }

  ngOnChanges(): void {}
}
