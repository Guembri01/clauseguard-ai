import { Component, OnInit } from '@angular/core';
import { FormBuilder, FormGroup, Validators } from '@angular/forms';
import { Store } from '@ngrx/store';
import { Router } from '@angular/router';
import { AppState } from '../../../store/app.state';
import * as ContractsActions from '../../../store/contracts/contracts.actions';
import { selectContractsUploading } from '../../../store/contracts/contracts.selectors';

const ALLOWED_TYPES = [
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'image/tiff',
  'image/png',
  'image/jpeg',
];

const MAX_SIZE_BYTES = 200 * 1024 * 1024; // 200 MB

/**
 * ContractUploadComponent — drag-and-drop file upload with metadata form.
 *
 * Validates file type, size, and dispatches the uploadContract action.
 */
@Component({
  selector: 'app-contract-upload',
  templateUrl: './contract-upload.component.html',
  styleUrls: ['./contract-upload.component.scss'],
})
export class ContractUploadComponent implements OnInit {
  form!: FormGroup;
  uploading$ = this.store.select(selectContractsUploading);
  isDragOver = false;
  selectedFile: File | null = null;
  fileError: string | null = null;

  contractTypes = ['nda', 'msa', 'sla', 'dpa', 'employment', 'vendor', 'partnership', 'license', 'other'];

  constructor(
    private fb: FormBuilder,
    private store: Store<AppState>,
    private router: Router,
  ) {}

  ngOnInit(): void {
    this.form = this.fb.group({
      title: ['', Validators.required],
      vendor_name: [''],
      contract_type: ['other'],
      effective_date: [null],
      expiry_date: [null],
      departments: [''],
    });
  }

  onDragOver(event: DragEvent): void {
    event.preventDefault();
    this.isDragOver = true;
  }

  onDragLeave(): void {
    this.isDragOver = false;
  }

  onDrop(event: DragEvent): void {
    event.preventDefault();
    this.isDragOver = false;
    const file = event.dataTransfer?.files[0];
    if (file) this.validateAndSetFile(file);
  }

  onFileSelect(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (file) this.validateAndSetFile(file);
  }

  validateAndSetFile(file: File): void {
    this.fileError = null;
    if (!ALLOWED_TYPES.includes(file.type)) {
      this.fileError = 'Unsupported file type. Please upload PDF, DOCX, TIFF, or PNG.';
      return;
    }
    if (file.size > MAX_SIZE_BYTES) {
      this.fileError = `File too large. Maximum size is 200 MB.`;
      return;
    }
    this.selectedFile = file;
    if (!this.form.value.title) {
      this.form.patchValue({ title: file.name.replace(/\.[^.]+$/, '') });
    }
  }

  formatSize(bytes: number): string {
    if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1048576).toFixed(1)} MB`;
  }

  onSubmit(): void {
    if (!this.selectedFile || this.form.invalid) return;

    const fd = new FormData();
    fd.append('file', this.selectedFile);
    Object.entries(this.form.value).forEach(([key, val]) => {
      if (val !== null && val !== '') {
        const v = val instanceof Date ? val.toISOString().split('T')[0] : String(val);
        fd.append(key, v);
      }
    });

    this.store.dispatch(ContractsActions.uploadContract({ formData: fd }));
    // Navigate after success (handled by effect)
    this.router.navigate(['/contracts']);
  }
}
