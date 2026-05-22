import { createReducer, on } from '@ngrx/store';
import * as AnalysisActions from './analysis.actions';
import { ComplianceGap, AnalysisRun } from './analysis.actions';

export type { ComplianceGap, AnalysisRun };

export interface AnalysisState {
  currentRun: AnalysisRun | null;
  runs: AnalysisRun[];
  gaps: ComplianceGap[];
  loading: boolean;
  error: string | null;
  totalGaps: number;
}

const initialState: AnalysisState = {
  currentRun: null,
  runs: [],
  gaps: [],
  loading: false,
  error: null,
  totalGaps: 0,
};

export const analysisReducer = createReducer(
  initialState,

  on(AnalysisActions.startAnalysis, (state) => ({ ...state, loading: true, error: null })),

  on(AnalysisActions.startAnalysisSuccess, (state, { run }) => ({
    ...state,
    loading: false,
    currentRun: run,
    gaps: [],
    totalGaps: 0,
  })),

  on(AnalysisActions.startAnalysisFailure, (state, { error }) => ({
    ...state,
    loading: false,
    error,
  })),

  on(AnalysisActions.loadGaps, (state) => ({ ...state, loading: true })),

  on(AnalysisActions.loadGapsSuccess, (state, { gaps, total }) => ({
    ...state,
    loading: false,
    gaps,
    totalGaps: total,
  })),

  on(AnalysisActions.loadGapsFailure, (state, { error }) => ({
    ...state,
    loading: false,
    error,
  })),

  on(AnalysisActions.updateGapSuccess, (state, { gap }) => ({
    ...state,
    gaps: state.gaps.map((g) => (g.id === gap.id ? gap : g)),
  })),

  on(AnalysisActions.loadAnalysisRuns, (state) => ({ ...state, loading: true })),

  on(AnalysisActions.loadAnalysisRunsSuccess, (state, { runs }) => ({
    ...state,
    loading: false,
    runs,
    currentRun: runs.find((r) => r.status === 'complete') ?? state.currentRun,
  })),

  on(AnalysisActions.loadAnalysisRunsFailure, (state, { error }) => ({
    ...state,
    loading: false,
    error,
  })),
);
