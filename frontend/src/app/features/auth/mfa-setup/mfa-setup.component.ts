import { Component, OnInit } from '@angular/core';
import { FormBuilder, FormGroup, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiService } from '../../../core/services/api.service';

interface MfaSetupResponse {
  secret: string;
  provisioning_uri: string;
  qr_data_url: string;
}

/** MfaSetupComponent — guides the user through TOTP MFA enrollment. */
@Component({
  selector: 'app-mfa-setup',
  templateUrl: './mfa-setup.component.html',
  styleUrls: ['./mfa-setup.component.scss'],
})
export class MfaSetupComponent implements OnInit {
  setupData: MfaSetupResponse | null = null;
  form!: FormGroup;
  loading = false;
  error: string | null = null;
  step: 1 | 2 = 1;
  qrImageError = false;

  constructor(
    private fb: FormBuilder,
    private api: ApiService,
    private router: Router,
  ) {}

  ngOnInit(): void {
    this.form = this.fb.group({
      code: ['', [Validators.required, Validators.minLength(6), Validators.maxLength(6)]],
    });
    this.loadSetup();
  }

  loadSetup(): void {
    this.api.post<MfaSetupResponse>('/auth/mfa/setup', {}).subscribe({
      next: (data) => {
        this.setupData = data;
        this.step = 2;
      },
      error: (err) => (this.error = err.error?.message ?? 'Failed to set up MFA'),
    });
  }

  verify(): void {
    if (this.form.invalid) return;
    this.loading = true;
    this.api.post('/auth/mfa/verify', { code: this.form.value.code }).subscribe({
      next: () => this.router.navigate(['/contracts']),
      error: (err) => {
        this.error = err.error?.message ?? 'Invalid code';
        this.loading = false;
      },
    });
  }
}
