import { Component, OnInit } from '@angular/core';
import { Store } from '@ngrx/store';
import { Observable } from 'rxjs';
import { Router } from '@angular/router';
import { AppState } from '../../../store/app.state';
import * as ContractsActions from '../../../store/contracts/contracts.actions';
import {
  selectAllContracts,
  selectContractsLoading,
  selectContractsTotal,
} from '../../../store/contracts/contracts.selectors';
import { Contract } from '../../../store/contracts/contracts.actions';

/** ContractListComponent — paginated, filterable contract portfolio grid. */
@Component({
  selector: 'app-contract-list',
  templateUrl: './contract-list.component.html',
  styleUrls: ['./contract-list.component.scss'],
})
export class ContractListComponent implements OnInit {
  contracts$: Observable<Contract[]> = this.store.select(selectAllContracts);
  loading$: Observable<boolean> = this.store.select(selectContractsLoading);
  total$: Observable<number> = this.store.select(selectContractsTotal);

  displayedColumns = ['title', 'vendor', 'type', 'status', 'score', 'created', 'actions'];
  page = 1;
  pageSize = 20;

  constructor(
    private store: Store<AppState>,
    private router: Router,
  ) {}

  ngOnInit(): void {
    this.loadContracts();
  }

  loadContracts(status?: string): void {
    this.store.dispatch(
      ContractsActions.loadContracts({ page: this.page, pageSize: this.pageSize, status }),
    );
  }

  viewContract(id: string): void {
    this.store.dispatch(ContractsActions.setSelectedContract({ contractId: id }));
    this.router.navigate(['/contracts', id]);
  }

  deleteContract(id: string, event: Event): void {
    event.stopPropagation();
    if (confirm('Are you sure you want to delete this contract?')) {
      this.store.dispatch(ContractsActions.deleteContract({ contractId: id }));
    }
  }

  formatFileSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1048576).toFixed(1)} MB`;
  }
}
