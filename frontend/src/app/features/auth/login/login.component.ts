import { Component, OnInit, OnDestroy } from '@angular/core';
import { FormBuilder, FormGroup, Validators } from '@angular/forms';
import { Store } from '@ngrx/store';
import { Subject, takeUntil } from 'rxjs';
import { AppState } from '../../../store/app.state';
import * as AuthActions from '../../../store/auth/auth.actions';
import { selectAuthLoading, selectAuthError, selectRequiresMfa } from '../../../store/auth/auth.selectors';

interface DemoAccount {
  label: string;
  email: string;
  password: string;
  role: string;
}

@Component({
  selector: 'app-login',
  templateUrl: './login.component.html',
  styleUrls: ['./login.component.scss'],
})
export class LoginComponent implements OnInit, OnDestroy {
  form!: FormGroup;
  loading$ = this.store.select(selectAuthLoading);
  error$ = this.store.select(selectAuthError);
  requiresMfa$ = this.store.select(selectRequiresMfa);
  showMfaField = false;
  hidePassword = true;

  readonly demoAccounts: DemoAccount[] = [
    {
      label: 'Admin',
      email: 'admin@acmelegal.com',
      password: 'SecurePass123!',
      role: 'admin@acmelegal.com',
    },
    {
      label: 'Viewer',
      email: 'viewer@corp.com',
      password: 'ViewPass123!',
      role: 'viewer@corp.com',
    },
  ];

  private destroy$ = new Subject<void>();

  constructor(
    private fb: FormBuilder,
    private store: Store<AppState>,
  ) {}

  ngOnInit(): void {
    this.form = this.fb.group({
      email: ['', [Validators.required, Validators.email]],
      password: ['', [Validators.required, Validators.minLength(8)]],
      mfa_code: [''],
    });

    this.requiresMfa$.pipe(takeUntil(this.destroy$)).subscribe((req) => {
      this.showMfaField = req;
      if (req) {
        this.form.get('mfa_code')?.setValidators([Validators.required, Validators.minLength(6)]);
        this.form.get('mfa_code')?.updateValueAndValidity();
      }
    });
  }

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
  }

  /** Fill credentials and immediately dispatch login — one-click demo. */
  loginAsDemo(account: DemoAccount): void {
    this.form.patchValue({ email: account.email, password: account.password, mfa_code: '' });
    this.store.dispatch(
      AuthActions.login({
        credentials: { email: account.email, password: account.password },
      }),
    );
  }

  onSubmit(): void {
    if (this.form.invalid) return;
    this.store.dispatch(
      AuthActions.login({
        credentials: {
          email: this.form.value.email,
          password: this.form.value.password,
          mfa_code: this.form.value.mfa_code || undefined,
        },
      }),
    );
  }
}
