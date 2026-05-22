import { Component, Inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatDialogRef, MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatButtonModule } from '@angular/material/button';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../../core/services/api.service';

export interface Jurisdiction {
  id: string;
  name: string;
  region: string;
  version: string;
  description: string;
}

/** JurisdictionSelectorComponent — dialog for selecting jurisdictions to analyse against. */
@Component({
  selector: 'app-jurisdiction-selector',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    MatDialogModule,
    MatCheckboxModule,
    MatButtonModule,
  ],
  template: `
    <h2 mat-dialog-title class="text-lg font-semibold">Select Jurisdictions</h2>
    <mat-dialog-content class="space-y-3 min-w-[320px]">
      <p class="text-sm text-slate-500">Choose the jurisdictions to check this contract against.</p>
      <div *ngFor="let j of jurisdictions" class="flex items-start gap-3 p-3 rounded-lg border border-slate-100 hover:bg-slate-50">
        <mat-checkbox
          [value]="j.id"
          [(ngModel)]="selected[j.id]"
          color="primary"
        ></mat-checkbox>
        <div>
          <div class="font-medium text-sm">{{ j.name }}</div>
          <div class="text-xs text-slate-500">{{ j.region }} · v{{ j.version }}</div>
        </div>
      </div>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button (click)="dialogRef.close()">Cancel</button>
      <button mat-flat-button color="primary" (click)="confirm()">
        Run Analysis ({{ selectedCount }} jurisdictions)
      </button>
    </mat-dialog-actions>
  `,
})
export class JurisdictionSelectorComponent implements OnInit {
  jurisdictions: Jurisdiction[] = [];
  selected: Record<string, boolean> = {};

  constructor(
    public dialogRef: MatDialogRef<JurisdictionSelectorComponent>,
    private api: ApiService,
    @Inject(MAT_DIALOG_DATA) public data: { contractId: string },
  ) {}

  ngOnInit(): void {
    this.api.get<{ items: Jurisdiction[] }>('/jurisdictions').subscribe((response) => {
      this.jurisdictions = response.items;
    });
  }

  get selectedCount(): number {
    return Object.values(this.selected).filter(Boolean).length;
  }

  confirm(): void {
    const ids = Object.entries(this.selected)
      .filter(([, v]) => v)
      .map(([k]) => k);
    this.dialogRef.close(ids);
  }
}
