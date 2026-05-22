import { Component, OnInit } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ApiService } from '../../../core/services/api.service';

export interface Jurisdiction {
  id: string;
  name: string;
  code: string;
  region: string;
  is_active: boolean;
  rule_count: number;
}

@Component({
  selector: 'app-jurisdiction-library',
  templateUrl: './jurisdiction-library.component.html',
  styleUrls: ['./jurisdiction-library.component.scss'],
})
export class JurisdictionLibraryComponent implements OnInit {
  jurisdictions: Jurisdiction[] = [];
  loading = true;
  searchTerm = '';

  displayedColumns = ['name', 'code', 'region', 'rules', 'status', 'actions'];

  constructor(
    private api: ApiService,
    private dialog: MatDialog,
    private snackBar: MatSnackBar,
  ) {}

  ngOnInit(): void {
    this.loadJurisdictions();
  }

  loadJurisdictions(): void {
    this.loading = true;
    this.api.get<{ items: Jurisdiction[] }>('/jurisdictions').subscribe({
      next: ({ items }) => {
        this.jurisdictions = items;
        this.loading = false;
      },
      error: () => {
        this.loading = false;
      },
    });
  }

  get filteredJurisdictions(): Jurisdiction[] {
    const term = this.searchTerm.toLowerCase();
    if (!term) return this.jurisdictions;
    return this.jurisdictions.filter(
      (j) =>
        j.name.toLowerCase().includes(term) ||
        j.code.toLowerCase().includes(term) ||
        j.region.toLowerCase().includes(term),
    );
  }

  toggleActive(j: Jurisdiction): void {
    this.api.patch(`/admin/jurisdictions/${j.id}`, { is_active: !j.is_active }).subscribe({
      next: () => {
        j.is_active = !j.is_active;
      },
    });
  }

  editJurisdiction(j: Jurisdiction): void {
    const newName = window.prompt('Edit jurisdiction name:', j.name);
    if (newName && newName.trim() && newName.trim() !== j.name) {
      this.api.patch(`/admin/jurisdictions/${j.id}`, { name: newName.trim() }).subscribe({
        next: () => {
          j.name = newName.trim();
          this.snackBar.open('Jurisdiction updated', 'OK', { duration: 2500 });
        },
        error: () => {
          this.snackBar.open('Failed to update jurisdiction', 'Close', { duration: 3000 });
        },
      });
    }
  }
}
