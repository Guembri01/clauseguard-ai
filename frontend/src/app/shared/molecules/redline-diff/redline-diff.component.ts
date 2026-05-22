import { Component, Input, OnChanges } from '@angular/core';
import { CommonModule } from '@angular/common';

interface DiffSegment {
  text: string;
  type: 'equal' | 'delete' | 'insert';
}

/**
 * RedlineDiffComponent — side-by-side character-level diff of original vs. suggested clause.
 *
 * Deleted text appears in red with strikethrough; inserted text appears in green.
 */
@Component({
  selector: 'app-redline-diff',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="grid grid-cols-2 gap-4 text-sm font-mono">
      <!-- Original -->
      <div class="rounded-lg border border-red-200 bg-red-50 p-4 overflow-auto max-h-64">
        <div class="text-xs font-semibold text-red-600 mb-2 uppercase tracking-wide">Original</div>
        <p class="leading-relaxed whitespace-pre-wrap">
          <ng-container *ngFor="let seg of segments">
            <span *ngIf="seg.type === 'equal'">{{ seg.text }}</span>
            <span *ngIf="seg.type === 'delete'" class="redline-deleted">{{ seg.text }}</span>
          </ng-container>
        </p>
      </div>
      <!-- Suggested -->
      <div class="rounded-lg border border-green-200 bg-green-50 p-4 overflow-auto max-h-64">
        <div class="text-xs font-semibold text-green-600 mb-2 uppercase tracking-wide">Suggested Revision</div>
        <p class="leading-relaxed whitespace-pre-wrap">
          <ng-container *ngFor="let seg of segments">
            <span *ngIf="seg.type === 'equal'">{{ seg.text }}</span>
            <span *ngIf="seg.type === 'insert'" class="redline-inserted">{{ seg.text }}</span>
          </ng-container>
        </p>
      </div>
    </div>
    <p class="text-xs text-slate-400 mt-2 italic">
      This suggestion is for review purposes only and does not constitute legal advice.
    </p>
  `,
})
export class RedlineDiffComponent implements OnChanges {
  @Input() original: string = '';
  @Input() suggested: string = '';
  @Input() revised: string = '';

  segments: DiffSegment[] = [];

  ngOnChanges(): void {
    this.segments = this.computeDiff(this.original, this.revised || this.suggested);
  }

  /**
   * Simple word-level diff algorithm (LCS-based).
   * Produces segments with type 'equal', 'delete', or 'insert'.
   */
  private computeDiff(orig: string, sugg: string): DiffSegment[] {
    const origWords = orig.split(/(\s+)/);
    const suggWords = sugg.split(/(\s+)/);
    const result: DiffSegment[] = [];

    // Build LCS table
    const m = origWords.length;
    const n = suggWords.length;
    const dp: number[][] = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));

    for (let i = 1; i <= m; i++) {
      for (let j = 1; j <= n; j++) {
        if (origWords[i - 1] === suggWords[j - 1]) {
          dp[i][j] = dp[i - 1][j - 1] + 1;
        } else {
          dp[i][j] = Math.max(dp[i - 1][j], dp[i][j - 1]);
        }
      }
    }

    // Backtrack to produce diff
    const trace: DiffSegment[] = [];
    let i = m, j = n;
    while (i > 0 || j > 0) {
      if (i > 0 && j > 0 && origWords[i - 1] === suggWords[j - 1]) {
        trace.unshift({ text: origWords[i - 1], type: 'equal' });
        i--;
        j--;
      } else if (j > 0 && (i === 0 || dp[i][j - 1] >= dp[i - 1][j])) {
        trace.unshift({ text: suggWords[j - 1], type: 'insert' });
        j--;
      } else {
        trace.unshift({ text: origWords[i - 1], type: 'delete' });
        i--;
      }
    }

    return trace;
  }
}
