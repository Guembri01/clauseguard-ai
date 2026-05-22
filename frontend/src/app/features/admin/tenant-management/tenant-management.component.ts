import { Component, OnInit } from '@angular/core';
import { ApiService } from '../../../core/services/api.service';

export interface Tenant {
  id: string;
  name: string;
  domain: string;
  plan: string;
  contract_count: number;
  contract_quota: number;
  user_count: number;
  is_active: boolean;
  created_at: string;
}

@Component({
  selector: 'app-tenant-management',
  templateUrl: './tenant-management.component.html',
  styleUrls: ['./tenant-management.component.scss'],
})
export class TenantManagementComponent implements OnInit {
  tenants: Tenant[] = [];
  loading = true;
  searchTerm = '';

  displayedColumns = ['name', 'domain', 'plan', 'usage', 'users', 'status', 'created'];

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.api.get<{ items: Tenant[] }>('/admin/tenants').subscribe({
      next: ({ items }) => {
        this.tenants = items;
        this.loading = false;
      },
      error: () => {
        this.loading = false;
      },
    });
  }

  get filteredTenants(): Tenant[] {
    const term = this.searchTerm.toLowerCase();
    if (!term) return this.tenants;
    return this.tenants.filter(
      (t) =>
        t.name.toLowerCase().includes(term) ||
        t.domain.toLowerCase().includes(term),
    );
  }

  getUsagePct(t: Tenant): number {
    if (!t.contract_quota) return 0;
    return Math.min(100, (t.contract_count / t.contract_quota) * 100);
  }

  formatDate(dateStr: string): string {
    return new Date(dateStr).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  }

  getPlanClass(plan: string): string {
    const map: Record<string, string> = {
      starter: 'bg-gray-100 text-gray-700',
      professional: 'bg-indigo-100 text-indigo-700',
      enterprise: 'bg-purple-100 text-purple-700',
    };
    return map[plan.toLowerCase()] ?? 'bg-gray-100 text-gray-700';
  }
}
