import { Component, OnInit } from '@angular/core';
import { ApiService } from '../../../core/services/api.service';

interface UsageData {
  plan: string;
  contract_count: number;
  contract_quota: number;
  analysis_runs_this_month: number;
  voice_queries_this_month: number;
  period_start: string | null;
  period_end: string | null;
}

interface Invoice {
  id: string;
  amount_cents: number;
  currency: string;
  status: 'paid' | 'open' | 'void' | 'uncollectible';
  period_start: string;
  period_end: string;
  pdf_url: string | null;
}

interface SubscribeResponse {
  plan: string;
  status: string;
  contract_quota?: number;
}

@Component({
  selector: 'app-billing-dashboard',
  templateUrl: './billing-dashboard.component.html',
  styleUrls: ['./billing-dashboard.component.scss'],
})
export class BillingDashboardComponent implements OnInit {
  usage: UsageData | null = null;
  invoices: Invoice[] = [];
  loading = true;
  showUpgradePanel = false;
  upgrading = false;
  upgradeError: string | null = null;
  upgradeSuccess: string | null = null;

  readonly plans = [
    {
      name: 'professional',
      label: 'Professional',
      price: '$49/mo',
      quota: 100,
      description: 'Up to 100 contracts, advanced analytics, priority support',
      color: 'border-indigo-500',
    },
    {
      name: 'enterprise',
      label: 'Enterprise',
      price: '$199/mo',
      quota: 10000,
      description: 'Unlimited contracts, dedicated CSM, SLA guarantee',
      color: 'border-purple-500',
    },
  ];

  displayedColumns = ['period', 'amount', 'status', 'actions'];

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.loadUsage();

    this.api.get<{ items: Invoice[] }>('/billing/invoices').subscribe({
      next: ({ items }) => {
        this.invoices = items ?? [];
      },
      error: () => {
        this.invoices = [];
      },
    });
  }

  private loadUsage(): void {
    this.api.get<UsageData>('/billing/usage').subscribe({
      next: (data) => {
        this.usage = data;
        this.loading = false;
      },
      error: () => {
        this.loading = false;
      },
    });
  }

  openUpgradePanel(): void {
    this.showUpgradePanel = true;
    this.upgradeError = null;
    this.upgradeSuccess = null;
  }

  closeUpgradePanel(): void {
    this.showUpgradePanel = false;
  }

  subscribeToPlan(planName: string): void {
    if (this.upgrading) return;
    this.upgrading = true;
    this.upgradeError = null;

    this.api.post<SubscribeResponse>('/billing/subscribe', { plan_name: planName }).subscribe({
      next: (res) => {
        this.upgrading = false;
        this.upgradeSuccess = `Successfully upgraded to ${res.plan} plan.`;
        if (this.usage) {
          this.usage.plan = res.plan;
          if (res.contract_quota !== undefined) {
            this.usage.contract_quota = res.contract_quota;
          }
        }
        setTimeout(() => {
          this.showUpgradePanel = false;
          this.upgradeSuccess = null;
        }, 2500);
      },
      error: (err) => {
        this.upgrading = false;
        this.upgradeError =
          err?.error?.detail ?? 'Upgrade failed. Please try again.';
      },
    });
  }

  getContractUsagePct(): number {
    if (!this.usage || !this.usage.contract_quota) return 0;
    return (this.usage.contract_count / this.usage.contract_quota) * 100;
  }

  formatAmount(cents: number, currency: string): string {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency.toUpperCase(),
    }).format(cents / 100);
  }

  formatDate(dateStr: string | null | undefined): string {
    if (!dateStr) return '—';
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return '—';
    return d.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
  }

  getPlanBadgeClass(plan: string): string {
    const map: Record<string, string> = {
      starter: 'bg-gray-100 text-gray-700',
      professional: 'bg-indigo-100 text-indigo-700',
      enterprise: 'bg-purple-100 text-purple-700',
    };
    return map[plan.toLowerCase()] ?? 'bg-gray-100 text-gray-700';
  }

  getInvoiceStatusClass(status: string): string {
    const map: Record<string, string> = {
      paid: 'bg-green-100 text-green-700',
      open: 'bg-yellow-100 text-yellow-700',
      void: 'bg-gray-100 text-gray-500',
      uncollectible: 'bg-red-100 text-red-700',
    };
    return map[status] ?? 'bg-gray-100 text-gray-500';
  }
}

