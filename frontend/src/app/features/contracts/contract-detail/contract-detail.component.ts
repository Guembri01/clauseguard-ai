import { Component, Inject, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { Store } from '@ngrx/store';
import { Observable } from 'rxjs';
import { AppState } from '../../../store/app.state';
import * as ContractsActions from '../../../store/contracts/contracts.actions';
import * as AnalysisActions from '../../../store/analysis/analysis.actions';
import { selectSelectedContract } from '../../../store/contracts/contracts.selectors';
import {
  selectGaps,
  selectAnalysisLoading,
  selectCurrentRun,
} from '../../../store/analysis/analysis.selectors';
import { Contract } from '../../../store/contracts/contracts.actions';
import { ComplianceGap, AnalysisRun } from '../../../store/analysis/analysis.actions';
import { MAT_DIALOG_DATA, MatDialog, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatSelectModule } from '@angular/material/select';
import { CommonModule } from '@angular/common';
import { JurisdictionSelectorComponent } from '../../../shared/molecules/jurisdiction-selector/jurisdiction-selector.component';
import { ApiService } from '../../../core/services/api.service';
import { MatSnackBar } from '@angular/material/snack-bar';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../../environments/environment';

/** Phase D — voice audit response shape (subset used by the UI). */
interface VoiceAuditResponse {
  mode?: string | null;
  decision?: string | null;
  jurisdiction_conflict?: string | null;
  liability_cap_concern?: string | null;
  missing_standard_clauses?: unknown[];
  voice_clauses?: Record<string, unknown>;
  talking_points?: string[];
}

// ── Inline Create-Task Dialog ──────────────────────────────────────────────────
@Component({
  selector: 'app-create-task-dialog',
  standalone: true,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatSelectModule,
  ],
  template: `
    <h2 mat-dialog-title class="text-base font-semibold">Create Remediation Task</h2>
    <mat-dialog-content>
      <p class="text-xs text-slate-500 mb-3">
        Gap: <span class="font-medium text-slate-700">{{ data.gap.gap_type | titlecase }}</span> —
        {{ data.gap.gpt_explanation | slice:0:100 }}…
      </p>
      <form [formGroup]="form" class="flex flex-col gap-3">
        <mat-form-field appearance="outline" class="w-full">
          <mat-label>Task title</mat-label>
          <input matInput formControlName="title" placeholder="e.g. Add GDPR Art.28 clause" />
        </mat-form-field>
        <mat-form-field appearance="outline" class="w-full">
          <mat-label>Priority</mat-label>
          <mat-select formControlName="priority">
            <mat-option value="critical">Critical</mat-option>
            <mat-option value="high">High</mat-option>
            <mat-option value="medium">Medium</mat-option>
            <mat-option value="low">Low</mat-option>
          </mat-select>
        </mat-form-field>
        <mat-form-field appearance="outline" class="w-full">
          <mat-label>Instructions (optional)</mat-label>
          <textarea matInput formControlName="instructions" rows="3"
            placeholder="Describe what needs to be done…"></textarea>
        </mat-form-field>
        <mat-form-field appearance="outline" class="w-full">
          <mat-label>Due date (optional)</mat-label>
          <input matInput formControlName="due_date" type="date" />
        </mat-form-field>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close>Cancel</button>
      <button mat-flat-button color="primary" [disabled]="form.invalid" (click)="submit()">
        Create Task
      </button>
    </mat-dialog-actions>
  `,
})
export class CreateTaskDialogComponent {
  form: FormGroup;

  constructor(
    private fb: FormBuilder,
    private dialogRef: MatDialogRef<CreateTaskDialogComponent>,
    @Inject(MAT_DIALOG_DATA) public data: { gap: ComplianceGap; contractId: string },
  ) {
    this.form = this.fb.group({
      title: [
        `Fix: ${data.gap.gap_type.replace(/_/g, ' ')} (${data.gap.risk_level})`,
        [Validators.required, Validators.maxLength(500)],
      ],
      priority: [data.gap.risk_level === 'critical' || data.gap.risk_level === 'high'
        ? data.gap.risk_level : 'medium'],
      instructions: [''],
      due_date: [''],
    });
  }

  submit(): void {
    if (this.form.valid) {
      const v = this.form.value;
      this.dialogRef.close({
        gap_id: this.data.gap.id,
        contract_id: this.data.contractId,
        title: v.title,
        priority: v.priority,
        instructions: v.instructions || null,
        due_date: v.due_date || null,
      });
    }
  }
}

// ── Contract Detail Component ──────────────────────────────────────────────────
@Component({
  selector: 'app-contract-detail',
  templateUrl: './contract-detail.component.html',
  styleUrls: ['./contract-detail.component.scss'],
})
export class ContractDetailComponent implements OnInit {
  contract$: Observable<Contract | null> = this.store.select(selectSelectedContract);
  gaps$: Observable<ComplianceGap[]> = this.store.select(selectGaps);
  analysisLoading$: Observable<boolean> = this.store.select(selectAnalysisLoading);
  currentRun$: Observable<AnalysisRun | null> = this.store.select(selectCurrentRun);
  contractId: string = '';

  /** Snapshot of latest run ID — set on each run update via subscription. */
  private _currentRunId: string | null = null;

  /** Phase D — voice audit UI state. */
  voiceAuditLoading = false;
  voiceAuditResult: VoiceAuditResponse | null = null;
  pdfDownloading = false;

  /** Sprint 2 — AI Executive Summary card. */
  aiSummary: {
    headline: string;
    summary: string;
    top_actions: string[];
    confidence: number;
    estimated_total_exposure_usd: number;
    model: string;
  } | null = null;
  aiSummaryLoading = true;

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private store: Store<AppState>,
    private dialog: MatDialog,
    private api: ApiService,
    private snackBar: MatSnackBar,
    private http: HttpClient,
  ) {}

  ngOnInit(): void {
    this.contractId = this.route.snapshot.paramMap.get('id') ?? '';
    this.store.dispatch(ContractsActions.setSelectedContract({ contractId: this.contractId }));
    this.store.dispatch(ContractsActions.loadContracts({}));
    this.store.dispatch(AnalysisActions.loadAnalysisRuns({ contractId: this.contractId }));

    // Keep a snapshot of the current run ID for action dispatch
    this.currentRun$.subscribe((run) => {
      this._currentRunId = run?.id ?? null;
    });

    // Sprint 2 — fetch AI Executive Summary
    this.api.get<any>(`/contracts/${this.contractId}/summary`).subscribe({
      next: (s) => { this.aiSummary = s; this.aiSummaryLoading = false; },
      error: () => { this.aiSummaryLoading = false; },
    });
  }

  /** Format a USD integer as $1.2M / $420K / $410. */
  formatCurrency(amount: number | null | undefined): string {
    const n = amount ?? 0;
    if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(1)}M`;
    if (n >= 1_000) return `$${Math.round(n / 1_000)}K`;
    return `$${n}`;
  }

  openAnalysisDialog(): void {
    const ref = this.dialog.open(JurisdictionSelectorComponent, {
      data: { contractId: this.contractId },
      width: '400px',
    });
    ref.afterClosed().subscribe((jurisdictionIds: string[] | undefined) => {
      if (jurisdictionIds?.length) {
        this.store.dispatch(
          AnalysisActions.startAnalysis({ contractId: this.contractId, jurisdictionIds }),
        );
      }
    });
  }

  onAcceptGap(gapId: string): void {
    if (!this._currentRunId) return;
    this.store.dispatch(
      AnalysisActions.updateGap({
        contractId: this.contractId,
        runId: this._currentRunId,
        gapId,
        updates: { status: 'accepted' },
      }),
    );
    this.snackBar.open('Gap accepted', 'OK', { duration: 2500 });
  }

  onRejectGap(gapId: string): void {
    if (!this._currentRunId) return;
    this.store.dispatch(
      AnalysisActions.updateGap({
        contractId: this.contractId,
        runId: this._currentRunId,
        gapId,
        updates: { status: 'rejected' },
      }),
    );
    this.snackBar.open('Gap rejected', 'OK', { duration: 2500 });
  }

  onCreateTask(gap: ComplianceGap): void {
    const ref = this.dialog.open(CreateTaskDialogComponent, {
      data: { gap, contractId: this.contractId },
      width: '480px',
    });
    ref.afterClosed().subscribe((payload) => {
      if (payload) {
        this.api.post('/tasks', payload).subscribe({
          next: () => {
            this.snackBar.open('Remediation task created', 'View Tasks', { duration: 4000 })
              .onAction().subscribe(() => this.router.navigate(['/tasks']));
          },
          error: (err) => {
            console.error('Failed to create task', err);
            this.snackBar.open('Failed to create task', 'Close', { duration: 3000 });
          },
        });
      }
    });
  }

  viewInPdf(): void {
    this.router.navigate(['/contracts', this.contractId, 'view']);
  }

  /** Phase D — run the voice cross-validation audit and surface a result strip. */
  runVoiceAudit(): void {
    if (!this.contractId || this.voiceAuditLoading) return;
    this.voiceAuditLoading = true;
    this.api.post<VoiceAuditResponse>(`/contracts/${this.contractId}/voice-audit`, {}).subscribe({
      next: (res) => {
        this.voiceAuditResult = res;
        this.voiceAuditLoading = false;
        const decision = (res?.decision || 'unspecified').toString();
        const jc = res?.jurisdiction_conflict ? 'yes' : 'no';
        const lc = res?.liability_cap_concern ? 'yes' : 'no';
        const missing = Array.isArray(res?.missing_standard_clauses)
          ? res!.missing_standard_clauses!.length : 0;
        this.snackBar.open(
          `Voice audit: ${decision} • jurisdiction conflict: ${jc} • liability cap concern: ${lc} • missing clauses: ${missing}`,
          'OK',
          { duration: 6000 },
        );
      },
      error: (err) => {
        console.error('Voice audit failed', err);
        this.voiceAuditLoading = false;
        this.snackBar.open('Voice audit failed', 'Close', { duration: 3500 });
      },
    });
  }

  /** Phase D — download the reportlab review brief PDF as a blob. */
  downloadReviewBrief(): void {
    if (!this.contractId || this.pdfDownloading) return;
    this.pdfDownloading = true;
    const url = `${environment.apiUrl}/contracts/${this.contractId}/review-brief.pdf`;
    this.http.get(url, { responseType: 'blob' }).subscribe({
      next: (blob: Blob) => {
        const objectUrl = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = objectUrl;
        a.download = `contract-${this.contractId}-review-brief.pdf`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(objectUrl);
        this.pdfDownloading = false;
        this.snackBar.open('Review brief downloaded', 'OK', { duration: 2500 });
      },
      error: (err) => {
        console.error('Review brief download failed', err);
        this.pdfDownloading = false;
        this.snackBar.open('Failed to download review brief', 'Close', { duration: 3500 });
      },
    });
  }
}
