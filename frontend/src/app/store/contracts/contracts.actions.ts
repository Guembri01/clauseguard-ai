import { createAction, props } from '@ngrx/store';

export interface Contract {
  id: string;
  org_id: string;
  title: string;
  vendor_name: string | null;
  contract_type: string;
  status: string;
  compliance_score_avg: number | null;
  blob_url: string;
  file_size_bytes: number;
  sha256_hash: string;
  current_version: number;
  uploaded_by: string;
  created_at: string;
  updated_at: string;
}

export interface ContractListResponse {
  items: Contract[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}

export const loadContracts = createAction(
  '[Contracts] Load Contracts',
  props<{ page?: number; pageSize?: number; status?: string }>(),
);

export const loadContractsSuccess = createAction(
  '[Contracts] Load Contracts Success',
  props<{ response: ContractListResponse }>(),
);

export const loadContractsFailure = createAction(
  '[Contracts] Load Contracts Failure',
  props<{ error: string }>(),
);

export const uploadContract = createAction(
  '[Contracts] Upload Contract',
  props<{ formData: FormData }>(),
);

export const uploadContractSuccess = createAction(
  '[Contracts] Upload Contract Success',
  props<{ contract: Contract }>(),
);

export const uploadContractFailure = createAction(
  '[Contracts] Upload Contract Failure',
  props<{ error: string }>(),
);

export const setSelectedContract = createAction(
  '[Contracts] Set Selected Contract',
  props<{ contractId: string }>(),
);

export const deleteContract = createAction(
  '[Contracts] Delete Contract',
  props<{ contractId: string }>(),
);

export const deleteContractSuccess = createAction(
  '[Contracts] Delete Contract Success',
  props<{ contractId: string }>(),
);
