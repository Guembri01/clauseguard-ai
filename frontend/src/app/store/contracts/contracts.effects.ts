import { Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { of, switchMap, map, catchError } from 'rxjs';
import * as ContractsActions from './contracts.actions';
import { ApiService } from '../../core/services/api.service';

/** NgRx effects for contract actions. */
@Injectable()
export class ContractsEffects {
  loadContracts$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ContractsActions.loadContracts),
      switchMap(({ page = 1, pageSize = 20, status }) => {
        const params: Record<string, string | number | boolean> = {
          page,
          page_size: pageSize,
        };
        if (status) params['status'] = status;
        return this.api
          .get<ContractsActions.ContractListResponse>('/contracts', params)
          .pipe(
            map((response) => ContractsActions.loadContractsSuccess({ response })),
            catchError((error) =>
              of(
                ContractsActions.loadContractsFailure({
                  error: error.error?.message ?? 'Failed to load contracts',
                }),
              ),
            ),
          );
      }),
    ),
  );

  uploadContract$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ContractsActions.uploadContract),
      switchMap(({ formData }) =>
        this.api.upload<ContractsActions.Contract>('/contracts', formData).pipe(
          map((contract) => ContractsActions.uploadContractSuccess({ contract })),
          catchError((error) =>
            of(
              ContractsActions.uploadContractFailure({
                error: error.error?.message ?? 'Upload failed',
              }),
            ),
          ),
        ),
      ),
    ),
  );

  deleteContract$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ContractsActions.deleteContract),
      switchMap(({ contractId }) =>
        this.api.delete<void>(`/contracts/${contractId}`).pipe(
          map(() => ContractsActions.deleteContractSuccess({ contractId })),
          catchError((error) =>
            of(
              ContractsActions.loadContractsFailure({
                error: error.error?.message ?? 'Delete failed',
              }),
            ),
          ),
        ),
      ),
    ),
  );

  constructor(
    private actions$: Actions,
    private api: ApiService,
  ) {}
}
