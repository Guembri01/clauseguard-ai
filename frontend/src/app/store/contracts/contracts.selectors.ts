import { createFeatureSelector, createSelector } from '@ngrx/store';
import { ContractsState, contractsAdapter } from './contracts.reducer';

export const selectContractsState = createFeatureSelector<ContractsState>('contracts');

const { selectAll, selectEntities } = contractsAdapter.getSelectors();

export const selectAllContracts = createSelector(selectContractsState, selectAll);
export const selectContractEntities = createSelector(selectContractsState, selectEntities);

export const selectContractsLoading = createSelector(
  selectContractsState,
  (state) => state.loading,
);

export const selectContractsUploading = createSelector(
  selectContractsState,
  (state) => state.uploading,
);

export const selectContractsTotal = createSelector(
  selectContractsState,
  (state) => state.total,
);

export const selectSelectedContractId = createSelector(
  selectContractsState,
  (state) => state.selectedContractId,
);

export const selectSelectedContract = createSelector(
  selectContractEntities,
  selectSelectedContractId,
  (entities, id) => (id ? (entities[id] ?? null) : null),
);
