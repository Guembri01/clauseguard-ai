import { ActionReducerMap } from '@ngrx/store';
import { AuthState, authReducer } from './auth/auth.reducer';
import { ContractsState, contractsReducer } from './contracts/contracts.reducer';
import { AnalysisState, analysisReducer } from './analysis/analysis.reducer';

/** Global application state shape. */
export interface AppState {
  auth: AuthState;
  contracts: ContractsState;
  analysis: AnalysisState;
}

/** Root reducer map. */
export const appReducers: ActionReducerMap<AppState> = {
  auth: authReducer,
  contracts: contractsReducer,
  analysis: analysisReducer,
};
