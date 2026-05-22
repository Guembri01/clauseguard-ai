import { Component, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { Store } from '@ngrx/store';
import { Observable, combineLatest } from 'rxjs';
import { map } from 'rxjs/operators';
import { AppState } from '../../../store/app.state';
import * as AnalysisActions from '../../../store/analysis/analysis.actions';
import {
  selectGaps,
  selectAnalysisLoading,
  selectCurrentRun,
} from '../../../store/analysis/analysis.selectors';
import { ComplianceGap } from '../../../store/analysis/analysis.actions';

@Component({
  selector: 'app-gap-analysis',
  templateUrl: './gap-analysis.component.html',
  styleUrls: ['./gap-analysis.component.scss'],
})
export class GapAnalysisComponent implements OnInit {
  gaps$: Observable<ComplianceGap[]> = this.store.select(selectGaps);
  loading$: Observable<boolean> = this.store.select(selectAnalysisLoading);
  currentRun$ = this.store.select(selectCurrentRun);
  filteredGaps$!: Observable<ComplianceGap[]>;

  contractId = '';
  runId = '';
  filterRisk = '';
  filterStatus = '';
  expandedGapId: string | null = null;

  riskLevels = ['critical', 'high', 'medium', 'low'];
  statusOptions = ['open', 'accepted', 'remediated', 'false_positive'];

  constructor(
    private store: Store<AppState>,
    private route: ActivatedRoute,
    private router: Router,
  ) {}

  ngOnInit(): void {
    this.contractId = this.route.snapshot.paramMap.get('contractId') ?? '';
    this.runId = this.route.snapshot.paramMap.get('runId') ?? '';

    if (this.contractId && this.runId) {
      this.store.dispatch(
        AnalysisActions.loadGaps({ contractId: this.contractId, runId: this.runId }),
      );
    }

    this.filteredGaps$ = combineLatest([this.gaps$, this.route.queryParams]).pipe(
      map(([gaps, params]) => {
        const risk = params['risk_level'] ?? '';
        const status = params['status'] ?? '';
        return gaps.filter((g) => {
          const matchRisk = !risk || g.risk_level === risk;
          const matchStatus = !status || g.status === status;
          return matchRisk && matchStatus;
        });
      }),
    );
  }

  applyFilter(): void {
    this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        risk_level: this.filterRisk || null,
        status: this.filterStatus || null,
      },
      queryParamsHandling: 'merge',
    });
  }

  clearFilters(): void {
    this.filterRisk = '';
    this.filterStatus = '';
    this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { risk_level: null, status: null },
      queryParamsHandling: 'merge',
    });
  }

  toggleExpand(gapId: string): void {
    this.expandedGapId = this.expandedGapId === gapId ? null : gapId;
  }

  acceptGap(gap: ComplianceGap): void {
    this.store.dispatch(
      AnalysisActions.updateGap({
        contractId: this.contractId,
        runId: this.runId,
        gapId: gap.id,
        updates: { status: 'accepted' },
      }),
    );
  }

  markFalsePositive(gap: ComplianceGap): void {
    this.store.dispatch(
      AnalysisActions.updateGap({
        contractId: this.contractId,
        runId: this.runId,
        gapId: gap.id,
        updates: { status: 'false_positive' },
      }),
    );
  }

  openRedline(gap: ComplianceGap): void {
    this.router.navigate(['/compliance/redline', this.contractId, this.runId, gap.id]);
  }

  trackByGap(_: number, gap: ComplianceGap): string {
    return gap.id;
  }
}
