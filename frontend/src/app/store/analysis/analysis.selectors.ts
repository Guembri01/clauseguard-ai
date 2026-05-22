import { createFeatureSelector, createSelector } from '@ngrx/store';
import { AnalysisState } from './analysis.reducer';

export const selectAnalysisState = createFeatureSelector<AnalysisState>('analysis');

export const selectCurrentRun = createSelector(
  selectAnalysisState,
  (state) => state.currentRun,
);

export const selectGaps = createSelector(
  selectAnalysisState,
  (state) => state.gaps,
);

export const selectGapsByRisk = (riskLevel: string) =>
  createSelector(selectGaps, (gaps) => gaps.filter((g) => g.risk_level === riskLevel));

export const selectCriticalGaps = createSelector(selectGaps, (gaps) =>
  gaps.filter((g) => g.risk_level === 'critical'),
);

export const selectHighGaps = createSelector(selectGaps, (gaps) =>
  gaps.filter((g) => g.risk_level === 'high'),
);

export const selectTotalGaps = createSelector(
  selectAnalysisState,
  (state) => state.totalGaps,
);

export const selectAnalysisLoading = createSelector(
  selectAnalysisState,
  (state) => state.loading,
);
