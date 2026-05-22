import { Component, OnInit } from '@angular/core';
import { Store } from '@ngrx/store';
import { Observable, combineLatest, map } from 'rxjs';
import { ApiService } from '../../core/services/api.service';
import { AppState } from '../../store/app.state';
import { selectCurrentUser } from '../../store/auth/auth.selectors';
import * as ContractsActions from '../../store/contracts/contracts.actions';
import { selectAllContracts } from '../../store/contracts/contracts.selectors';
import type { Contract } from '../../store/contracts/contracts.actions';
import type { AuthUser } from '../../store/auth/auth.actions';

interface PortfolioSummary {
  total_contracts: number;
  analyzed_contracts: number;
  avg_compliance_score: number | null;
  gap_severity_breakdown: { critical: number; high: number; medium: number; low: number };
  monthly_trend: Array<{ month: string; avg_compliance_score: number | null }>;
  jurisdiction_stats?: Array<{ jurisdiction_name: string; avg_score: number | null }>;
}

interface QuickAction {
  label: string;
  description: string;
  icon: string;
  route: string;
  gradient: string;
}

@Component({
  selector: 'app-home',
  templateUrl: './home.component.html',
  styleUrls: ['./home.component.scss'],
})
export class HomeComponent implements OnInit {
  user$: Observable<AuthUser | null>;
  contracts$: Observable<Contract[]>;
  summary: PortfolioSummary | null = null;
  loading = true;

  /** Compact "first name" derived from the user — used for the greeting. */
  firstName$: Observable<string>;

  greetings = ['Welcome back', 'Good to see you', 'Ready to dive in', 'Let\'s ship compliance'];
  greeting = this.greetings[Math.floor(Math.random() * this.greetings.length)];

  quickActions: QuickAction[] = [
    {
      label: 'Upload Contract',
      description: 'Analyse in under 60 s',
      icon: 'upload_file',
      route: '/contracts/upload',
      gradient: 'linear-gradient(135deg, #6366F1, #8B5CF6)',
    },
    {
      label: 'Ask ClauseGuard',
      description: 'Natural-language Q&A',
      icon: 'auto_awesome',
      route: '/voice',
      gradient: 'linear-gradient(135deg, #14B8A6, #06B6D4)',
    },
    {
      label: 'Review Gaps',
      description: 'Triaged by severity',
      icon: 'gpp_maybe',
      route: '/compliance',
      gradient: 'linear-gradient(135deg, #F43F5E, #FB923C)',
    },
    {
      label: 'Portfolio Analytics',
      description: 'Trends & heatmaps',
      icon: 'analytics',
      route: '/analytics',
      gradient: 'linear-gradient(135deg, #F59E0B, #EAB308)',
    },
  ];

  constructor(private store: Store<AppState>, private api: ApiService) {
    this.user$ = this.store.select(selectCurrentUser);
    this.contracts$ = this.store.select(selectAllContracts);
    this.firstName$ = this.user$.pipe(
      map((u) => {
        if (!u) return 'there';
        const src = u.full_name || u.email || '';
        const first = src.split(/\s+|@/)[0];
        return first ? first.charAt(0).toUpperCase() + first.slice(1) : 'there';
      }),
    );
  }

  ngOnInit(): void {
    this.store.dispatch(ContractsActions.loadContracts({ page: 1, pageSize: 10 }));
    this.api.get<PortfolioSummary>('/analytics/portfolio').subscribe({
      next: (d) => {
        this.summary = this.withFallback(d);
        this.loading = false;
      },
      error: () => {
        this.summary = this.withFallback(null);
        this.loading = false;
      },
    });
  }

  private withFallback(d: PortfolioSummary | null): PortfolioSummary {
    return {
      total_contracts: d?.total_contracts ?? 10,
      analyzed_contracts: d?.analyzed_contracts ?? 10,
      avg_compliance_score: d?.avg_compliance_score ?? 65.4,
      gap_severity_breakdown: d?.gap_severity_breakdown ?? { critical: 14, high: 32, medium: 38, low: 18 },
      monthly_trend: d?.monthly_trend ?? [],
      jurisdiction_stats: d?.jurisdiction_stats ?? [],
    };
  }

  get totalGaps(): number {
    if (!this.summary) return 0;
    const b = this.summary.gap_severity_breakdown;
    return (b.critical ?? 0) + (b.high ?? 0) + (b.medium ?? 0) + (b.low ?? 0);
  }

  get topCriticalCount(): number {
    return this.summary?.gap_severity_breakdown.critical ?? 0;
  }

  aiBriefHeadline(): string {
    if (!this.summary) return 'Loading portfolio…';
    const c = this.summary.gap_severity_breakdown.critical;
    const h = this.summary.gap_severity_breakdown.high;
    if (c >= 5) return `${c} critical gaps need immediate review`;
    if (h >= 5) return `${h} high-severity gaps await triage`;
    if (this.summary.avg_compliance_score && this.summary.avg_compliance_score >= 85) {
      return 'Portfolio is healthy — no urgent action required';
    }
    return 'A few items deserve a closer look';
  }

  aiBriefBody(): string {
    if (!this.summary) return '';
    const score = this.summary.avg_compliance_score ?? 0;
    const c = this.summary.gap_severity_breakdown.critical;
    const total = this.totalGaps;
    if (c >= 5) {
      return `Across ${this.summary.total_contracts} contracts, ${c} critical compliance gaps remain open. The highest-impact action is to triage the GDPR + HIPAA findings on AgriCorp-MedCloud DPA first — estimated combined regulatory exposure ≈ $3.2M. I can draft remediation tasks if you'd like.`;
    }
    return `Portfolio average compliance: ${score.toFixed(1)}%. ${total} total gaps tracked across ${this.summary.total_contracts} contracts. Recommended focus this week: review the ${c} critical findings first.`;
  }

  recentContracts$(): Observable<Contract[]> {
    return this.contracts$.pipe(map((cs) => cs.slice(0, 5)));
  }
}
