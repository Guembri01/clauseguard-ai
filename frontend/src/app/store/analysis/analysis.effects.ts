import { Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { of, switchMap, map, catchError, mergeMap, timer, takeUntil, filter, repeat } from 'rxjs';
import * as AnalysisActions from './analysis.actions';
import { ApiService } from '../../core/services/api.service';

/** NgRx effects for compliance analysis actions. */
@Injectable()
export class AnalysisEffects {
  startAnalysis$ = createEffect(() =>
    this.actions$.pipe(
      ofType(AnalysisActions.startAnalysis),
      switchMap(({ contractId, jurisdictionIds }) =>
        this.api
          .post<AnalysisActions.AnalysisRun>(`/contracts/${contractId}/analysis`, {
            jurisdiction_ids: jurisdictionIds,
          })
          .pipe(
            map((run) => AnalysisActions.startAnalysisSuccess({ run })),
            catchError((error) =>
              of(
                AnalysisActions.startAnalysisFailure({
                  error: error.error?.message ?? 'Analysis failed to start',
                }),
              ),
            ),
          ),
      ),
    ),
  );

  loadGaps$ = createEffect(() =>
    this.actions$.pipe(
      ofType(AnalysisActions.loadGaps),
      switchMap(({ contractId, runId, filters = {} }) =>
        this.api
          .get<{ items: AnalysisActions.ComplianceGap[]; total: number }>(
            `/contracts/${contractId}/analysis/${runId}/gaps`,
            filters,
          )
          .pipe(
            map((response) =>
              AnalysisActions.loadGapsSuccess({
                gaps: response.items,
                total: response.total,
              }),
            ),
            catchError((error) =>
              of(
                AnalysisActions.loadGapsFailure({
                  error: error.error?.message ?? 'Failed to load gaps',
                }),
              ),
            ),
          ),
      ),
    ),
  );

  updateGap$ = createEffect(() =>
    this.actions$.pipe(
      ofType(AnalysisActions.updateGap),
      switchMap(({ contractId, runId, gapId, updates }) =>
        this.api
          .patch<AnalysisActions.ComplianceGap>(
            `/contracts/${contractId}/analysis/${runId}/gaps/${gapId}`,
            updates,
          )
          .pipe(
            map((gap) => AnalysisActions.updateGapSuccess({ gap })),
            catchError((error) =>
              of(
                AnalysisActions.loadGapsFailure({
                  error: error.error?.message ?? 'Failed to update gap',
                }),
              ),
            ),
          ),
      ),
    ),
  );

  // Load analysis runs for a contract, then auto-load gaps from the latest completed run
  loadAnalysisRuns$ = createEffect(() =>
    this.actions$.pipe(
      ofType(AnalysisActions.loadAnalysisRuns),
      switchMap(({ contractId }) =>
        this.api
          .get<AnalysisActions.AnalysisRun[]>(`/contracts/${contractId}/analysis`)
          .pipe(
            mergeMap((runs) => {
              const actions: any[] = [AnalysisActions.loadAnalysisRunsSuccess({ runs })];
              // Auto-load gaps from the most recent completed run
              const latest = runs.find((r) => r.status === 'complete');
              if (latest) {
                actions.push(AnalysisActions.loadGaps({ contractId, runId: latest.id }));
              }
              return of(...actions);
            }),
            catchError((error) =>
              of(
                AnalysisActions.loadAnalysisRunsFailure({
                  error: error.error?.message ?? 'Failed to load analysis runs',
                }),
              ),
            ),
          ),
      ),
    ),
  );

  // After starting analysis, poll every 8s for up to 5 minutes until a run completes
  startAnalysisSuccess$ = createEffect(() =>
    this.actions$.pipe(
      ofType(AnalysisActions.startAnalysisSuccess),
      switchMap(({ run }) =>
        timer(8000, 8000).pipe(
          map(() => run.contract_id),
          takeUntil(timer(5 * 60 * 1000)), // stop polling after 5 min
        ),
      ),
      map((contractId) => AnalysisActions.loadAnalysisRuns({ contractId })),
    ),
  );

  constructor(
    private actions$: Actions,
    private api: ApiService,
  ) {}
}
