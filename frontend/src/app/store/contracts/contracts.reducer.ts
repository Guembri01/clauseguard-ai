import { createReducer, on } from '@ngrx/store';
import { createEntityAdapter, EntityAdapter, EntityState } from '@ngrx/entity';
import * as ContractsActions from './contracts.actions';
import { Contract } from './contracts.actions';

export interface ContractsState extends EntityState<Contract> {
  loading: boolean;
  uploading: boolean;
  error: string | null;
  selectedContractId: string | null;
  total: number;
  page: number;
  pageSize: number;
  hasNext: boolean;
}

export const contractsAdapter: EntityAdapter<Contract> = createEntityAdapter<Contract>();

const initialState: ContractsState = contractsAdapter.getInitialState({
  loading: false,
  uploading: false,
  error: null,
  selectedContractId: null,
  total: 0,
  page: 1,
  pageSize: 20,
  hasNext: false,
});

export const contractsReducer = createReducer(
  initialState,

  on(ContractsActions.loadContracts, (state) => ({ ...state, loading: true, error: null })),

  on(ContractsActions.loadContractsSuccess, (state, { response }) =>
    contractsAdapter.setAll(response.items, {
      ...state,
      loading: false,
      total: response.total,
      page: response.page,
      pageSize: response.page_size,
      hasNext: response.has_next,
    }),
  ),

  on(ContractsActions.loadContractsFailure, (state, { error }) => ({
    ...state,
    loading: false,
    error,
  })),

  on(ContractsActions.uploadContract, (state) => ({ ...state, uploading: true, error: null })),

  on(ContractsActions.uploadContractSuccess, (state, { contract }) =>
    contractsAdapter.addOne(contract, {
      ...state,
      uploading: false,
      total: state.total + 1,
    }),
  ),

  on(ContractsActions.uploadContractFailure, (state, { error }) => ({
    ...state,
    uploading: false,
    error,
  })),

  on(ContractsActions.setSelectedContract, (state, { contractId }) => ({
    ...state,
    selectedContractId: contractId,
  })),

  on(ContractsActions.deleteContractSuccess, (state, { contractId }) =>
    contractsAdapter.removeOne(contractId, {
      ...state,
      total: Math.max(0, state.total - 1),
    }),
  ),
);
