import { createAction, props } from '@ngrx/store';

export interface ComplianceGap {
  id: string;
  analysis_run_id: string;
  clause_id: string | null;
  jurisdiction_id: string;
  jurisdiction_name: string;
  rule_id: string;
  gap_type: string;
  title?: string | null;
  risk_level: 'critical' | 'high' | 'medium' | 'low';
  gpt_explanation: string;
  original_text: string | null;
  redline_suggestion: string | null;
  status: string;
  attorney_note: string | null;
  reviewed_by: string | null;
  /** AI confidence in this finding, 0–1 (Sprint 2). */
  confidence?: number | null;
  /** AI-estimated regulatory / settlement exposure in USD (Sprint 2). */
  estimated_exposure_usd?: number | null;
  created_at: string;
}

export interface AnalysisRun {
  id: string;
  contract_id: string;
  status: string;
  jurisdictions: string[];
  jurisdiction_names?: string[];
  created_at: string;
}

export const startAnalysis = createAction(
  '[Analysis] Start Analysis',
  props<{ contractId: string; jurisdictionIds: string[] }>(),
);

export const startAnalysisSuccess = createAction(
  '[Analysis] Start Analysis Success',
  props<{ run: AnalysisRun }>(),
);

export const startAnalysisFailure = createAction(
  '[Analysis] Start Analysis Failure',
  props<{ error: string }>(),
);

export const loadGaps = createAction(
  '[Analysis] Load Gaps',
  props<{ contractId: string; runId: string; filters?: Record<string, string> }>(),
);

export const loadGapsSuccess = createAction(
  '[Analysis] Load Gaps Success',
  props<{ gaps: ComplianceGap[]; total: number }>(),
);

export const loadGapsFailure = createAction(
  '[Analysis] Load Gaps Failure',
  props<{ error: string }>(),
);

export const loadAnalysisRuns = createAction(
  '[Analysis] Load Analysis Runs',
  props<{ contractId: string }>(),
);

export const loadAnalysisRunsSuccess = createAction(
  '[Analysis] Load Analysis Runs Success',
  props<{ runs: AnalysisRun[] }>(),
);

export const loadAnalysisRunsFailure = createAction(
  '[Analysis] Load Analysis Runs Failure',
  props<{ error: string }>(),
);

export const updateGap = createAction(
  '[Analysis] Update Gap',
  props<{
    contractId: string;
    runId: string;
    gapId: string;
    updates: { status?: string; attorney_note?: string };
  }>(),
);

export const updateGapSuccess = createAction(
  '[Analysis] Update Gap Success',
  props<{ gap: ComplianceGap }>(),
);
