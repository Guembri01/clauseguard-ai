import { Component, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { Store } from '@ngrx/store';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';
import { AppState } from '../../../store/app.state';
import * as AnalysisActions from '../../../store/analysis/analysis.actions';
import { selectGaps } from '../../../store/analysis/analysis.selectors';
import { ComplianceGap } from '../../../store/analysis/analysis.actions';

@Component({
  selector: 'app-redline-review',
  templateUrl: './redline-review.component.html',
  styleUrls: ['./redline-review.component.scss'],
})
export class RedlineReviewComponent implements OnInit {
  gap$!: Observable<ComplianceGap | undefined>;

  contractId = '';
  runId = '';
  gapId = '';
  attorneyNote = '';
  saving = false;

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private store: Store<AppState>,
  ) {}

  ngOnInit(): void {
    this.contractId = this.route.snapshot.paramMap.get('contractId') ?? '';
    this.runId = this.route.snapshot.paramMap.get('runId') ?? '';
    this.gapId = this.route.snapshot.paramMap.get('gapId') ?? '';

    this.store.dispatch(
      AnalysisActions.loadGaps({ contractId: this.contractId, runId: this.runId }),
    );

    this.gap$ = this.store.select(selectGaps).pipe(
      map((gaps) => gaps.find((g) => g.id === this.gapId)),
    );
  }

  acceptRedline(gap: ComplianceGap): void {
    this.saving = true;
    this.store.dispatch(
      AnalysisActions.updateGap({
        contractId: this.contractId,
        runId: this.runId,
        gapId: this.gapId,
        updates: {
          status: 'accepted',
          attorney_note: this.attorneyNote || gap.attorney_note || undefined,
        },
      }),
    );
    setTimeout(() => {
      this.saving = false;
      this.goBack();
    }, 800);
  }

  markRemediated(): void {
    this.store.dispatch(
      AnalysisActions.updateGap({
        contractId: this.contractId,
        runId: this.runId,
        gapId: this.gapId,
        updates: { status: 'remediated' },
      }),
    );
    this.goBack();
  }

  goBack(): void {
    this.router.navigate(['/compliance/gaps', this.contractId, this.runId]);
  }
}
